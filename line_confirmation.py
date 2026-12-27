"""Offline confirmation only. Never use placement to choose a subject."""
import json
from pathlib import Path
import sys

from attention_reciprocal import support
from attention_score import ROOT, read, summarize
from placement_layers import center, third


def evaluate(row):
    pick = row['primary']
    side = pick['line']
    if side not in ('left', 'right') or third(center(pick['box'])[0]) != side:
        raise ValueError('Expected a previously issued vertical line')
    other = row['language'].get('box')
    same_region = support(pick['box'], other)['mutual']
    other_x = center(other)[0] if other else None
    other_side = third(other_x) if other else None
    same_side = side == other_side
    return dict(primary_label=pick['label'], other_label=row['language'].get('label'),
                primary_x=center(pick['box'])[0], other_x=other_x,
                side=side, other_side=other_side, supported=row['supported'],
                rules=dict(original=True, region=same_region, side=same_side,
                           both=same_region and same_side))


def audit(folder):
    cases = read(folder/'results.json')['rows']['cases']
    rows = {name:evaluate(row) for name,row in cases.items()}
    return dict(cases=rows,summary=summarize(rows,'rules'))


if __name__ == '__main__':
    output, *batches = sys.argv[1:]
    if not batches or len(set(batches)) != len(batches):
        raise ValueError('Supply distinct study names')
    result = {batch:audit(ROOT/batch) for batch in batches}
    with Path(output).open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
