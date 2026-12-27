"""Replay creator images locally. Guides never enter inference."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from candidate_ranks import diagnose
from line_competition import evidence, grade, read, select
from placement_layers import ROOT, center, third
from semantic_study import infer, load_detector, sources
from subject_context import context

SOURCE = ROOT/'reel-review'
MODELS = ('r18', 'dino')


def inputs():
    images = {}
    for entry in Path('creator_inputs.sha256').read_text().splitlines():
        digest, filename = entry.split()
        path = Path(filename)
        if (path.parent != SOURCE/'inputs' or path.name in images
                or sha256(path.read_bytes()).hexdigest() != digest):
            raise ValueError(filename)
        images[path.name] = path
    return images


def whole(label):
    name, (w, h), box, detail = label
    if detail:
        raise ValueError('Whole-subject marks only')
    rect = [x/s for x, s in zip(box, (w,h,w,h), strict=True)] if box else None
    return dict(category=name if rect else None, subject=rect, detail=None,
                line=third(center(rect)[0]) if rect else None, intersection=None)


def evaluate(data, split, label):
    pick = select(data, 'stable')
    claim = evidence(data)
    row = dict(pick=pick, claim=claim)
    if claim:
        row['competition'] = context(data, split)
        row['locked'] = claim['share'] >= split
        row['retained'] = row['locked'] and not row['competition']['larger']
    if label:
        ref = whole(label)
        row.update(reference=ref, grade=grade(pick, ref), candidates=diagnose(data, ref))
    return row


def score(folder):
    labels = read(Path('creator_subjects.json'))
    techniques = {r['id']+'.png':r['technique'] for r in read(SOURCE/'reference.json')}
    images = inputs()
    if images.keys() != techniques.keys() or set(labels) != {
            n for n,t in techniques.items() if t == 'thirds'}:
        raise ValueError('Creator membership mismatch')
    split = read(ROOT/'area-calibration-01.json')['split']
    rows = {}
    for name in images:
        row = dict(technique=techniques[name], prior_diagnostic=name in sources('diagnostics'))
        for model in MODELS:
            row[model] = evaluate(read(folder/model/(name+'.json')), split, labels.get(name))
        rows[name] = row
    return dict(split=split, rows=rows)


if __name__ == '__main__':
    command, path = sys.argv[1:]
    folder = Path(path)
    if command == 'infer':
        images = inputs()
        folder.mkdir()
        for model in MODELS:
            infer(load_detector(Path('fixtures/semantic-models', model)), images, folder/model)
    elif command == 'score':
        result = score(folder)
        with (folder/'results.json').open('x') as out:
            json.dump(result, out, indent=2)
            out.write('\n')
    else:
        raise ValueError(command)
