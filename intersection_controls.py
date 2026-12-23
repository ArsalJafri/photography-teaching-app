"""Controlled intersection tests, keeping one size and all five positions per scene."""
from pathlib import Path
import json
import sys

from PIL import Image

from layer_validation import run
from placement_layers import center, intersection, read, reference


def views(label, size):
    ref = reference(label)
    if not ref['detail']:
        return []
    point = center(ref['detail'])
    steps = [int(min(c, 1-c)*d/2) for c,d in zip(point,size)]
    width, height = (3*s for s in steps)
    if not width or not height:
        return []
    frames = []
    for x, y in [(1,1), (2,1), (1,2), (2,2), (1.5,1.5)]:
        l = round(point[0]*size[0] - x*steps[0])
        t = round(point[1]*size[1] - y*steps[1])
        bounds = [l, t, l+width, t+height]

        def translate(box):
            return [p*size[i%2] - (l,t)[i%2] for i,p in enumerate(box)]

        a,b,c,d = translate(ref['subject'])
        box = [max(0,a), max(0,b), min(width,c), min(height,d)]
        focus = translate(ref['detail'])
        if not (0 <= focus[0] < focus[2] <= width and 0 <= focus[1] < focus[3] <= height):
            return []
        name = intersection([x/3,y/3]) or 'center'
        frames.append((name, bounds, [label[0], [width,height], box, focus]))
    return frames


def prepare(root):
    root.mkdir(parents=True, exist_ok=False)
    labels, manifest = {}, {}
    for n, label in read(Path('subject_layers.json')).items():
        if not label[3]:
            continue
        image = Image.open(Path('fixtures/layers-01',n)).convert('RGB')
        manifest[n] = {}
        for pos, bounds, mark in views(label, image.size):
            key = Path(n).stem + '-' + pos.replace(' ', '-') + '.png'
            image.crop(bounds).save(root/key)
            labels[key] = mark
            manifest[n][key] = bounds
    (root/'crops.json').write_text(json.dumps(manifest, indent=2)+'\n')
    (root/'labels.json').write_text(json.dumps(labels, indent=2)+'\n')
    return labels


if __name__ == '__main__':
    root = Path(sys.argv[1])
    labels = prepare(root)
    run(root, labels, root/'review', 'simulation')
