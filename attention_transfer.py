"""Recheck existing choices outside the original attention study, without refitting."""
from pathlib import Path
import sys
import json

from attention_validation import ROOT, read, cohort, compare, Image, gray, sha256

BATCHES = {
    'people': ('subject_people_lines.json','people_lines.sha256','people-lines-01'),
    'boats': ('subject_paired.json','paired_validation.sha256','paired-validation-01')
}


def prepare(folder):
    marks = {}
    split = read(ROOT/'area-calibration-01.json')['split']
    out = folder/'gray'
    out.mkdir(parents=True)
    (folder/'r18').mkdir()
    prior = {line.split()[0] for line in Path('area_trial.sha256').read_text().splitlines()}
    for batch,(labels, manifest, results) in BATCHES.items():
        targets = read(Path(labels))
        files = Path(manifest).read_text().splitlines()
        for entry in files:
            digest, file = entry.split()
            path = Path(file)
            if digest in prior or sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(file)
            prior.add(digest)
            name = batch+'-'+path.name
            marks[name] = targets.pop(path.name)
            raw = ROOT/results/'r18'/(path.name+'.json')
            (folder/'r18'/(name+'.json')).symlink_to(raw.resolve())
            group, _ = cohort(read(raw),split)
            if group in ('rows','non_line_controls'):
                with Image.open(path) as im:
                    gray(im.convert('RGB')).save(out/(name+'.png'))
        if targets:
            raise ValueError('Missing images')
    with (folder/'marks.json').open('x') as f:
        json.dump(marks,f,indent=2)


if __name__ == '__main__':
    command, dst = sys.argv[1:]
    folder = Path(dst)
    if command == 'prepare':
        prepare(folder)
    elif command == 'score':
        result = compare(folder,read(folder/'marks.json'),read(ROOT/'area-calibration-01.json')['split'])
        with (folder/'results.json').open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')
    else:
        raise ValueError(command)
