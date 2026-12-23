"""Rank existing line claims by geometry and competition at equal coverage."""
import json
from pathlib import Path
import sys

from competition_review import at_coverage, evidence
from cross_view_review import ROOT, SETS, VIEWS, center, read
from subject_study import third


def margin(box, side):
    x = center(box)[0]
    distance = abs(x - {'left': 1/3, 'right': 2/3}[side])
    return .04 - distance


def claim(data, row):
    stable = row['stable']
    side = stable['line']
    winners = [data[k][0] for k in VIEWS]
    if any(third(center(p['box'])[0]) != side for p in winners):
        raise ValueError('Line mismatch')
    ref = row['reference']['subject']
    return dict(supported=stable['line_hit'], matched=stable['subject_hit'],
                reference_margin=margin(ref, side) if ref else None,
                margin=min(margin(p['box'], side) for p in winners),
                share=min(evidence(data[k])['share'] for k in VIEWS))


def compare_claims(rows):
    curves = {k: at_coverage(rows, k) for k in ('share', 'margin')}
    result = {}
    for n in sorted(curves['share'].keys() & curves['margin'].keys()):
        result[n] = {}
        for method, curve in curves.items():
            point = curve[n]
            kept = point['kept']
            point['lost'] = [k for k, r in rows.items() if r['supported'] and k not in kept]
            for name, matched in [('subject_errors', False), ('placement_errors', True)]:
                point[name] = [k for k in kept if not rows[k]['supported']
                               and rows[k]['matched'] == matched]
            result[n][method] = point
    return result


def study():
    rows = {}
    fresh = ('precision-validation-01/scores.json', 'precision-validation-01/raw')
    for batch, (scores, raw) in {**SETS, 'fresh': fresh}.items():
        for name, row in read(ROOT/scores).items():
            if row['stable']['line']:
                rows[batch+'/'+name] = claim(read(ROOT/raw/(name+'.json')), row)
    return dict(claims=rows, comparisons=compare_claims(rows))


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
