"""Local four-view text proposals, with reading and location graded separately."""
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys

from identity_score import contains, overlap
from subject_probes import VIEWS

METHODS = ('rectangles', 'words')


def center(rect):
    l,t,r,b = rect
    return ((l+r)/2, (t+b)/2)


def mutual(a,b):
    return contains(a,center(b)) and contains(b,center(a))


def stable(views):
    keep = []
    for item in views['gray']:
        pools = [[p for p in views[v] if mutual(item['box'],p['box'])] for v in VIEWS[1:]]
        if any(all(mutual(a['box'],b['box']) for a,b in combinations(path,2))
               for path in product(*pools)):
            keep.append(item)
    return keep


def normalize(text):
    return ''.join(c for c in text.casefold() if c.isalnum())


def score(items, refs, incidental):
    rows = []
    for item in items:
        box = item['box']
        hits = [k for k,b in refs.items() if mutual(box,b[:4])]
        contained = [k for k,b in refs.items() if contains(box,center(b[:4]))]
        hit = hits[0] if len(hits)==1 and len(contained)==1 else None
        rows.append(dict(item, hit=hit, spans=contained,
                         extras=[k for k,b in incidental.items() if contains(b,center(box))],
                         iou=overlap(box,refs[hit][:4]) if hit else None,
                         correct=normalize(item['text'])==normalize(refs[hit][4])
                         if hit and 'text' in item else None))
    return rows


def bounds(rects,w,h):
    return {k:[l/w,t/h,r/w,b/h,*rest] for k,(l,t,r,b,*rest) in rects.items()}


def evaluate(raw,marks):
    output = {}
    for name,(group,(w,h),targets,extras) in marks.items():
        refs,incidental = bounds(targets,w,h),bounds(extras,w,h)
        results = {}
        for method in METHODS:
            views = {}
            for v in VIEWS:
                views[v] = []
                for item in raw[name][v][method]:
                    l,t,r,b = item['box']
                    views[v].append(dict(item,box=[1-r,t,1-l,b] if v=='mirror' else [l,t,r,b]))
            views['stable'] = stable(views)
            results[method] = {v:score(items,refs,incidental) for v,items in views.items()}
        output[name] = dict(group=group,targets=refs,incidental=incidental,results=results)
    return output


def run(binary, marks):
    paths = [Path(f'results/identity-{group}-02/{name}.jpg/{view}.png')
             for name,(group,*_) in marks.items() for view in VIEWS]
    lines = subprocess.check_output([binary,*paths],text=True).splitlines()
    if len(lines)!=len(paths):
        raise ValueError('Expected one response per view')
    responses = iter(lines)
    return {k:{v:json.loads(next(responses)) for v in VIEWS} for k in marks}


if __name__=='__main__':
    binary, folder = sys.argv[1],Path(sys.argv[2])
    marks = json.loads(Path('text_locations.json').read_text())
    folder.mkdir()
    raw = run(binary,marks)
    with (folder/'raw.json').open('x') as stream:
        json.dump(raw,stream,indent=2,ensure_ascii=False)
    with (folder/'scores.json').open('x') as stream:
        json.dump(evaluate(raw,marks),stream,indent=2,ensure_ascii=False)
