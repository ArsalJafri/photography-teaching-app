"""Build a local, read-only comparison from saved predictions."""
import json
import os
from pathlib import Path
import sys

from semantic_scores import read, review, totals, METHODS
from semantic_study import sources
from semantic_parts import pick
from subject_study import assess

MODELS = ('r18', 'dino')
THRESHOLDS = (.5, .35, .65)


def scenes(output, split):
    labels = read(Path('subject_semantic.json')) if split == 'semantic' else {}
    parts = read(Path('results/semantic-parts-01', split+'.json'))
    rows = {}
    for name, src in sources(split).items():
        label = labels.get(name)
        focal = None
        if label and label[3]:
            focal = [x / label[1][i % 2] for i, x in enumerate(label[3])]
        title = label[0] if label else {'05.png': 'Seated person', '18.png': 'Window and group',
                                       '22.png': 'Boat and skyline'}[name]
        rows[name] = dict(name=name.split('.')[0], title=title, focal=focal,
                          src=os.path.relpath(src.resolve(), output.resolve()), models={})
        rows[name]['parts'] = {}
        for threshold in THRESHOLDS:
            point = pick(parts[name], threshold)
            row = dict(point=point, label=parts[name][0]['label'] if point else None)
            if label:
                row.update(assess(label, point, []))
            rows[name]['parts'][str(threshold)] = row
    for model in MODELS:
        folder = Path('results', model + ('-eval-01' if labels else '-dev-01'))
        for threshold in THRESHOLDS:
            scored = review(folder, split, threshold)
            for name, data in scored.items():
                rows[name]['models'].setdefault(model, {})[str(threshold)] = data
        for name in rows:
            data = read(folder / split / (name+'.json'))
            rows[name]['models'][model]['boxes'] = data['gray']
    return list(rows.values())


def vessel_rows(output):
    data = read(Path('results/vessel-eval-01/points.json'))
    labels = read(Path('subject_vessels.json'))
    rows = []
    for name, label in labels.items():
        src = Path('fixtures/vessels-01', name)
        focal = [x/label[1][i%2] for i,x in enumerate(label[3])] if label[3] else None
        result = data.get(name, {})
        rows.append(dict(name=name.split('.')[0], src=os.path.relpath(src.resolve(), output.resolve()),
                         focal=focal, result=result))
    return rows


def build(output):
    rows = scenes(output, 'diagnostics') + scenes(output, 'semantic')
    summary = {}
    for threshold in map(str, THRESHOLDS):
        summary[threshold] = {}
        for method in METHODS:
            summary[threshold][method] = {
                model: totals([r['models'][model][threshold][method] for r in rows[3:]])
                for model in MODELS}
        summary[threshold]['parts'] = totals([r['parts'][threshold] for r in rows[3:]])
    template = Path('semantic_review.html').read_text()
    payload = json.dumps(dict(rows=rows, summary=summary, vessels=vessel_rows(output))).replace('<', r'\u003c')
    output.mkdir(parents=True, exist_ok=False)
    (output/'index.html').write_text(template.replace('/*DATA*/', payload))
    (output/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
