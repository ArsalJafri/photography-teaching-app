"""Replay saved RT-DETR boxes against unordered, named instances offline."""
import json
from pathlib import Path
import sys

from anchor_results import ROOT, read, report
from candidate_ranks import tracks
from placement_layers import contains


def compare(row, data, aliases):
    stable = {path[0][0] for path in tracks(data)}
    gray = {}
    for rank, box in enumerate(data['gray'], 1):
        if box['score'] < .5:
            continue
        kind = aliases.get(box['label'], box['label'])
        hits = {m['subject'] for m in row['anchors']
                if row['subjects'][m['subject']] == kind and contains(box['box'], m['point'])}
        gray[rank] = hits.pop() if len(hits) == 1 else None
    return dict(selected=[row['primary']] if row['primary'] else [],
                gray=sorted(set(gray.values()) - {None}),
                consistent=sorted({gray[r] for r in stable} - {None}),
                consistent_boxes=len(stable))


def audit(reply, guide):
    cases = {}
    rows = report(reply, guide)['rows']
    for key, row in rows.items():
        if not row['anchors']:
            continue
        batch, name = key.split('/')
        data = read(ROOT / batch / 'r18' / (name + '.json'))
        cases[key] = compare(row, data, guide[key]['labels'])
        cases[key]['named'] = sorted(row['subjects'])
    totals = {key: sum(len(c[key]) for c in cases.values())
              for key in ('named', 'selected', 'gray', 'consistent')}
    totals['consistent_boxes'] = sum(c['consistent_boxes'] for c in cases.values())
    return dict(totals=totals, cases=cases)


if __name__ == '__main__':
    answers, identities, output = map(Path, sys.argv[1:])
    result = audit(read(answers), read(identities))
    with output.open('x') as f:
        json.dump(result, f, indent=2)
