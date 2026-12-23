"""Exploratory grounding of focal details. No crop or class hints from labels."""
from pathlib import Path
import json
import sys

from PIL import Image

import semantic_study
from semantic_scores import center, read, totals
from semantic_study import gray, sources
from subject_study import assess

DETAILS = 'human face. boat hull.'


def pick(items, threshold):
    hits = [p for p in items if p['score'] >= threshold]
    if len(hits) != 1:
        return None
    return center(hits[0]['box'])


def run(root):
    import torch
    torch.set_num_threads(3)
    root.mkdir(parents=True, exist_ok=False)
    detect = semantic_study.grounding_detector(Path('fixtures/semantic-models/dino'), DETAILS)
    for split in ('diagnostics', 'semantic'):
        data = {}
        for name, source in sources(split).items():
            image = gray(Image.open(source).convert('RGB'))
            items = detect(image)
            for item in items:
                item['box'] = [max(0., min(1., v)) for v in item['box']]
            data[name] = sorted(items, key=lambda p: -p['score'])
        (root / (split+'.json')).write_text(json.dumps(data, indent=2)+'\n')


def summarize(root):
    labels = read(Path('subject_semantic.json'))
    data = read(root / 'semantic.json')
    for threshold in (.5, .35, .65):
        rows = []
        for n, props in data.items():
            point = pick(props, threshold)
            rows.append(dict(point=point, **assess(labels[n], point, [])))
        print(threshold, totals(rows))


if __name__ == '__main__':
    output = Path(sys.argv[1])
    run(output)
    summarize(output)
