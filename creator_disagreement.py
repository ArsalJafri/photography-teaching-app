"""Describe four-view candidate availability without grading unmarked images."""
from collections import Counter
import json
from pathlib import Path
import sys

from candidate_ranks import tracks
from creator_context import MODELS, inputs, read
from subject_context import VIEWS, matches


def compare(a, b):
    if a['label'] and b['label']:
        if a['label'] != b['label']:
            return 'different_labels'
        return 'same_region' if matches(a, b) else 'different_regions'
    if a['label']:
        return 'r18_only'
    return 'dino_only' if b['label'] else 'neither'


def audit(folder):
    saved = read(folder/'results.json')['rows']
    rows = {}
    for name in inputs():
        picks = [saved[name][m]['pick'] for m in MODELS]
        row = dict(outcome=compare(*picks))
        for model in MODELS:
            data = read(folder/model/(name+'.json'))
            row[model] = dict(top={v:data[v][0] if data[v] else None for v in VIEWS},
                              coherent=sorted({p[0][1]['label'] for p in tracks(data)}))
        rows[name] = row
    return dict(counts=dict(Counter(r['outcome'] for r in rows.values())), rows=rows)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    result = audit(folder)
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
