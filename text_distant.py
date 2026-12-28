"""Locked location-only check on distant, tilted and partial lettering."""
import argparse
import json
from pathlib import Path

from text_confirm import compare
from text_context import run
from text_geometry import additional
from text_stress import read, subjects
from text_transfer import prepare, measure


def detect(folder,binary):
    marks = read(Path('text_distant.json'))
    folder.mkdir()
    prepare(folder,marks,'text_distant_hashes.json',(640,640))
    for scale in (1,2):
        measure(binary,folder,marks,scale)
    a,b = (read(folder/f'x{s}/scores.json') for s in (1,2))
    result = compare(a,b)
    for name,row in result.items():
        row['geometry'] = additional(a[name],b[name])
    with (folder/'compare.json').open('x') as f:
        json.dump(result,f,ensure_ascii=False,indent=2)


def cases(folder):
    for name,row in read(folder/'compare.json').items():
        for method in ('confirmed','geometry'):
            for i,p in enumerate(row[method]):
                yield f'{method}-{name}-{i}',folder/(name+'.jpg'),p


def locations(row,proposals):
    return [key for key,value in subjects(row,proposals).items() if value['located']]


def audit(folder):
    reviews = read(folder/'context/review.json')
    report = {}
    for name,row in read(folder/'compare.json').items():
        accepted = {method:[p for i,p in enumerate(row[method])
                           if reviews[f'{method}-{name}-{i}']['accepted']]
                    for method in ('confirmed','geometry')}
        report[name] = dict(marked=list(subjects(row,[])),native=locations(row,row['native']),
                            confirmed=locations(row,row['confirmed']),
                            after_context=locations(row,accepted['confirmed']),
                            with_geometry=locations(row,accepted['confirmed']+accepted['geometry']))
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
            json.dump(audit(args.folder),f,indent=2)
