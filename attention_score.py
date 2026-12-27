"""Offline spatial support. These votes cannot create or move a line."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from attention_inputs import ROOT, read, sources
from creator_context import whole
from placement_layers import center, contains
from vision_study import mask_centers


def peak(array):
    if not np.isfinite(array).all():
        raise ValueError('Nonfinite attention')
    if array.min() == array.max():
        return None
    y, x = np.unravel_index(array.argmax(), array.shape)
    return [(int(x)+.5)/array.shape[1], (int(y)+.5)/array.shape[0]]


def language(response):
    reply = response['choices'][0]
    if reply['finish_reason'] != 'stop':
        return dict(status='incomplete', point=None)
    mark = json.loads(reply['message']['content'])
    label = mark['label'].strip().lower()
    y, x, b, r = mark['box_2d']
    if label == 'none':
        return dict(status='abstain', point=None)
    if not (0 <= x < r <= 1000 and 0 <= y < b <= 1000):
        return dict(status='invalid', point=None)
    box = [v/1000 for v in (x,y,r,b)]
    return dict(status='selected', label=label, box=box, point=list(center(box)))


def signals(folder, name):
    base = folder/'gray'
    with (base/(name+'.png.attention')).open('rb') as f:
        w, h = map(int, f.readline().split())
        heat = np.frombuffer(f.read(), dtype='<f4').reshape(h,w)
    with Image.open(base/(name+'.pgm')) as im:
        points = mask_centers(np.asarray(im))
    gemma = language(read(folder/'gemma'/(name+'.json')))
    gaze = np.load(folder/'deepgaze'/(name+'.npy'),allow_pickle=False)
    return dict(deepgaze=peak(gaze), apple=peak(heat), foreground=points[0] if len(points)==1 else None,
                gemma=gemma['point']), gemma, points


def votes(points, box):
    hit = {k:bool(box and p and contains(box,p)) for k,p in points.items()}
    count = sum(hit[k] for k in ('deepgaze','foreground','gemma'))
    apple_count = sum(hit[k] for k in ('apple','foreground','gemma'))
    return dict(hit, majority=count >= 2, unanimous=count==3, apple_majority=apple_count >= 2,
                center=bool(box and contains(box,[.5,.5])))


def summarize(rows, field):
    summary = {}
    for name, row in rows.items():
        if row.get(field) is None:
            continue
        for rule, hit in row[field].items():
            result = summary.setdefault(rule, dict(kept=[], lost=[], prevented=[], remaining=[]))
            key = ('kept' if hit else 'lost') if row['supported'] else (
                'remaining' if hit else 'prevented')
            result[key].append(name)
    return summary


def study(folder):
    trials = read(ROOT/'secondary-context-01/results.json')
    labels = read(Path('subject_area_trial.json'))
    creator = read(Path('creator_subjects.json'))
    groups = dict(rows={}, non_line_controls={}, creator={})
    for name in sources():
        points, gemma, masks = signals(folder,name)
        row = dict(points=points, language=gemma, foreground_centers=masks)
        if name in labels:
            group = 'rows' if name in trials['rows']['cases'] else 'non_line_controls'
            case = trials[group]['cases'][name]
            row.update(primary=case['primary'], supported=case['supported'],
                       support=votes(points, case['primary']['box']))
            mark = labels[name]
        else:
            group = 'creator'
            mark = creator.get(name)
        if mark and mark[2]:
            box = whole(mark)['subject']
            row.update(reference=box, localized=votes(points,box))
        groups[group][name] = row
    return {group:dict(cases=rows, support=summarize(rows,'support'),
                       localized={k:[n for n,r in rows.items() if r.get('localized',{}).get(k)]
                                  for k in votes(next(iter(rows.values()))['points'],None)},
                       targets=[n for n,r in rows.items() if 'reference' in r])
            for group, rows in groups.items()}


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    result = study(folder)
    with (folder/'results.json').open('x') as out:
        json.dump(result,out,indent=2)
        out.write('\n')
