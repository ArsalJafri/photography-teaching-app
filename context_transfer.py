"""Replay only frozen calibration IDs. Never fit a threshold here."""
import json
from pathlib import Path
import sys

from line_competition import BATCHES, ROOT, evidence, read
from subject_context import context


def outcomes(rows):
    result = {}
    for method in ('locked', 'any_rival', 'larger', 'below_split'):
        kept = [r for r in rows if r['retained'] and (method == 'locked' or not r[method])]
        count = sum(r['supported'] for r in kept)
        result[method] = dict(supported=count, unsupported=len(kept)-count)
    return result


def replay():
    calibration = read(ROOT/'area-calibration-01.json')
    split = calibration['split']
    prior = read(ROOT/'line-competition-01.json')['rows']
    people = read(ROOT/'people-lines-01/results.json')['rows']
    folders = {key: pair[1] for key, pair in BATCHES.items()}
    folders.update(independent='paired-validation-01/r18', people='people-lines-01/r18')
    rows = {}
    for key in calibration['training']:
        batch, name = key.split('/')
        saved = people[name] if batch == 'people' else prior[key]
        data = read(ROOT/folders[batch]/(name+'.json'))
        claim = evidence(data)
        if (key in rows or saved.get('user') is not None or not claim
                or any(saved[k] != v for k, v in claim.items())):
            raise ValueError('Invalid calibration claim '+key)
        rows[key] = dict(context(data, split), batch=batch, label=claim['label'],
                         retained=claim['share'] >= split, supported=saved['supported'])

    def groups(field):
        return {v: outcomes([r for r in rows.values() if r[field] == v])
                for v in sorted({r[field] for r in rows.values()})}

    return dict(split=split, overall=outcomes(rows.values()), batches=groups('batch'),
                labels=groups('label'), rows=rows)


if __name__ == '__main__':
    result = replay()
    with Path(sys.argv[1]).open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
