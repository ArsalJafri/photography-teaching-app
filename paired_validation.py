"""Independent boat-selection validation. Keep review boxes out of both models."""
import json
from hashlib import sha256
from pathlib import Path
import sys

from PIL import Image

from boat_agreement import evaluate, read, summary
from placement_layers import reference
from semantic_study import infer, load_detector

SOURCE = Path('fixtures/boats-paired-01')


def verify(source=SOURCE, labels_path=Path('subject_paired.json'), manifest=Path('paired_validation.sha256')):
    labels = read(labels_path)
    images = {}
    for line in manifest.read_text().splitlines():
        digest, filename = line.split()
        path = Path(filename)
        if path.parent != source or path.name in images or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Invalid validation input')
        with Image.open(path) as image:
            image.thumbnail((240, 240))
            if list(image.size) != labels[path.name][1]:
                raise ValueError('Preview dimensions changed for '+path.name)
        images[path.name] = path
    if labels.keys() != images.keys():
        raise ValueError('Mismatched review set')
    return images


def score(folder):
    labels = read(Path('subject_paired.json'))
    rows = {}
    for name in verify():
        ref = reference(labels[name])
        predictions = [read(folder/model/(name+'.json')) for model in ('r18','dino')]
        rows[name] = evaluate(*predictions, ref)
    return dict(rows=rows, summary=summary(rows))


if __name__ == '__main__':
    command, path = sys.argv[1:]
    folder = Path(path)
    if command in ('r18','dino'):
        images = verify()
        detector = load_detector(Path('fixtures/semantic-models', command))
        infer(detector, images, folder/command)
    elif command == 'score':
        result = score(folder)
        with (folder/'results.json').open('x') as output:
            json.dump(result, output, indent=2)
            output.write('\n')
    else:
        raise ValueError('Choose r18, dino or score')
