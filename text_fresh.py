"""Paired local evaluation on the independent Commons sign batch."""
import argparse
import json
from pathlib import Path

from text_confirm import confirmed
from text_context import run
from text_stress import read, subjects
from text_target import TARGET, outlined
from text_tiles import detect as tile_detect
from text_transfer import measure, prepare

MARKS = Path('text_fresh.json')
SOURCE = Path('fixtures/text-fresh-01')


def detect(folder,binary):
    marks = read(MARKS)
    folder.mkdir()
    prepare(folder,marks,'text_fresh_hashes.json',sources=SOURCE)
    for scale in (1,2):
        measure(binary,folder,marks,scale)
    a,b = [read(folder/f'x{s}/scores.json') for s in (1,2)]
    with (folder/'confirmed.json').open('x') as f:
        json.dump({k:confirmed(r,b[k]) for k,r in a.items()},f,ensure_ascii=False)


def candidates(folder,method):
    if method=='confirmed':
        return read(folder/'confirmed.json')
    return {k:r['tiles'] for k,r in read(folder/'tiles/scores.json').items()}


def cases(method):
    def select(folder):
        for name,items in candidates(folder,method).items():
            for i,p in enumerate(items):
                yield f'{method}-{name}-{i}',folder/(name+'.jpg'),p
    return select


def summarize(row,items):
    accepted = [r['region'] for r in items if r['accepted']]
    return dict(subjects=subjects(row,accepted),proposed=len(items),accepted=len(accepted),
                lines=sorted({p['hit'] for p in accepted if p['hit']}),
                unassigned=[p for p in accepted if not p['hit']])


def report(folder):
    scores = read(folder/'x1/scores.json')
    out = {k:{} for k in scores}
    for method in ('confirmed','tiles'):
        reviews = read(folder/method/'context/review.json')
        for k,ps in candidates(folder,method).items():
            items = [reviews[f'{method}-{k}-{i}'] for i in range(len(ps))]
            if [item['region'] for item in items]!=ps:
                raise ValueError(k)
            out[k][method] = summarize(scores[k],items)
    return out


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('step',choices=['detect','tiles','original','outlined','report'])
    parser.add_argument('--binary')
    args = parser.parse_args()
    folder = args.folder
    if args.step in ('detect','tiles') and not args.binary:
        parser.error('--binary required for detection')
    if args.step=='detect':
        detect(folder,args.binary)
    elif args.step=='tiles':
        tile_detect(args.binary,folder/'tiles',MARKS,folder)
    elif args.step=='original':
        (folder/'confirmed').mkdir(exist_ok=True)
        run(folder,folder/'confirmed/context',cases('confirmed'))
    elif args.step=='outlined':
        run(folder,folder/'tiles/context',cases('tiles'),outlined,TARGET)
    else:
        with (folder/'report.json').open('x') as f:
            json.dump(report(folder),f,indent=2,ensure_ascii=False)
