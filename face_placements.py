"""Paired simulated placements on all fresh images with a focal mark."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image

from face_consensus import evaluate
from subject_study import assess


def crops(label, width):
    name, (w, h), box, focal = label
    x = width * (focal[0]+focal[2]) / (2*w)
    # Largest common width that fits all three positions, in whole thirds.
    step = int(min(x, width-x)/2)
    views = []
    for position, multiple in [('left', 1), ('center', 1.5), ('right', 2)]:
        left = round(x - multiple*step)
        right = left + 3*step

        def translate(rect):
            l, t, r, b = rect
            return [l*width/w-left, t, r*width/w-left, b]

        target = translate(focal)
        if not (0 <= left < right <= width and 0 <= target[0] < target[2] <= right-left):
            return []
        views.append((position, left, right, [name, [right-left, h], translate(box), target]))
    return views


def run(folder, labels):
    with TemporaryDirectory() as tmp:
        images = {}
        marks = {}
        excluded = {}
        for name, label in labels.items():
            if not label[3]:
                continue
            im = Image.open(folder / name).convert('RGB')
            views = crops(label, im.width)
            if not views:
                excluded[name] = 'full focal area cannot fit all positions'
            for position, l, r, mark in views:
                key = name + '-' + position
                images[key] = Path(tmp) / (key + '.png')
                im.crop((l, 0, r, im.height)).save(images[key])
                marks[key] = dict(source=name, position=position, crop=[l, 0, r, im.height],
                                  label=mark)
        results = evaluate(images)
    for key, data in results.items():
        data.update(marks[key])
        expected = None if data['position'] == 'center' else data['position']
        for method in ('face', 'gated'):
            row = data[method]
            row['focal'] = assess(data['label'], row['point'], []).get('focal', False)
            row['agreement'] = (row['focal'] and row['reason'] == 'consistent'
                                and row['claim'] == expected)
    return results, excluded


if __name__ == '__main__':
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    labels = json.loads(Path('subject_fresh.json').read_text())
    results, excluded = run(Path('fixtures/face-validation-01'), labels)
    (output / 'excluded.json').write_text(json.dumps(excluded, indent=2)+'\n')
    (output / 'placements.json').write_text(json.dumps(results, indent=2)+'\n')
    for method in ('face', 'gated'):
        for position in ('left', 'center', 'right'):
            rows = [r[method] for r in results.values() if r['position'] == position]
            print(method, position, len(rows), sum(r['focal'] for r in rows),
                  sum(r['agreement'] for r in rows))
