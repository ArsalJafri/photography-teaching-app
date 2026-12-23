"""Offline grayscale face consistency experiment. No lesson output."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from subject_study import third
from vision_study import box_centers, gray, observe, score, variants


def consensus(observations):
    boxes = []
    for kind, detected in observations.items():
        if len(detected) != 1:
            return dict(reason='count', point=None, claim=None)
        x1, y1, x2, y2 = detected[0]
        if kind == 'mirror':
            x1, x2 = 1-x2, 1-x1
        boxes.append([x1, y1, x2, y2])
    points = box_centers(boxes)
    if not all(l <= x <= r and t <= y <= b
               for x, y in points for l, t, r, b in boxes):
        return dict(reason='location', point=None, claim=None)
    sides = {third(x) for x, _ in points}
    return dict(reason='consistent' if len(sides) == 1 else 'placement unstable',
                point=box_centers(observations['original'])[0],
                claim=sides.pop() if len(sides) == 1 else None)


def object_gate(face, objects):
    if face['point'] is None:
        return face
    if len(objects) != 1:
        return dict(reason='object count', point=None, claim=None)
    l, t, r, b = objects[0]
    x, y = face['point']
    if not (l <= x <= r and t <= y <= b):
        return dict(reason='outside object', point=None, claim=None)
    return face


def evaluate(images):
    with TemporaryDirectory() as tmp:
        paths = {}
        for name, source in images.items():
            im = gray(Image.open(source).convert('RGB'))
            for kind, image in [('original', im), *variants(im),
                                ('mirror', ImageOps.mirror(im))]:
                path = Path(tmp) / f'{name}-{kind}.png'
                image.save(path)
                paths[path] = (name, kind)
        boxes = {name: {} for name in images}
        for (name, kind), result in zip(paths.values(), observe('face_boxes.swift', paths),
                                        strict=True):
            boxes[name][kind] = result['boxes']
        originals = {path: n for path, (n, k) in paths.items() if k == 'original'}
        saliency = observe('saliency.swift', originals)
    results = {}
    for name, sal in zip(originals.values(), saliency, strict=True):
        data = boxes[name]
        objects = sal['objectness']['boxes']
        face = consensus(data)
        results[name] = dict(boxes=data, objects=objects, face=face,
                             gated=object_gate(face, objects))
    return results


if __name__ == '__main__':
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=False)
    for split in sys.argv[2:]:
        if split == 'diagnostics':
            images = {n: Path('results/reel-review/inputs') / n
                      for n in ('05.png', '18.png', '22.png')}
        else:
            folder = 'face-validation-01' if split == 'fresh' else 'subject-validation-01'
            labels = json.loads(Path(f'subject_{split}.json').read_text())
            images = {n: Path('fixtures') / folder / n for n in labels}
        results = evaluate(images)
        for name, data in results.items():
            for method in ('face', 'gated'):
                row = data[method]
                if split != 'diagnostics':
                    result = score(labels[name], [row['point']] if row['point'] else [])
                    row['outcome'] = result['outcome']
                    row['focal'] = result.get('focal', False)
                    row['correct_claim'] = bool(row['claim'] and result['correct_claim'])
            print(name, data['face']['reason'], data['face'].get('focal'),
                  data['gated']['reason'], data['gated']['claim'])
        (root / f'{split}.json').write_text(json.dumps(results, indent=2)+'\n')
