"""Score saved proposals without putting review marks into the detector."""
import json
from pathlib import Path
import sys

from subject_study import assess, third
from semantic_study import sources

VIEWS = ('gray', 'jpeg85', 'half', 'mirror')
CLASSES = {'person', 'boat', 'hut', 'sphere', 'statue', 'tree'}
PERSON_LABELS = {'guitarist', 'person with parasol', 'footballer', 'fisher', 'athlete',
                 'performer', 'musician'}
METHODS = ('top', 'single', 'combined')


def category(name):
    if name in ('none', 'ambiguous'):
        return None
    if name in CLASSES:
        return name
    if name in PERSON_LABELS:
        return 'person'
    return {'motel sign': 'sign', 'fishing hut': 'hut'}[name]


def contains(box, point):
    l, t, r, b = box
    return l <= point[0] <= r and t <= point[1] <= b


def center(box):
    l, t, r, b = box
    return [(l+r)/2, (t+b)/2]


def select(props, face, method):
    if not props:
        return None
    if method == 'top' or method == 'single' and len(props) == 1:
        return props[0]['label'], center(props[0]['box'])
    if method == 'single':
        return None
    people = [p for p in props if 'person' in p['label'].split()]
    boats = [p for p in props if 'boat' in p['label'].split()]
    if face['point']:
        if len(people) == 1 and contains(people[0]['box'], face['point']):
            return 'person', face['point']
    elif len(boats) == 1 and not people:
        return 'boat', center(boats[0]['box'])
    return None


def combined(data, face, threshold):
    picks = [select([p for p in data[k] if p['score'] >= threshold], face, 'combined')
             for k in VIEWS]
    if any(p is None for p in picks) or len({p[0] for p in picks}) != 1:
        return None, []
    if picks[0][0] == 'boat':
        boxes = [next(p['box'] for p in data[k] if p['score'] >= threshold
                      and 'boat' in p['label'].split()) for k in VIEWS]
        if not all(contains(box, xy) for box in boxes for _, xy in picks):
            return None, []
    return picks[0], [xy for _, xy in picks]


def evaluate(data, face, threshold, label=None):
    keep = {k: [p for p in items if p['score'] >= threshold] for k, items in data.items()}
    record = {}
    for method in METHODS:
        scales = []
        if method == 'combined':
            pick, scales = combined(data, face, threshold)
        else:
            pick = select(keep['gray'], face, method)
        name, point = pick if pick else (None, None)
        row = dict(label=name, point=point)
        if label:
            row.update(assess(label, point, scales))
        else:
            row['claim'] = third(point[0]) if point else None
            if any(third(p[0]) != row['claim'] for p in scales):
                row['claim'] = None
        if method == 'combined' and name == 'person' and not face['claim']:
            row.update(claim=None, correct_claim=False)
        record[method] = row
    if label and label[3]:
        w, h = label[1]
        x, y = center(label[3])
        record['coverage'] = {k: any(category(label[0]) in p['label'].split()
                                     and contains(p['box'], [x/w, y/h]) for p in items)
                              for k, items in keep.items()}
    return record


def read(path):
    return json.loads(path.read_text())


def review(folder, split, threshold):
    roots = {'fresh': 'face-fresh-01', 'semantic': 'semantic-faces-01'}
    faces = read(Path('results', roots.get(split, 'face-object-01'), split + '.json'))
    labels = {} if split == 'diagnostics' else read(Path(f'subject_{split}.json'))
    return {n: evaluate(read(folder / split / (n+'.json')), faces[n]['face'], threshold,
                        labels.get(n)) for n in sources(split)}


def totals(rows):
    selected = [r for r in rows if r['point']]
    return [len(selected), sum(r['outcome'] == 'hit' for r in selected),
            sum(r['focal'] for r in selected),
            sum(r['outcome'] == 'ambiguous' for r in selected),
            sum(r['correct_claim'] for r in selected),
            sum(bool(r['claim']) and not r['correct_claim'] for r in selected)]


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    for threshold in (.5, .35, .65):
        for split in sys.argv[2:]:
            report = review(folder, split, threshold)
            print(split, threshold)
            if split == 'diagnostics':
                for name, row in report.items():
                    print(name, row['combined'])
                continue
            matches = [r['coverage'] for r in report.values() if 'coverage' in r]
            print('category and focal center', len(matches),
                  {k: sum(m[k] for m in matches) for k in matches[0]})
            for method in METHODS:
                print(method, totals([r[method] for r in report.values()]))
