"""Measure frozen text localization separately at native and doubled resolution."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image
from identity_trial import views
from text_trial import VIEWS, evaluate, mutual, normalize


def paired(row):
    gray = row['results']['words']['gray']
    proposals = []
    for p in row['results']['rectangles']['stable']:
        readers = [w for w in gray if mutual(w['box'],p['box'])]
        label = readers[0].get('text') if len(readers)==1 else None
        correct = None
        if label and p['hit']:
            correct = normalize(label)==normalize(row['targets'][p['hit']][4])
        proposals.append(dict(p, readers=len(readers), text=label, correct=correct))
    return proposals


def prepare(folder, marks, manifest='text_transfer_hashes.json', preview_size=(396,300), sources=Path('fixtures/identity-02')):
    hashes = json.loads(Path(manifest).read_text())
    if hashes.keys()!=marks.keys():
        raise ValueError('Unexpected transfer membership')
    for name,(_,size,*_) in marks.items():
        source = sources/(name+'.jpg')
        if sha256(source.read_bytes()).hexdigest()!=hashes[name]:
            raise ValueError(name)
        dst = folder/(name+'.jpg')
        dst.mkdir()
        for view, image in views(Image.open(source).convert('RGB')):
            if view in VIEWS:
                image.save(dst/(view+'.png'))
                if view=='gray':
                    preview = image.copy()
                    preview.thumbnail(preview_size)
                    if list(preview.size)!=size:
                        raise ValueError(name)


def measure(binary, folder, marks, scale):
    out = folder/f'x{scale}'
    out.mkdir()
    raw = {}
    for name,(group,*_) in marks.items():
        source = folder if group=='transfer' else Path(f'results/identity-{group}-02')
        files = []
        for v in VIEWS:
            path = source/(name+'.jpg')/(v+'.png')
            if scale!=1:
                with Image.open(path) as image:
                    path = out/f'{name}-{v}.png'
                    image.resize((image.width*scale,image.height*scale),Image.Resampling.LANCZOS).save(path)
            files.append(path)
        lines = subprocess.check_output([binary,*files],text=True).splitlines()
        raw[name] = {v:json.loads(line) for v,line in zip(VIEWS,lines,strict=True)}
        print(scale,name,flush=True)
    with (out/'raw.json').open('x') as f:
        json.dump(raw,f,ensure_ascii=False)
    scores = evaluate(raw,marks)
    for row in scores.values():
        row['paired'] = paired(row)
    with (out/'scores.json').open('x') as f:
        json.dump(scores,f,ensure_ascii=False,indent=2)


if __name__=='__main__':
    binary, folder = sys.argv[1],Path(sys.argv[2])
    folder.mkdir()
    marks = json.loads(Path('text_transfer.json').read_text())
    prepare(folder,marks)
    original = Path('results/text-transfer-01')
    for name in marks:
        for view in VIEWS:
            path = Path(name+'.jpg')/(view+'.png')
            if (original/path).read_bytes() != (folder/path).read_bytes():
                raise ValueError(f'Frozen view changed: {path}')
    measure(binary,folder,marks,1)
    measure(binary,folder,marks | json.loads(Path('text_locations.json').read_text()),2)
