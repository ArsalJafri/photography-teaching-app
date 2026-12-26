"""Offline split for retaining existing lines. The test photos never enter fitting."""
import json
from pathlib import Path
import sys

from line_competition import ROOT, read


def fit(rows):
    positives = sum(v['supported'] for v in rows.values())
    negatives = len(rows) - positives
    shares = sorted({v['share'] for v in rows.values()})
    if not positives or not negatives or len(shares) < 2:
        raise ValueError('Both grades and distinct shares required')
    def criterion(split):
        kept = [v for v in rows.values() if v['share'] >= split]
        hits = sum(v['supported'] for v in kept)
        # Integer form of sensitivity + specificity, ignoring a constant.
        return hits * negatives - (len(kept)-hits) * positives, split
    return max(((a+b)/2 for a,b in zip(shares, shares[1:])), key=criterion)


def compare(rows, split):
    result = dict(kept=[], lost=[], prevented=[], remaining=[])
    for name, row in rows.items():
        if row['supported']:
            outcome = 'kept' if row['share'] >= split else 'lost'
        else:
            outcome = 'remaining' if row['share'] >= split else 'prevented'
        result[outcome].append(name)
    return result


def calibration():
    prior = read(ROOT/'line-competition-01.json')['rows']
    people = read(ROOT/'people-lines-01/results.json')['rows']
    rows = {k:v for k,v in prior.items() if v.get('user') is None}
    rows.update({'people/'+k:v for k,v in people.items()})
    folds = {}
    for batch in sorted({k.split('/')[0] for k in rows}):
        split = fit({k:v for k,v in rows.items() if not k.startswith(batch+'/')})
        test = {k:v for k,v in rows.items() if k.startswith(batch+'/')}
        folds[batch] = dict(split=split, outcomes=compare(test, split))
    return dict(split=fit(rows), training=sorted(rows), folds=folds)


if __name__ == '__main__':
    result = calibration()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
