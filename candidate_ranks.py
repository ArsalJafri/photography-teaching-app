"""Compare all coherent four-view tracks on abstentions. No placement outputs."""
from pathlib import Path
import json
import sys

from candidate_retention import BATCHES, ROOT, VIEWS, matches, read


def tracks(data):
    pools = [[(rank, p) for rank, p in enumerate(data[k], 1) if p['score'] >= .5]
             for k in VIEWS]

    def extend(path):
        if len(path) == len(pools):
            yield path
            return
        for pair in pools[len(path)]:
            if all(matches(pair[1], old) for _, old in path):
                yield from extend(path + [pair])

    return list(extend([]))


def choices(paths):
    if not paths:
        return {}
    costs = [sum(rank for rank, _ in path) for path in paths]
    best = min(costs)
    if costs.count(best) > 1:
        return {}
    winner = paths[costs.index(best)]
    candidate = dict(label=winner[0][1]['label'], box=winner[0][1]['box'],
                     ranks=[rank for rank, _ in winner])
    result = dict(rank_sum=candidate)
    if len(paths) == 1:
        result['unique'] = candidate
    return result


def diagnose(data, ref):
    paths = tracks(data)
    picks = choices(paths)
    target = dict(label=ref['category'], box=ref['subject']) if ref['subject'] else None
    ranks = None
    if target:
        ranks = [[i for i, p in enumerate(data[k], 1) if p['score'] >= .5 and matches(p, target)]
                 for k in VIEWS]
    return dict(paths=len(paths), reference_ranks=ranks,
                coherent_target=bool(target and any(all(matches(p, target) for _, p in path)
                                                      for path in paths)),
                picks={k: dict(p, matched=bool(target and matches(p, target))) for k,p in picks.items()})


def study():
    rows = {}
    for batch, (scores, raw) in BATCHES.items():
        for name, sample in read(ROOT/scores).items():
            if not sample['stable']['box']:
                rows[batch+'/'+name] = diagnose(read(ROOT/raw/(name+'.json')), sample['reference'])
    return rows


if __name__ == '__main__':
    rows = study()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(rows, f, indent=2)
        f.write('\n')
