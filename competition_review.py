"""Retrospective ranking only. No change to accepted claims or detector scores."""
from pathlib import Path
import json
import sys

from placement_layers import ROOT, VIEWS, read

BATCHES = {
    'mixed': ('placement-layers-01/r18-semantic.json', 'r18-eval-01/semantic'),
    'layers': ('layer-validation-01/scores.json', 'layer-validation-01/raw'),
    'visibility': ('visibility-validation-01/scores.json', 'visibility-validation-01/raw'),
}


def area(item):
    l, t, r, b = item['box']
    return (r-l)*(b-t)


def evidence(items):
    winner = items[0]
    rivals = [p for p in items[1:] if p['label'] == winner['label'] and p['score'] >= .5]
    size = area(winner)
    largest = max(map(area, rivals), default=0)
    return dict(confidence=winner['score'],
                gap=winner['score'] - max((p['score'] for p in rivals), default=0),
                share=size/(size+largest) if size+largest else 0)


def rank_claims(scores, folder):
    rows = {}
    for name, sample in scores.items():
        claim = sample['stable']
        if claim['line'] is None:
            continue
        data = read(folder / (name+'.json'))
        per_view = [evidence(data[k]) for k in VIEWS]
        rows[name] = {key: min(v[key] for v in per_view) for key in per_view[0]}
        rows[name].update(supported=claim['line_hit'], line=claim['line'])
    return rows


def at_coverage(rows, key):
    order = sorted(rows, key=lambda name: -rows[name][key])
    # Include a tied group together, never use filename order to break it.
    return {i: dict(kept=order[:i], hits=sum(rows[n]['supported'] for n in order[:i]))
            for i in range(1, len(order)+1)
            if i == len(order) or rows[order[i-1]][key] != rows[order[i]][key]}


def compare(rows):
    curves = {key: at_coverage(rows, key) for key in ('confidence', 'gap', 'share')}
    common = set.intersection(*(set(c) for c in curves.values()))
    return {n: {key: c[n] for key,c in curves.items()} for n in sorted(common)}


if __name__ == '__main__':
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    for batch, (scores, folder) in BATCHES.items():
        rows = rank_claims(read(ROOT/scores), ROOT/folder)
        result = dict(claims=rows, comparisons=compare(rows))
        (output/(batch+'.json')).write_text(json.dumps(result, indent=2)+'\n')
        print(batch, {n: [v['hits'] for v in methods.values()]
                      for n, methods in result['comparisons'].items()})
