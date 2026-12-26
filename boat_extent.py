"""Separate boat proposal coverage, box geometry and selection on saved predictions."""
import json
from pathlib import Path
import sys
from PIL import Image

from candidate_retention import BATCHES, ROOT, VIEWS, read
from cross_view_review import center
from placement_layers import reference


def axes(a, b):
    x, y = center(a)
    u, v = center(b)
    return (a[0] <= u <= a[2] and b[0] <= x <= b[2],
            a[1] <= v <= a[3] and b[1] <= y <= b[3])


def geometry(items, box):
    candidates = [(p['score'], axes(p['box'], box)) for p in items]
    scores = [score for score, pair in candidates if all(pair)]
    if scores:
        state = 'matched' if max(scores) >= .5 else 'weak'
    elif not candidates:
        state = 'absent'
    else:
        state = 'extent'
    return dict(state=state, best=max(scores, default=None),
                horizontal=any(score >= .5 and pair[0] for score, pair in candidates),
                vertical=any(score >= .5 and pair[1] for score, pair in candidates))


def measure(data, target, parts):
    views = {}
    for k in VIEWS:
        items = data[k]
        boats = [p for p in items if p['label'] == 'boat']
        people = [p for p in items if p['label'] == 'person' and p['score'] >= .5]
        row = dict(boats=sum(p['score'] >= .5 for p in boats),
                   leader=items[0]['label'] if items and items[0]['score'] >= .5 else None)
        if target:
            row['whole'] = geometry(boats, target)
        if parts:
            hull, crew = parts
            row['hull'] = geometry(boats, hull)
            row['crew'] = geometry(boats, crew)
            row['people_in_crew'] = sum(crew[0] <= center(p['box'])[0] <= crew[2]
                                        and crew[1] <= center(p['box'])[1] <= crew[3]
                                        for p in people)
        views[k] = row
    return views


def load_parts(name, marks):
    size, hull, crew = marks
    with Image.open(Path('fixtures/precision-01')/name) as im:
        im.thumbnail((358, 263))
        if list(im.size) != size:
            raise ValueError('Preview dimensions changed for '+name)
    return [reference(['boat', size, box, None])['subject'] for box in (hull, crew)]


def study():
    labels = read(Path('rowing_extents.json'))
    rows = {}
    for batch, (scores, raw) in BATCHES.items():
        for name, sample in read(ROOT/scores).items():
            ref, pick = sample['reference'], sample['stable']
            if ref['category'] not in (None, 'boat'):
                continue
            box = ref['subject']
            parts = load_parts(name, labels.pop(name)) if batch == 'fresh' and name in labels else None
            views = measure(read(ROOT/raw/(name+'.json')), box, parts)
            row = dict(views=views, selected=pick['label'], matched=pick['subject_hit'])
            if box:
                row.update(width=box[2]-box[0], height=box[3]-box[1])
            rows[batch+'/'+name] = row
    if labels:
        raise ValueError('Unused rowing marks')
    return rows


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
