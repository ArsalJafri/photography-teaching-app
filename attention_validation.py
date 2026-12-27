"""Frozen spatial comparison. Grade only after selecting the original R18 cohorts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from PIL import Image

from attention_score import ROOT, read, signals, summarize, votes, whole
from line_competition import evidence, grade, select
from semantic_study import infer, load_detector
from vision_study import gray


def cohort(data, split):
    pick = select(data, 'stable')
    if not pick['label']:
        return 'abstained', pick
    if not pick['line']:
        return 'non_line_controls', pick
    return ('rows' if evidence(data)['share'] >= split else 'filtered'), pick


def compare(folder, labels, split):
    groups = {'rows': {}, 'non_line_controls': {}}
    filtered, abstained, targets = [], [], []
    for name, mark in labels.items():
        group, pick = cohort(read(folder/'r18'/(name+'.json')), split)
        ref = whole(mark)
        if ref['line']:
            targets.append(name)
        if group == 'filtered':
            filtered.append(name)
            continue
        if group == 'abstained':
            abstained.append(name)
            continue
        points, gemma, masks = signals(folder,name)
        grades = grade(pick, ref)
        supported = grades['line_hit' if group == 'rows' else 'subject_hit']
        row = dict(points=points, language=gemma, foreground_centers=masks, primary=pick,
                   supported=supported, support=votes(points, pick['box']))
        if ref['subject']:
            row.update(reference=ref['subject'], localized=votes(points, ref['subject']))
        groups[group][name] = row
    return dict(photos=len(labels), targets=targets, filtered=filtered, abstained=abstained,
                split=split, **{k:dict(cases=v, support=summarize(v,'support'))
                                for k,v in groups.items()})


def inputs(source):
    hashes = read(source/'hashes.json')
    images = {}
    for name, digest in hashes.items():
        path = source/name
        if path.name != name or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(name)
        images[name] = path
    if len(set(hashes.values())) != len(images):
        raise ValueError('Duplicate photos')
    return images


if __name__ == '__main__':
    command, src, dst = sys.argv[1:]
    source, folder = Path(src), Path(dst)
    images = inputs(source)
    split = read(ROOT/'area-calibration-01.json')['split']
    if command == 'infer':
        infer(load_detector(Path('fixtures/semantic-models/r18')), images, folder/'r18')
    elif command == 'prepare':
        out = folder/'gray'
        out.mkdir()
        for name, path in images.items():
            group, _ = cohort(read(folder/'r18'/(name+'.json')), split)
            if group in ('rows','non_line_controls'):
                with Image.open(path) as im:
                    gray(im.convert('RGB')).save(out/(name+'.png'))
    elif command == 'score':
        labels = read(source/'marks.json')
        if labels.keys() != images.keys():
            raise ValueError('Photo and mark membership differs')
        result = compare(folder, labels, split)
        result['hashes'] = {k:sha256((source/k).read_bytes()).hexdigest()
                            for k in ('marks.json','hashes.json')}
        with (folder/'results.json').open('x') as f:
            json.dump(result, f, indent=2)
            f.write('\n')
    else:
        raise ValueError(command)
