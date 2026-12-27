"""Offline independent anchor review. Responses stay separate from frozen grades."""
import base64
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys

from attention_score import ROOT, read
from placement_layers import contains

BATCHES = ('nested-01','attention-new-01')
STUDY = 'anchors-01'


def order(key):
    return sha256((STUDY+'/'+key).encode()).hexdigest()


def items():
    chosen = {}
    for batch in BATCHES:
        data = read(ROOT/batch/'results.json')
        lines = data['rows']['cases']
        controls = data['non_line_controls']['cases']
        for name in [*lines,*sorted(controls,key=lambda n:order(batch+'/'+n))[:len(lines)]]:
            key = batch+'/'+name
            chosen[key] = (lines if name in lines else controls)[name]
    return {key:chosen[key] for key in sorted(chosen,key=order)}


def page():
    photos = []
    for key in items():
        batch,name = key.split('/')
        raw = (ROOT/batch/'gray'/(name+'.png')).read_bytes()
        photos.append(dict(id=order(key)[:16],url='data:image/png;base64,'+
                           base64.b64encode(raw).decode('ascii')))
    template = Path('review/anchors.html').read_text()
    return template.replace('STUDY_ID', STUDY).replace('PHOTO_DATA',json.dumps(photos))


def interpret(point, case):
    if (not isinstance(point,list) or len(point)!=2 or
            any(type(x) not in (float,int) or not isfinite(x) or not 0<=x<=1 for x in point)):
        raise ValueError('Expected normalized coordinates')
    other = case['language'].get('box')
    return dict(point=point, primary=bool(contains(case['primary']['box'],point)),
                secondary=bool(other and contains(other,point)))


def score(reply):
    expected = {order(key)[:16]:(key,case) for key,case in items().items()}
    answers = reply['answers']
    if reply['study'] != STUDY or not isinstance(answers,dict) or answers.keys()!=expected.keys():
        raise ValueError('Review membership mismatch')
    rows = {}
    for ident, (key,case) in expected.items():
        answer = answers[ident]
        points = answer['anchors']
        if answer['choice'] not in ('anchors','scene','unsure') or not isinstance(points,list):
            raise ValueError('Invalid review')
        if (answer['choice']=='anchors') != bool(points):
            raise ValueError('Missing or unexpected marks')
        anchors = []
        for marked in points:
            label = marked['name']
            if not isinstance(label,str) or not label.strip():
                raise ValueError('Name each subject')
            anchors.append(dict(name=label,**interpret(marked['point'],case)))
        rows[key] = dict(choice=answer['choice'], anchors=anchors)
    return rows


if __name__ == '__main__':
    if sys.argv[1]=='build':
        html = page()
        with Path(sys.argv[2]).open('x') as f:
            f.write(html)
    elif sys.argv[1]=='score':
        result = score(read(Path(sys.argv[2])))
        with Path(sys.argv[3]).open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
    else:
        raise ValueError(sys.argv[1])
