"""Package the saved independent sign comparison for offline inspection."""
from base64 import b64encode
import json
from pathlib import Path
import sys

from text_fresh import MARKS, SOURCE, read, report
from text_fresh_review import METHODS, credit

# Interleave sign scenes and controls without giving away the answers.
ORDER = ('england2','mob1','rail7','van9','england8','beam5',
         'roads7','water9','rail8','ref20','mob3','water7')


VIEW_NAMES = {'gray':'grayscale','jpeg85':'compressed','half':'half-size','mirror':'mirrored'}


def decisions(name, method_reviews):
    evidence = []
    for key,r in method_reviews.items():
        if key.split('-')[1]!=name:
            continue
        region = r['region']
        rejected = [VIEW_NAMES[v] for v,label in r['answers'].items() if label!='sign']
        if set(r['answers'])!=set(VIEW_NAMES) or r['accepted']!= (not rejected):
            raise ValueError(key)
        evidence.append(dict(box=region['box'], line=region['hit'], rejected=rejected))
    return evidence


def details(name,marks,notes):
    _,(w,h),targets,_ = marks[name]
    result = []
    for (l,t,r,b),title,kind,comment in notes[name]:
        if not (0<=l<r<=w and 0<=t<b<=h):
            raise ValueError(title)
        lines = [key for key in targets if key.split('.')[0]==kind]
        if not lines and kind not in ('alternative','detail','screen','vehicle','reflection','unmarked'):
            raise ValueError(kind)
        result.append(dict(box=[l/w,t/h,r/w,b/h],title=title,kind=kind,lines=lines,comment=comment))
    if {line for detail in result for line in detail['lines']}!=set(targets):
        raise ValueError(name)
    return result


def scene(name, folder, scores, reviews, summary):
    targets = scores[name]['targets']
    image = (folder/(name+'.jpg')/'gray.png').read_bytes()
    item = dict(image='data:image/png;base64,'+b64encode(image).decode('ascii'),
                credit=credit(read(SOURCE/(name+'.credit.json'))),
                refs=[box[:4] for box in targets.values()],
                subjects=len({key.split('.')[0] for key in targets}))
    for method in METHODS:
        rows = [r['region'] for k,r in reviews[method].items()
                if k.startswith(f'{method}-{name}-') and r['accepted']]
        result = summary[name][method]
        if len(rows)!=result['accepted']:
            raise ValueError(name)
        item[method] = dict(count=sum(s['located'] for s in result['subjects'].values()),
                            matched=[p['box'] for p in rows if p['hit']],
                            extras=[p['box'] for p in rows if not p['hit']])
    return item


def build(folder):
    scores = read(folder/'x1/scores.json')
    reviews = {m:read(folder/m/'context/review.json') for m in METHODS}
    summary = read(folder/'report.json')
    if set(ORDER)!=set(scores) or len(ORDER)!=len(scores) or report(folder)!=summary:
        raise ValueError('The saved batch does not match the study')
    data = [scene(n,folder,scores,reviews,summary) for n in ORDER]
    notes,marks = read(Path('sign_details.json')),read(MARKS)
    for name,item in zip(ORDER,data,strict=True):
        item['id'] = name
        item['details'] = details(name,marks,notes)
        for m in METHODS:
            item[m]['evidence'] = decisions(name,reviews[m])
    payload = json.dumps(data,separators=(',',':')).replace('<',r'\u003c')
    return Path('sign_study.html').read_text().replace('__PHOTOS__',payload)


if __name__=='__main__':
    html = build(Path('results/text-fresh-01'))
    target = Path(sys.argv[1])
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('x') as f:
        f.write(html)
