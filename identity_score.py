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
        row = {arm: score(scene, predictions[name][arm]) for arm in ARMS}
        for arm, result in row.items():
            result['lost_controls'] = sorted(set(row['retained']['controls'])-set(result['controls']))
        rows[name] = row
    return rows


if __name__ == '__main__':
    refs, arms, output = map(Path, sys.argv[1:])
    rows = evaluate(json.loads(refs.read_text()), json.loads(arms.read_text()))
    with output.open('x') as stream:
        json.dump(rows, stream, indent=2)
