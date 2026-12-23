"""Offline whole-subject study. Use saved proposals in original coordinates."""
import json
from pathlib import Path
import sys

from competition_review import BATCHES
from placement_layers import ROOT, VIEWS, center, contains, grade, predict, read

SETS = {**BATCHES, 'competition': ('competition-validation-01/scores.json',
                                   'competition-validation-01/raw')}
METHODS = ('stable', 'anchor', 'reciprocal')


def matches(a, b):
    return (a['label'] == b['label'] and contains(a['box'], center(b['box']))
            and contains(b['box'], center(a['box'])))


def select(data, method):
    """Anchor on gray. Reciprocal requires a unique match in both directions."""
    if method not in METHODS:
        raise ValueError(method)
    pools = {k: [p for p in data[k] if p['score'] >= .5] for k in VIEWS}
    if method != 'stable' and pools['gray']:
        anchor = pools['gray'][0]
        for k in VIEWS[1:]:
            candidates = [p for p in pools[k] if matches(anchor, p)]
            if method == 'reciprocal' and (
                    len(candidates) != 1 or
                    sum(matches(candidates[0], p) for p in pools['gray']) != 1):
                candidates = []
            pools[k] = candidates
    # Reuse all pairwise and placement checks. No focal evidence in this study.
    return predict(pools, {'face': {'point': None}}, {k: {} for k in VIEWS}, 'stable')


def evaluate(data, sample):
    picks = {m: select(data, m) for m in METHODS}
    for key in ('label', 'box', 'line'):
        if picks['stable'][key] != sample['stable'][key]:
            raise ValueError('Saved prediction mismatch for ' + key)
    ref = sample['reference']
    row = {'control': ref['subject'] is None, 'target': ref['line']}
    for m, p in picks.items():
        score = grade(p, ref)
        row[m] = dict(label=p['label'], subject_hit=score['subject_hit'],
                      line=p['line'], line_hit=score['line_hit'])
    return row


def summarize(rows, method):
    report = {}
    for name, row in rows.items():
        p = row[method]
        prev = row['stable']
        for key, flag in {
            'subjects': p['subject_hit'],
            'unsupported_subjects': p['label'] and not p['subject_hit'],
            'control_selections': row['control'] and p['label'],
            'control_claims': row['control'] and p['line'],
            'supported': p['line_hit'],
            'unsupported': p['line'] and not p['line_hit'],
            'missed': row['target'] and not p['line_hit'],
            'gained': p['line_hit'] and not prev['line_hit'],
            'lost': prev['line_hit'] and not p['line_hit'],
            'new_errors': p['line'] and not p['line_hit'] and p['line'] != prev['line'],
        }.items():
            report.setdefault(key, [])
            if flag:
                report[key].append(name)
    return report


def study():
    rows = {}
    for batch, (scores, folder) in SETS.items():
        for name, sample in read(ROOT/scores).items():
            rows[batch+'/'+name] = evaluate(read(ROOT/folder/(name+'.json')), sample)
    return dict(rows=rows, summary={m: summarize(rows, m) for m in METHODS})


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
