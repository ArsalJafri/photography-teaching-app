"""Inspect saved proposals at visual landmarks without changing review grades."""
import json
from pathlib import Path
import sys


# Approximate visible landmarks on the original gray previews, in pixels.
# These are exploratory probes, never reviewer taps or placement references.
PROBES = {
    'nested-01/m17.jpg': ((960, 775), {'shop lettering': (780, 48), 'clock': (156, 204)}),
    'nested-01/k08.jpg': ((960, 674), {'sign': (670, 400), 'kayak': (314, 495)}),
    'nested-01/b12.jpg': ((960, 564), {'phone': (612, 444), 'face': (203, 360)}),
    'attention-new-01/f04.jpg': ((960, 771), {'loaded cycle': (695, 591), 'tent': (360, 584)}),
}
VIEWS = ('gray', 'jpeg85', 'half', 'mirror')


def inspect(landmarks, boxes):
    hits = []
    for rank, item in enumerate(boxes, 1):
        left, top, right, bottom = item['box']
        covered = [name for name, (x, y) in landmarks.items()
                   if left <= x <= right and top <= y <= bottom]
        if covered:
            hits.append(dict(item, rank=rank, covers=covered,
                             area=(right-left)*(bottom-top)))
    return hits


def audit(root):
    result = {}
    for key, ((width, height), pixels) in PROBES.items():
        batch, name = key.split('/')
        folder = root / batch
        saved = json.loads((folder / 'results.json').read_text())
        case, = [saved[group]['cases'][name] for group in ('rows', 'non_line_controls')
                 if name in saved[group]['cases']]
        data = json.loads((folder / 'r18' / (name+'.json')).read_text())
        points = {k: (x/width, y/height) for k, (x, y) in pixels.items()}
        # Saved mirror coordinates are already in the original frame.
        views = {view: inspect(points, data[view]) for view in VIEWS}
        picks = {}
        for model in ('primary', 'language'):
            pick = case[model]
            picks[model] = dict(label=pick['label'], box=pick['box'],
                                covers=[k for hit in inspect(points, [pick]) for k in hit['covers']])
        result[key] = dict(points=points, picks=picks, views=views)
    return result


if __name__ == '__main__':
    root, output = map(Path, sys.argv[1:])
    result = audit(root)
    with output.open('x') as stream:
        json.dump(result, stream, indent=2)
