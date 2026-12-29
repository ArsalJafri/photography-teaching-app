"""Replay explicit sign corrections against frozen methods on separate photos."""
import argparse
import json
import math
from pathlib import Path

from sign_study import MARKS, METHODS, details, read
from text_fresh import report

BATCH = 'text-fresh-01'


def metrics(rows, method):
    subjects = [s for row in rows for s in row[method]['subjects'].values()]
    controls = [row[method] for row in rows if not row[method]['subjects']]
    return dict(signs=len(subjects), located=sum(s['located'] for s in subjects),
                exact=sum(s['exact'] for s in subjects),
                positive_photos=len(rows)-len(controls),
                reached=sum(any(s['located'] for s in r[method]['subjects'].values()) for r in rows),
                controls=len(controls), false_control_photos=sum(bool(c['accepted']) for c in controls),
                unassigned=sum(len(r[method]['unassigned']) for r in rows))


def compare(data, excluded, source, candidate):
    rest = {name:r for name,r in data.items() if name not in excluded}
    gains, losses = [], []
    for name,row in rest.items():
        for key,old in row[source]['subjects'].items():
            new = row[candidate]['subjects'][key]
            if old['located']!=new['located']:
                (gains if new['located'] else losses).append([name,key])
    return dict(photos=list(rest), before=metrics(rest.values(),source),
                after=metrics(rest.values(),candidate), gains=gains, losses=losses)


def replay(data, corrections, zones):
    if corrections.get('batch')!=BATCH or not corrections.get('corrections'):
        raise ValueError('Expected explicit corrections for the independent sign study')
    excluded, trials, pending = set(), {}, []
    for event in corrections['corrections']:
        name, method, kind, point = (event[k] for k in ('photo','method','kind','point'))
        if (name not in data or method not in METHODS or kind not in ('miss','wrong','subject')
                or not isinstance(point,list) or len(point)!=2
                or not all(type(p) in (int,float) and math.isfinite(p) and 0<=p<=1 for p in point)):
            raise ValueError('Invalid correction')
        excluded.add(name)
        x,y = point
        hits = [d for d in zones[name] if d['box'][0]<=x<=d['box'][2] and d['box'][1]<=y<=d['box'][3]]
        key = hits[0]['kind'] if len(hits)==1 else None
        reference = data[name][method]['subjects'].get(key)
        if kind!='miss' or not reference or reference['located']:
            pending.append(dict(photo=name,method=method,kind=kind,point=point))
            continue
        candidate = next(m for m in METHODS if m!=method)
        recovered = data[name][candidate]['subjects'][key]['located']
        trials[name,key,method] = dict(photo=name,subject=key,source=method,
                                        candidate=candidate,recovered=recovered)
    checks = {t['source']:compare(data,excluded,t['source'],t['candidate'])
              for t in trials.values() if t['recovered']}
    return dict(excluded=sorted(excluded),reference_misses=list(trials.values()),
                needs_review=pending,other_photos=checks)


def examples(data,zones):
    """One simulated correction per known miss, never recorded as user feedback."""
    for name,row in data.items():
        for method in METHODS:
            for key,subject in row[method]['subjects'].items():
                if subject['located']:
                    continue
                l,t,r,b = next(d['box'] for d in zones[name] if d['kind']==key)
                yield dict(photo=name,method=method,kind='miss',point=[(l+r)/2,(t+b)/2])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--examples',action='store_true')
    group.add_argument('--corrections',type=Path)
    args = parser.parse_args()
    data = report(Path('results')/BATCH)
    marks,notes = read(MARKS),read(Path('sign_details.json'))
    zones = {n:details(n,marks,notes) for n in data}
    if args.examples:
        result = dict(simulated=[replay(data,dict(batch=BATCH,corrections=[e]),zones)
                                 for e in examples(data,zones)])
    else:
        result = replay(data,read(args.corrections),zones)
    print(json.dumps(result,indent=2,allow_nan=False))
