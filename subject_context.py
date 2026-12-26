"""Offline comparison of cross-class competition after the locked area filter."""
import json
from pathlib import Path
import sys

from area_trial import LABELS, ROOT, study
from candidate_ranks import tracks
from cross_view_review import matches
from line_competition import VIEWS, area, read, reference, select


def context(data, split):
    top = [data[v][0] for v in VIEWS]
    label = top[0]['label']
    sizes = [area(p) for p in top]
    rivals = []
    for path in tracks(data):
        if path[0][1]['label'] == label:
            continue
        shares = [size / (size + area(p)) for size, (_, p) in zip(sizes, path)]
        rivals.append(dict(label=path[0][1]['label'], ranks=[i for i, _ in path],
                           shares=shares))
    return dict(areas=sizes, rivals=rivals, any_rival=bool(rivals),
                larger=any(max(r['shares']) < .5 for r in rivals),
                below_split=any(min(r['shares']) < split for r in rivals))


def audit(folder):
    trial = read(folder/'results.json')
    if study(folder) != trial:
        raise ValueError('Trial replay differs from saved results')
    labels = read(LABELS)
    rows = {}
    for name, claim in trial['rows'].items():
        if claim['share'] < trial['split']:
            continue
        data = read(folder/'r18'/(name+'.json'))
        row = context(data, trial['split'])
        ref = reference(labels[name])
        target = dict(label=ref['category'], box=ref['subject'])
        row['target_paths'] = [
            [rank for rank, _ in path] for path in tracks(data)
            if target['box'] and all(matches(p, target) for _, p in path)]
        rows[name] = dict(row, label=claim['label'], category=ref['category'],
                          supported=claim['supported'])
    summary = {}
    for key in ('any_rival', 'larger', 'below_split'):
        summary[key] = dict(lost=[n for n,r in rows.items() if r[key] and r['supported']],
                            prevented=[n for n,r in rows.items() if r[key] and not r['supported']])
    controls = {}
    for name, label in labels.items():
        data = read(folder/'r18'/(name+'.json'))
        pick = select(data, 'stable')
        if not pick['label'] or pick['line']:
            continue
        row = context(data, trial['split'])
        ref = reference(label)
        target = dict(label=ref['category'], box=ref['subject'])
        controls[name] = dict(row, label=pick['label'], category=ref['category'],
                              matched=bool(target['box'] and matches(pick, target)))
    return dict(views=VIEWS, split=trial['split'], summary=summary, rows=rows,
                non_line_controls=controls)


if __name__ == '__main__':
    report = audit(ROOT/'area-trial-01')
    with Path(sys.argv[1]).open('x') as out:
        json.dump(report, out, indent=2)
        out.write('\n')
