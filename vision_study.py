"""Compare local Vision points on labeled originals and paired variants."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps

from subject_study import LINEAR, assess, recolor, variants


def gray(image):
    y = LINEAR[np.asarray(image)] @ [.2126, .7152, .0722]
    levels = np.searchsorted((LINEAR[1:] + LINEAR[:-1]) / 2, y)
    return Image.fromarray(levels.astype('uint8')).convert('RGB')


def mask_centers(mask):
    points = []
    h, w = mask.shape
    for instance in np.unique(mask):
        if instance:
            ys, xs = np.where(mask == instance)
            points.append([(float(xs.mean()) + .5)/w, (float(ys.mean()) + .5)/h])
    return points


def box_centers(boxes):
    return [[(x1+x2)/2, (y1+y2)/2] for x1, y1, x2, y2 in boxes]


def score(label, points, mirrored=False):
    point = None
    if len(points) == 1:
        x, y = points[0]
        point = [1-x if mirrored else x, y]
    return dict(count=len(points), point=point, **assess(label, point, []))


def observe(script, paths):
    result = subprocess.run(['swift', script, *paths], check=True,
                            stdout=subprocess.PIPE, text=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def evaluate(folder, labels, output):
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        inputs = {}
        for name in labels:
            im = Image.open(folder / name).convert('RGB')
            for kind, image in [('original', im), ('gray', gray(im)), *variants(im),
                                ('mirror', ImageOps.mirror(im)), ('recolor', recolor(im))]:
                path = Path(tmp) / f'{name}-{kind}.png'
                image.save(path)
                inputs[path] = (name, kind)
        faces = observe('face_boxes.swift', inputs)
        saliency = observe('saliency.swift', inputs)
        subprocess.run(['swift', 'foreground.swift', *inputs], check=True)
        reports = {name: {} for name in labels}
        for path, face, sal in zip(inputs, faces, saliency, strict=True):
            name, kind = inputs[path]
            boxes = {key: value['boxes'] for key, value in dict(sal, face=face).items()}
            centers = {key: box_centers(value) for key, value in boxes.items()}
            mask = np.asarray(Image.open(path.with_suffix('.pgm')))
            centers['foreground'] = mask_centers(mask)
            reports[name][kind] = dict(boxes=boxes, mask_centers=centers['foreground'],
                scores={key: score(labels[name], points, kind == 'mirror')
                        for key, points in centers.items()})
        for name, report in reports.items():
            (output / (name + '.json')).write_text(json.dumps(report, indent=2)+'\n')


def summarize(output):
    rows = [json.loads(p.read_text()) for p in sorted(output.glob('*.jpg.json'))]
    print('method variant selected region focal correct-thirds false-thirds')
    for method in rows[0]['original']['scores']:
        for kind in rows[0]:
            scores = [row[kind]['scores'][method] for row in rows]
            correct = sum(s.get('correct_claim', False) for s in scores)
            print(method, kind, sum(s['count'] == 1 for s in scores),
                  sum(s['outcome'] == 'hit' for s in scores),
                  sum(s.get('focal', False) for s in scores), correct,
                  sum(s['claim'] is not None for s in scores)-correct)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=False)
    for split in ('validation', 'overlap'):
        labels = json.loads(Path(f'subject_{split}.json').read_text())
        evaluate(Path('fixtures/subject-validation-01'), labels, root / split)
        print(split)
        summarize(root / split)
