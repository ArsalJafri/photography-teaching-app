"""Count individual identities and keep geometric evidence separate."""
import json
from pathlib import Path
import sys

from identity_trial import canonical
from placement_layers import contains

ARMS = ('single', 'retained', 'listed', 'renamed')


def overlap(a, b):
    def area(box):
        l,t,r,b = box
        return max(0,r-l)*max(0,b-t)
    intersection = area([max(a[0],b[0]), max(a[1],b[1]), min(a[2],b[2]), min(a[3],b[3])])
    return intersection / (area(a)+area(b)-intersection)


def score(scene, predictions):
    subjects = scene['subjects']
    target = scene['target']
    wanted = {key for key, obj in subjects.items() if obj['label'] == target}
    if bool(wanted) != scene['positive']:
        raise ValueError('Target marks disagree with scene type')
    found, evidence = set(), []
    for item in predictions:
        label, box = canonical(item['label']), item['box']
        covered = [k for k,obj in subjects.items() if contains(box, obj['point'])]
        eligible = [k for k in covered if subjects[k]['label'] == label]
        hit = eligible[0] if len(eligible) == 1 else None
        evidence.append(dict(label=label, box=box, covered=covered, hit=hit,
                             repeat=hit in found, ambiguous=len(eligible)>1,
                             iou=overlap(box, subjects[hit]['box']) if hit else None))
        if hit:
            found.add(hit)
    return dict(found=sorted(found), missed=sorted(subjects.keys()-found),
                targets=sorted(found & wanted), controls=sorted(found-wanted),
                false_target=not wanted and any(e['label']==target for e in evidence),
                abstained=not predictions, evidence=evidence)


def evaluate(scenes, predictions):
    if scenes.keys() != predictions.keys():
        raise ValueError('Incomplete or unexpected scenes')
    rows = {}
    for name, scene in scenes.items():
        row = {arm: score(scene, predictions[name][arm]) if predictions[name][arm] is not None
               else {key: predictions[name][key][arm] for key in ('incomplete', 'untested')
                     if predictions[name].get(key, {}).get(arm)} for arm in ARMS}
        for arm, result in row.items():
            if 'incomplete' in result or 'untested' in result:
                continue
            result['lost_controls'] = sorted(set(row['retained']['controls'])-set(result['controls']))
        rows[name] = row
    return rows


def summarize(scenes, rows):
    """Report paired changes without treating unmarked objects as errors."""
    from collections import Counter
    from statistics import median

    result = {}
    for arm in ARMS:
        totals = Counter()
        overlap_values = []
        review = {}
        for name, scene in scenes.items():
            item = rows[name][arm]
            if 'incomplete' in item or 'untested' in item:
                # Count each affected scene once. Preserve both view lists in rows.
                totals['incomplete' if 'incomplete' in item else 'untested'] += 1
                continue
            totals['complete'] += 1
            reference = rows[name]['retained']
            target = scene['target']
            totals['negative_scenes'] += int(not scene['positive'])
            totals['false_target_scenes'] += int(item['false_target'])
            totals['abstentions'] += int(item['abstained'])
            totals['lost_controls'] += len(item['lost_controls'])
            totals['targets'] += len(item['targets'])
            totals['controls'] += len(item['controls'])
            totals['gained_targets'] += len(set(item['targets']) - set(reference['targets']))
            totals['lost_targets'] += len(set(reference['targets']) - set(item['targets']))
            for obj in scene['subjects'].values():
                totals['named_targets' if obj['label'] == target else 'named_controls'] += 1
            for rank, box in enumerate(item['evidence'], 1):
                totals['boxes'] += 1
                totals['repeats'] += int(box['repeat'])
                if box['hit']:
                    overlap_values.append(box['iou'])
                if not box['hit'] or box['repeat'] or len(box['covered']) > 1:
                    review.setdefault(name, []).append(rank)
        result[arm] = dict(counts=dict(totals), review=review,
                           median_iou_all_matching_boxes=median(overlap_values) if overlap_values else None)
    return result


if __name__ == '__main__':
    refs, arms, output = map(Path, sys.argv[1:])
    scenes = json.loads(refs.read_text())
    rows = evaluate(scenes, json.loads(arms.read_text()))
    summary = summarize(scenes, rows)
    with output.open('x') as stream:
        json.dump(rows, stream, indent=2)
    with output.with_suffix('.summary.json').open('x') as stream:
        json.dump(summary, stream, indent=2)
