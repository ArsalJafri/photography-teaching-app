"""Exploratory spatial analysis of proposals already labeled boat by RT-DETR."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from semantic_scores import center, read
from semantic_study import gray, sources, views


def mask_points(mask, box):
    """Compare whole-mask centroid and the most occupied horizontal band."""
    if len(np.unique(mask[mask > 0])) != 1:
        return {}
    h, w = mask.shape
    rows, cols = np.nonzero(mask)
    counts = np.bincount(rows, minlength=h)
    band = max(1, h//10)
    sums = np.convolve(counts, np.ones(band, dtype=int), mode='valid')
    start = int(np.argmax(sums))
    in_band = (rows >= start) & (rows < start+band)
    l, t, r, b = box

    def point(y, x):
        return [l + (float(x.mean())+.5)*(r-l)/w, t + (float(y.mean())+.5)*(b-t)/h]

    return dict(centroid=point(rows, cols), dense=point(rows[in_band], cols[in_band]))


def measure(im, name, box, tmp):
    dims = [im.width, im.height]*2
    bounds = [round(a*b) for a, b in zip(box, dims)]
    path = tmp / (name+'.png')
    im.crop(bounds).save(path)
    return path, [x/d for x, d in zip(bounds, dims)]


def run(groups):
    data = {}
    with TemporaryDirectory() as folder:
        paths = {}
        for predictions, images in groups:
            for name, source in images.items():
                raw = read(predictions / (name+'.json'))
                boats = [p for p in raw['gray'] if p['label'] == 'boat' and p['score'] >= .5]
                if boats:
                    box = boats[0]['box']
                    data[name] = dict(count=len(boats), box=box, middle=center(box))
                    paths[name] = measure(gray(Image.open(source).convert('RGB')), name, box, Path(folder))
        if paths:
            subprocess.run(['swift', 'foreground.swift', *(p for p, _ in paths.values())],
                           check=True)
        for name, (path, bounds) in paths.items():
            mask = np.asarray(Image.open(path.with_suffix('.pgm')))
            data[name].update(mask_points(mask, bounds))
    return data


def stability(images, predictions):
    rows = {}
    with TemporaryDirectory() as folder:
        paths = {}
        for name, source in images.items():
            raw = read(predictions / (name + '.json'))
            rows[name] = {}
            im = Image.open(source).convert('RGB')
            for kind, view in views(im):
                boats = [p for p in raw[kind] if p['label'] == 'boat' and p['score'] >= .5]
                rows[name][kind] = dict(count=len(boats))
                if len(boats) == 1:
                    l, t, r, b = boats[0]['box']
                    box = [1-r,t,1-l,b] if kind == 'mirror' else [l,t,r,b]
                    paths[name, kind] = measure(view, name + kind, box, Path(folder))
        if paths:
            subprocess.run(['swift', 'foreground.swift', *(p for p, _ in paths.values())],
                           check=True)
        for (name, kind), (path, bounds) in paths.items():
            mask = np.asarray(Image.open(path.with_suffix('.pgm')))
            points = mask_points(mask, bounds)
            if kind == 'mirror':
                for xy in points.values():
                    xy[0] = 1-xy[0]
            rows[name][kind].update(points)
    return rows


if __name__ == '__main__':
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=False)
    if sys.argv[2] == 'stability':
        images = {n: Path('fixtures/vessels-01', n) for n in read(Path('subject_vessels.json'))}
        checks = stability(images, Path('results/vessel-eval-01/raw'))
        (root/'checks.json').write_text(json.dumps(checks, indent=2)+'\n')
        sys.exit(0)
    if sys.argv[2] == 'new':
        from semantic_study import infer, load_detector
        images = {n: Path('fixtures/vessels-01', n) for n in read(Path('subject_vessels.json'))}
        infer(load_detector(Path('fixtures/semantic-models/r18')), images, root/'raw')
        groups = [(root/'raw', images)]
    else:
        groups = [(Path('results/r18-dev-01/diagnostics'), sources('diagnostics')),
                  (Path('results/r18-eval-01/semantic'), sources('semantic'))]
    results = run(groups)
    (root/'points.json').write_text(json.dumps(results, indent=2)+'\n')
