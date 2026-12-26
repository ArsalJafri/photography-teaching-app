"""Compare same-boat agreement and competition without changing saved feedback."""
from pathlib import Path
import json
import sys

from boat_models import BATCHES, VIEWS, ROOT, read, select
from candidate_ranks import matches, tracks

METHODS = ('r18', 'both', 'unique', 'veto', 'combined')


def compatible(a, b):
    return all(matches(p, q) for _, p in a for _, q in b)


def shared_paths(first, second):
    paths = []
    for data in (first, second):
        boats = {k: [p for p in data[k] if p['label'] == 'boat'] for k in VIEWS}
        paths.append(tracks(boats))
    return [a+b for a in paths[0] for b in paths[1] if compatible(a, b)]


def candidates(first, second):
    shared = shared_paths(first, second)
    competing = any(not compatible(a, b) for i, a in enumerate(shared) for b in shared[:i])
    primary, peer = (select(data, 'stable') for data in (first, second))
    base = primary['box'] if primary['label'] == 'boat' else None
    both = base if base and peer['label'] == 'boat' and matches(primary, peer) else None
    # A recovery needs an unambiguous assignment, even among overlapping boxes.
    unique = shared[0][0][1]['box'] if len(shared) == 1 else None
    veto = None if competing else base
    # Recover only on a primary abstention and a stable secondary boat.
    extra = unique if not primary['box'] and peer['label'] == 'boat' and unique and matches(
        peer, dict(label='boat', box=unique)) else None
    return dict(shared=len(shared), competing=competing, leader=[primary['label'], peer['label']],
                picks=dict(r18=base, both=both, unique=unique, veto=veto, combined=veto or extra))


def evaluate(first, second, ref):
    row = candidates(first, second)
    target = dict(label=ref['category'], box=ref['subject'])
    row['control'] = not ref['subject']
    row['hits'] = {m: bool(box and ref['subject'] and matches(dict(label='boat', box=box), target))
                   for m, box in row['picks'].items()}
    return row


def summary(rows):
    result = {}
    for m in METHODS:
        groups = dict(hit=[], wrong=[], control=[])
        for key, row in rows.items():
            if row['picks'][m]:
                kind = 'hit' if row['hits'][m] else ('control' if row['control'] else 'wrong')
                groups[kind].append(key)
        result[m] = groups
    return result


def study():
    folder = ROOT/'boat-models-01'
    paired = read(folder/'comparison.json')
    rows = {}
    for batch, (scorefile, raw) in BATCHES.items():
        for name, sample in read(ROOT/scorefile).items():
            key = batch+'/'+name
            if key not in paired:
                continue
            row = evaluate(read(ROOT/raw/(name+'.json')), read(folder/batch/(name+'.json')),
                           sample['reference'])
            if row['leader'] != [paired[key][model]['label'] for model in ('r18','dino')]:
                raise ValueError('Mismatched predictions for '+key)
            rows[key] = row
    if rows.keys() != paired.keys():
        raise ValueError('Incomplete replay')
    return dict(rows=rows, summary=summary(rows))


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
