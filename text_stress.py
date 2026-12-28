"""Audit physical signs using preassigned subject IDs, never merging proposals."""
import argparse
import json
from pathlib import Path

from text_confirm import compare
from text_context import run
from text_transfer import prepare, measure
from text_trial import bounds


def read(path):
    return json.loads(path.read_text())


def subjects(row, proposals):
    ids = {key.split('.')[0] for key in row['targets']}
    result = {}
    for name in sorted(ids):
        hits = [p for p in proposals if p['hit'] and p['hit'].split('.')[0]==name]
        result[name] = dict(located=bool(hits), exact=any(p['correct'] for p in hits))
    return result


def cases(folder):
    for name,row in read(folder/'compare.json').items():
        for i,p in enumerate(row['confirmed']):
            yield f'auto-{name}-{i}',folder/(name+'.jpg'),p
    for name,(_,size,_,extras) in read(Path('text_stress.json')).items():
        for label,box in bounds(extras,*size).items():
            yield f'probe-{name}-{label}',folder/(name+'.jpg'),dict(box=box,expected='other')


def detect(folder,binary):
    marks = read(Path('text_stress.json'))
    folder.mkdir()
    prepare(folder,marks,'text_stress_hashes.json',(398,600))
    for scale in (1,2):
        measure(binary,folder,marks,scale)
    data = compare(*(read(folder/f'x{s}/scores.json') for s in (1,2)))
    with (folder/'compare.json').open('x') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)


def audit(folder):
    reviews = read(folder/'context/review.json')
    report = {}
    for name,row in read(folder/'compare.json').items():
        accepted = [p for i,p in enumerate(row['confirmed']) if reviews[f'auto-{name}-{i}']['accepted']]
        report[name] = {method:subjects(row,ps) for method,ps in (
            ('native',row['native']),('confirmed',row['confirmed']),('context',accepted))}
        report[name]['unassigned'] = [p for p in accepted if not p['hit']]
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--detect')
    parser.add_argument('--context',action='store_true')
    args = parser.parse_args()
    if args.detect:
        detect(args.folder,args.detect)
    if args.context:
        run(args.folder,args.folder/'context',cases)
        with (args.folder/'subjects.json').open('x') as f:
            json.dump(audit(args.folder),f,indent=2,ensure_ascii=False)
