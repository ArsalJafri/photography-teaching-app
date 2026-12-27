"""Frozen spatial support plus a separate, offline audit of abstentions."""
import json
from pathlib import Path
import sys

from attention_reciprocal import review, support
from attention_validation import Image, ROOT, gray, inputs, read, whole
from attention_score import language
from candidate_ranks import tracks
from placement_layers import center, grade, third


def candidate(data, other_box):
    # Resolve identity before asking which lines, if any, the candidate occupies.
    eligible = [path for path in tracks(data)
                if sum(rank == 1 for rank, _ in path) > len(path)/2
                and all(support(p['box'],other_box)['mutual'] for _,p in path)]
    if len(eligible) != 1:
        return None
    path = eligible[0]
    sides = {third(center(p['box'])[0]) for _,p in path}
    first = path[0][1]
    return dict(label=first['label'], box=first['box'], point=None, intersection=None,
                ranks=[rank for rank,_ in path], line=sides.pop() if len(sides)==1 else None)


def evaluate(folder, labels, language_folder=None):
    scores = read(folder/'results.json')
    groups = {k:review(scores[k]['cases']) for k in ('rows','non_line_controls')}
    recovered = {}
    for n in scores['abstained']:
        data = read(folder/'r18'/(n+'.json'))
        other = language(read((language_folder or folder)/'gemma'/(n+'.json')))
        pick = candidate(data,other.get('box'))
        if pick:
            grades = grade(pick,whole(labels[n]))
            recovered[n] = dict(pick=pick,gemma=other,grades=grades)
    return dict(groups=groups,recovered=recovered,targets=scores['targets'],
                abstentions=len(scores['abstained']))


if __name__ == '__main__':
    command, src, dst = sys.argv[1:]
    source, folder = Path(src),Path(dst)
    photos = inputs(source)
    if command == 'prepare':
        (folder/'gray').mkdir(parents=True)
        for n,path in photos.items():
            with Image.open(path) as im:
                gray(im.convert('RGB')).save(folder/'gray'/(n+'.png'))
    elif command == 'score':
        marks = read(source/'marks.json')
        if photos.keys() != marks.keys():
            raise ValueError('Membership mismatch')
        result = evaluate(folder,marks)
        with (folder/'nested.json').open('x') as out:
            json.dump(result,out,indent=2)
            out.write('\n')
    else:
        raise ValueError(command)
