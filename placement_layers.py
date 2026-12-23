"""Separate whole-subject and focal placement on saved, original-frame predictions."""
import json
from pathlib import Path
import sys

from semantic_scores import VIEWS, category, center, combined, contains, read
from semantic_study import sources
from subject_study import third

ROOT = Path('results')


def intersection(point):
    x, y = map(third, point)
    if x and y:
        return ('upper' if y == 'left' else 'lower') + ' ' + x
    return None


def reference(label):
    name, size, subject, detail = label
    def normalized(rect):
        return [v/size[i % 2] for i, v in enumerate(rect)] if rect else None
    subject, detail = normalized(subject), normalized(detail)
    return dict(category=category(name), subject=subject, detail=detail,
                line=third(center(subject)[0]) if subject else None,
                intersection=intersection(center(detail)) if detail else None)


def agree(points, placement):
    values = {placement(point) for point in points}
    return values.pop() if len(values) == 1 else None


def predict(data, faces, masks, method):
    """No review labels here. Compare single-view picks with four-view consensus."""
    keys = VIEWS if method in ('stable', 'prior') else ('gray',)
    empty = dict(label=None, box=None, point=None, line=None, intersection=None)
    required = None
    if method == 'prior':
        pick, _ = combined(data, faces['face'], .5)
        if not pick:
            return empty
        required = pick[0]
    chosen = []
    for view in keys:
        keep = [p for p in data[view] if p['score'] >= .5]
        if required:
            keep = [p for p in keep if required in p['label'].split()]
        if not keep or (method == 'single' and len(keep) != 1):
            return empty
        chosen.append(keep[0])
    boxes = [p['box'] for p in chosen]
    label = required or chosen[0]['label']
    if not required and any(p['label'] != label for p in chosen):
        return empty
    if not required and not all(contains(b, center(other)) for b in boxes for other in boxes):
        return empty
    line = agree([center(b) for b in boxes], lambda p: third(p[0]))
    result = dict(empty, label=label, box=boxes[0], line=line)
    points = []
    for view, box in zip(keys, boxes):
        point = None
        if label == 'person' and faces['face']['point']:
            face = faces['boxes']['original' if view == 'gray' else view][0]
            x, y = center(face)
            point = [1-x if view == 'mirror' else x, y]
        elif label == 'boat':
            point = masks[view].get('dense')
        if point is None or not contains(box, point):
            return result
        points.append(point)
    result.update(point=points[0], intersection=agree(points, intersection))
    return result


def grade(prediction, ref):
    box, mark = prediction['box'], prediction['point']
    target = ref['subject']
    matched = bool(target and box and prediction['label'] == ref['category']
                   and contains(target, center(box)) and contains(box, center(target)))
    focal = bool(matched and mark and ref['detail'] and contains(ref['detail'], mark))
    return dict(subject_hit=matched, detail_hit=focal,
                line_hit=bool(matched and prediction['line'] and prediction['line'] == ref['line']),
                intersection_hit=bool(focal and prediction['intersection']
                                      and prediction['intersection'] == ref['intersection']))


def dataset(model, split):
    if split == 'vessels':
        labels = read(Path('subject_vessels.json'))
        folder = ROOT / 'vessel-eval-01/raw'
        masks = read(ROOT / 'vessel-checks-01/checks.json')
        for name, label in labels.items():
            # Vessel-specific trial only. Filter by category, not the reviewed box.
            data = read(folder / (name+'.json'))
            boats = {k: [p for p in items if p['label'] == 'boat'] for k, items in data.items()}
            yield name, reference(label), boats, {}, masks[name]
        return
    diagnostic = split == 'diagnostics'
    labels = {} if diagnostic else read(Path('subject_semantic.json'))
    phase = 'dev' if diagnostic else 'eval'
    folder = ROOT / f'{model}-{phase}-01' / split
    masks = read(ROOT / 'layer-masks-01' / f'{model}-{split}.json')
    faces = read(ROOT / ('face-object-01' if diagnostic else 'semantic-faces-01') / (split+'.json'))
    for name in sources(split):
        ref = None if diagnostic else reference(labels[name])
        yield name, ref, read(folder / (name+'.json')), faces[name], masks[name]


def methods(split):
    base = ('top', 'single', 'stable')
    return base if split == 'vessels' else (*base, 'prior')


def evaluate(model, split):
    return score_dataset(dataset(model, split), split)


def score_dataset(records, split):
    rows = {}
    for name, ref, data, faces, masks in records:
        row = dict(reference=ref)
        for method in methods(split):
            pick = predict(data, faces, masks, method)
            if ref:
                pick.update(grade(pick, ref))
            row[method] = pick
        rows[name] = row
    return rows


def counts(rows, method):
    predictions = [r[method] for r in rows.values()]
    return {key: sum(bool(p[key]) for p in predictions) for key in
            ('box', 'subject_hit', 'line', 'line_hit', 'point', 'detail_hit',
             'intersection', 'intersection_hit')}


if __name__ == '__main__':
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    for split in ('diagnostics', 'semantic', 'vessels'):
        for model in (('r18',) if split == 'vessels' else ('r18', 'dino')):
            rows = evaluate(model, split)
            (output / f'{model}-{split}.json').write_text(json.dumps(rows, indent=2)+'\n')
            if split != 'diagnostics':
                for method in methods(split):
                    print(split, model, method, counts(rows, method))
