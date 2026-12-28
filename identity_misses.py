"""Audit saved proposals against frozen identity marks, without changing grades."""
from itertools import combinations, product
import json
from pathlib import Path
import sys

from identity_score import overlap
from identity_trial import canonical, matches
from subject_probes import inspect, VIEWS

CASES = {'main': ('s21', 's3', 't18', 'a6'), 'check': ('r3', 'n36', 'hc2')}


def evidence(scene, data):
    points = {key: obj['point'] for key, obj in scene['subjects'].items()}
    targets = {key: obj for key, obj in scene['subjects'].items()
               if obj['label'] == scene['target']}
    result = {}
    for view in VIEWS:
        boxes = data[view]
        hits = {hit['rank']: hit['covers'] for hit in inspect(points, boxes)}
        rows = []
        for rank, item in enumerate(boxes, 1):
            iou = {key: overlap(obj['box'], item['box']) for key, obj in targets.items()}
            if any(iou.values()) or rank in hits or canonical(item['label']) == scene['target']:
                rows.append(dict(item, rank=rank, covers=hits.get(rank, []), iou=iou))
        result[view] = dict(saved=len(boxes), proposals=rows)
    return result


def paths(views, key):
    """Test geometry at all saved scores. Keep parallel paths, never count as subjects."""
    pools = [[p for p in views[v]['proposals'] if key in p['covers']] for v in VIEWS]
    return [dict(label=path[0]['label'], ranks=[p['rank'] for p in path],
                 minimum_score=min(p['score'] for p in path),
                 minimum_iou=min(p['iou'][key] for p in path))
            for path in product(*pools) if all(matches(a,b) for a,b in combinations(path,2))]


def audit(root):
    result = {}
    for group, ids in CASES.items():
        batch = f'identity-{group}-02'
        folder = root / 'results' / batch
        refs = json.loads((root / f'identity_{group}_references.json').read_text())
        scores = json.loads((folder / 'scores.json').read_text())
        for stem in ids:
            name = stem+'.jpg'
            scene = refs[name]
            row = scores[name]
            if any(row[arm]['targets'] for arm in ('retained','renamed')):
                raise ValueError(f'Expected missed targets in {name}')
            data = json.loads((folder / 'r18' / (name+'.json')).read_text())
            views = evidence(scene, data)
            tracks = {key: paths(views,key) for key, obj in scene['subjects'].items()
                      if obj['label'] == scene['target']}
            result[f'{batch}/{name}'] = dict(scene=scene, views=views, paths=tracks,
                retained=row['retained']['evidence'], renamed=row['renamed']['evidence'])
    return result


if __name__ == '__main__':
    result = audit(Path.cwd())
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(result, stream, indent=2)
