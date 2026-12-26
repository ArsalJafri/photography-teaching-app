"""Replay saved selections and evaluate extra internal candidates without issuing claims."""
import json
from pathlib import Path
import sys

from cross_view_review import ROOT, SETS, VIEWS, grade, matches, read, select
from precision_review import alternatives

BATCHES = {**SETS, 'fresh': ('precision-validation-01/scores.json', 'precision-validation-01/raw')}
METHODS = ('anchor', 'reciprocal', 'switch')


def retain(data):
    picks, _, _ = alternatives(data)
    base = picks['stable']
    candidates = {}
    if not base['box']:
        for method in METHODS:
            pick = picks['switch'] if method == 'switch' else select(data, method)
            if pick['box']:
                candidates[method] = dict(label=pick['label'], box=pick['box'])
    return base, candidates


def evaluate(data, sample):
    base, extra = retain(data)
    stable = sample['stable']
    if any(base[k] != stable[k] for k in ('label', 'box', 'line')):
        raise ValueError('Baseline selection mismatch')
    reference = sample['reference']
    if grade(stable, reference)['subject_hit'] != stable['subject_hit']:
        raise ValueError('Baseline grade mismatch')
    row = dict(control=reference['subject'] is None, selected=bool(base['box']),
               matched=stable['subject_hit'], feedback={k: stable[k] for k in
               ('line', 'point', 'intersection')}, extra=extra)
    for candidate in extra.values():
        candidate['matched'] = grade(dict(candidate, line=None, point=None,
                                          intersection=None), reference)['subject_hit']
        candidate['leading_views'] = [k for k in VIEWS if matches(candidate, data[k][0])]
    return row


def summarize(rows):
    report = dict(photos=len(rows), controls=sum(r['control'] for r in rows.values()),
                  selected=sum(r['selected'] for r in rows.values()),
                  matched=sum(r['matched'] for r in rows.values()))
    for method in METHODS:
        counts = dict(recovered=[], wrong_subject=[], on_controls=[])
        for name, row in rows.items():
            candidate = row['extra'].get(method)
            if candidate:
                key = 'recovered' if candidate['matched'] else (
                    'on_controls' if row['control'] else 'wrong_subject')
                counts[key].append(name)
        report[method] = counts
    return report


def study():
    rows, batches = {}, {}
    for batch, (scores, raw) in BATCHES.items():
        subset = {}
        for name, sample in read(ROOT/scores).items():
            data = read(ROOT/raw/(name+'.json'))
            subset[batch+'/'+name] = evaluate(data, sample)
        batches[batch] = summarize(subset)
        rows.update(subset)
    return dict(summary=summarize(rows), batches=batches, rows=rows)


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
