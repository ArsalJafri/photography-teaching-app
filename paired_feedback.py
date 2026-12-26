"""Compare suppression of existing boat lines. No new feedback from recovered boxes."""
from pathlib import Path
import sys
import json

from boat_agreement import BATCHES, ROOT, read, select, compatible, VIEWS, tracks
from placement_layers import grade, reference


def multiple(data):
    paths = tracks({k: [p for p in data[k] if p['label'] == 'boat'] for k in VIEWS})
    return any(not compatible(a, b) for i, a in enumerate(paths) for b in paths[:i])


def audit(data, ref, row):
    pick = select(data, 'stable')
    if row['picks']['r18'] != (pick['box'] if pick['label'] == 'boat' else None):
        raise ValueError('Primary selection mismatch')
    if not row['picks']['r18']:
        return None
    if row['picks']['combined'] not in (None, pick['box']):
        raise ValueError('Secondary model changed a primary boat')
    score = grade(pick, ref)
    return dict(subject_hit=score['subject_hit'], line=pick['line'], line_hit=score['line_hit'],
                primary=True, single=not multiple(data), paired=not row['competing'])


def study():
    results = {}
    first = read(ROOT/'boat-agreement-01.json')['rows']
    for batch, (scores, raw) in BATCHES.items():
        for name, sample in read(ROOT/scores).items():
            key = batch+'/'+name
            if key in first:
                results[key] = audit(read(ROOT/raw/(name+'.json')), sample['reference'], first[key])
    folder = ROOT/'paired-validation-01'
    second = read(folder/'results.json')['rows']
    for name, label in read(Path('subject_paired.json')).items():
        results['independent/'+name] = audit(read(folder/'r18'/(name+'.json')),
                                              reference(label), second[name])
    return {key: v for key, v in results.items() if v is not None}


if __name__ == '__main__':
    results = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(results, f, indent=2)
        f.write('\n')
