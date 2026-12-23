"""Compare line abstention and class switches without changing stored predictions."""
import json
from pathlib import Path
import sys

from competition_review import evidence, at_coverage
from cross_view_review import ROOT, SETS, VIEWS, grade, read, select, summarize


def alternatives(data):
    base = select(data, 'stable')
    labels = {data[k][0]['label'] for k in VIEWS if data[k] and data[k][0]['score'] >= .5}
    switched = len(labels) > 1
    rescue = select(data, 'anchor') if switched else base
    rival = any(p['score'] >= .5 and p['label'] == base['label']
                for k in VIEWS for p in data[k][1:])
    solo = dict(base, line=None) if rival else base
    share = min(evidence(data[k])['share'] for k in VIEWS) if base['line'] else None
    return dict(stable=base, switch=rescue, solo=solo), switched, share


def evaluate(data, sample):
    predictions, switched, share = alternatives(data)
    for field in ('label', 'box', 'line'):
        if predictions['stable'][field] != sample['stable'][field]:
            raise ValueError('Replay mismatch for ' + field)
    ref = sample['reference']
    row = dict(control=ref['subject'] is None, target=ref['line'], switched=switched,
               share=share)
    for method, p in predictions.items():
        score = grade(p, ref)
        row[method] = dict(label=p['label'], line=p['line'], subject_hit=score['subject_hit'],
                           line_hit=score['line_hit'])
    return row


def report(sets):
    rows = {}
    for batch, (scores, raw) in sets.items():
        for name, sample in read(ROOT/scores).items():
            rows[batch+'/'+name] = evaluate(read(ROOT/raw/(name+'.json')), sample)
    summary = {m: summarize(rows, m) for m in ('stable', 'switch', 'solo')}
    claims = {n: dict(share=r['share'], supported=r['stable']['line_hit'])
              for n, r in rows.items() if r['stable']['line']}
    curve = at_coverage(claims, 'share')
    for point in curve.values():
        point['lost'] = sorted(set(summary['stable']['supported']) - set(point['kept']))
        point['errors'] = sorted(set(summary['stable']['unsupported']) & set(point['kept']))
    return dict(rows=rows, summary=summary, ranked=curve)


if __name__ == '__main__':
    folder = Path(sys.argv[1]).resolve()
    sets = {'fresh': (folder/'scores.json', folder/'raw')}
    output = dict(previous=report(SETS), fresh=report(sets))
    with (folder/'precision.json').open('x') as f:
        json.dump(output, f, indent=2)
        f.write('\n')
