"""Replay boat masks with image resolution and detector bounds varied separately."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from semantic_scores import read, VIEWS
from semantic_study import views
from vessel_study import measure, mask_points


def audit(root, images, tmp):
    scores, masks, faces = (read(root / (key+'.json')) for key in ('scores','masks','faces'))
    labels = read(Path('visibility_audit.json'))
    rows, pending = {}, {}
    for name, result in scores.items():
        key = Path(name).stem.split('-')[0]
        if key not in labels:
            continue
        row = rows[name] = dict(visibility=labels[key][0], stable=result['stable'])
        if result['reference']['category'] == 'person':
            row['face_counts'] = {k: len(v) for k, v in faces[name]['boxes'].items()}
            continue
        raw = read(root/'raw'/(name+'.json'))
        row['proposals'] = {}
        imgs = dict(views(Image.open(images/name).convert('RGB')))
        row['replay'] = {}
        for k in VIEWS:
            boxes = [p['box'] for p in raw[k] if p['score'] >= .5 and p['label']=='boat']
            assert len(boxes) == masks[name][k]['count']
            row['proposals'][k] = boxes
            if len(boxes) != 1:
                continue
            l,t,r,b = boxes[0]
            bounds = [1-r,t,1-l,b] if k == 'mirror' else boxes[0]
            for source in (('gray','half') if k in ('gray','half') else (k,)):
                tag = f'{k}-bounds-{source}-pixels'
                path, crop = measure(imgs[source], name+tag, bounds, tmp)
                pending[path] = (name, k, source, tag, crop)
    if pending:
        subprocess.run(['swift','foreground.swift',*pending], check=True)
    for path, (name, k, source, tag, crop) in pending.items():
        mask = np.asarray(Image.open(path.with_suffix('.pgm')))
        points = mask_points(mask, crop)
        if source == 'mirror':
            for xy in points.values():
                xy[0] = 1-xy[0]
        instances = len(np.unique(mask[mask>0]))
        replay = dict(instances=instances, **points)
        if k == source:
            replay['reproduced'] = points.get('dense') == masks[name][k].get('dense')
        rows[name]['replay'][tag] = replay
    return rows


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    controls = Path('results/intersection-controls-01')
    for name, root, images in [('natural',Path('results/layer-validation-01'),Path('fixtures/layers-01')),
                               ('controls',controls/'review',controls)]:
        with TemporaryDirectory() as tmp:
            rows = audit(root, images, Path(tmp))
        (out/(name+'.json')).write_text(json.dumps(rows,indent=2)+'\n')
