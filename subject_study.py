"""Offline subject experiment. Run from the app root. Pass image directory, labels JSON and a new output directory."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from lesson_stability import variants
from lessons import analyze, framing_demo
from photo_probe import LINEAR


def regions(mask):
    """Four-connected components, excluding the surrounding background."""
    h, w = mask.shape
    unseen = set(np.flatnonzero(mask).tolist())
    while unseen:
        stack = [unseen.pop()]
        component = []
        while stack:
            i = stack.pop()
            component.append(i)
            for j in (i-w, i+w, i-1 if i % w else -1, i+1 if (i+1) % w else -1):
                if j in unseen:
                    unseen.remove(j)
                    stack.append(j)
        if 0.003 <= len(component) / mask.size <= 0.40:
            yield np.unravel_index(component, mask.shape)


def proposals(y, size):
    h, w = y.shape
    dims = tuple(round(size * d / max(w, h)) for d in (w, h))
    a = np.asarray(Image.fromarray(y.astype('f')).resize(dims, Image.Resampling.BOX))
    h, w = a.shape
    for level in np.unique(np.quantile(a, [.2, .4, .6, .8])):
        for mask in (a > level, a <= level):
            for rows, cols in regions(mask):
                width = int(np.ptp(cols)) + 1
                height = int(np.ptp(rows)) + 1
                if min(width, height) < 3:
                    continue
                # Compare the two sides of each contour. Frame edges give no support.
                boundary = []
                edges = 0
                for dy, dx in ((1,0), (-1,0), (0,1), (0,-1)):
                    r, c = rows + dy, cols + dx
                    valid = (r >= 0) & (r < h) & (c >= 0) & (c < w)
                    edges += int((~valid).sum())
                    r, c = r[valid], c[valid]
                    outside = ~mask[r, c]
                    r, c = r[outside], c[outside]
                    boundary.extend(abs(a[r, c] - a[r-dy, c-dx]))
                support = 4 * np.sqrt(len(rows)) / (len(boundary) + edges)
                contrast = float(np.mean(boundary))
                point = np.array([(cols.mean()+.5)/w, (rows.mean()+.5)/h])
                # Weight the visible boundary by its share of the perimeter and
                # the region's linear size, so tiny highlights do not dominate.
                extent = np.sqrt(len(rows) / mask.size)
                completeness = len(boundary) / (len(boundary) + edges)
                score = contrast * support * extent * completeness
                yield point, score, contrast, float(support)


def choose(y):
    scales = [list(proposals(y, size)) for size in (48, 72, 96)]
    ranked = []
    for point, score, contrast, support in scales[1]:
        matches = [max(((s, p.tolist()) for p, s, *_ in group
                        if np.linalg.norm(p-point) <= .045), default=None)
                   for group in (scales[0], scales[2])]
        if None in matches:
            continue
        points = [point.tolist(), matches[0][1], matches[1][1]]
        ranked.append(dict(point=np.mean(points, axis=0).tolist(),
                           score=float(min(score, matches[0][0], matches[1][0])),
                           contrast=contrast, support=support, scales=points))
    distinct = []
    for candidate in sorted(ranked, key=lambda item: -item['score']):
        if all(np.linalg.norm(np.subtract(candidate['point'], other['point'])) > .08
               for other in distinct):
            distinct.append(candidate)
    return distinct


def decide(ranked, minimum=.01, margin=1.25):
    if not ranked or ranked[0]['score'] < minimum:
        return None, 'weak or unstable'
    if len(ranked) > 1 and ranked[0]['score'] < margin * ranked[1]['score']:
        return None, 'rival'
    return ranked[0]['point'], 'selected'


def third(x, tolerance=.04):
    return next((side for side, pos in [('left', 1/3), ('right', 2/3)]
                 if abs(x-pos) <= tolerance), None)


def assess(label, point, scales):
    name, (w, h), box, focus = label
    if point is None:
        return dict(outcome='withheld', claim=None)
    x, y = np.multiply(point, [w, h])
    def inside(rect):
        return bool(rect and rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3])
    claim = third(point[0])
    if any(third(p[0]) != claim for p in scales):
        claim = None
    target = third((focus[0]+focus[2])/(2*w)) if focus else None
    return dict(outcome='ambiguous' if name == 'ambiguous' else
                'hit' if inside(box) else 'wrong', focal=inside(focus), claim=claim,
                correct_claim=bool(claim and claim == target and inside(focus)))


def recolor(im):
    # In linear light, redistribute red and green at fixed luminance.
    rgb = LINEAR[np.asarray(im)].copy()
    r, g = rgb[..., 0], rgb[..., 1]
    ratio = .2126 / .7152
    shift = np.where(r < .5, np.minimum(1-r, g/ratio),
                     -np.minimum(r, (1-g)/ratio))
    r += shift
    g -= ratio * shift
    # Nearest representable 8-bit values incur small luminance rounding errors.
    return Image.fromarray(np.searchsorted((LINEAR[:-1]+LINEAR[1:])/2, rgb).astype('uint8'))


def run(im, label, mirror=False):
    rgb = np.asarray(im)
    y = LINEAR[rgb] @ [.2126, .7152, .0722]
    original = framing_demo(im.size, analyze(im, y)['color'])
    old = (np.divide(original['anchor'], im.size).tolist()
           if original['status'] == 'candidate' else None)
    ranked = choose(y)
    point, reason = decide(ranked)
    if mirror:
        if old:
            old[0] = 1-old[0]
        for item in ranked:
            for xy in [item['point'], *item['scales']]:
                xy[0] = 1-xy[0]
    return dict(frozen=dict(point=old, **assess(label, old, [])),
                study=dict(point=point, reason=reason, candidates=ranked,
                           **assess(label, point, ranked[0]['scales'] if point else [])))


def evaluate(folder, labels, output):
    output.mkdir(parents=True, exist_ok=False)
    for key, label in labels.items():
        im = Image.open(folder / key).convert('RGB')
        cases = [('original', im), *variants(im), ('mirror', ImageOps.mirror(im)),
                 ('recolor', recolor(im))]
        rows = {kind: run(image, label, kind == 'mirror') for kind, image in cases}
        for method in ('frozen', 'study'):
            report = {kind: row[method] for kind, row in rows.items()}
            base = report['original']
            for kind, row in report.items():
                if kind == 'original':
                    continue
                if row['point'] and base['point']:
                    row['drift'] = float(np.linalg.norm(np.subtract(row['point'], base['point'])))
                row['transition'] = [base['outcome'], row['outcome']]
            target = output / method
            target.mkdir(exist_ok=True)
            (target / (key + '.json')).write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    folder, manifest, output = map(Path, sys.argv[1:])
    evaluate(folder, json.loads(manifest.read_text()), output)
