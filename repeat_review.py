"""Compare separate whole-subject marks without changing frozen scores."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from statistics import median

from placement_layers import ROOT, center, grade, read, reference
from placement_margin import SETS, compare_claims

SOURCES = dict(mixed='semantic', layers='layer', visibility='visibility',
               competition='competition', fresh='precision')


def compare_marks(sample, label):
    first = sample['reference']
    second = reference(label)
    pick = sample['stable']
    if grade(pick, first)['line_hit'] != pick['line_hit']:
        raise ValueError('Original grade mismatch')
    matched = grade(dict(label=second['category'], box=second['subject'], point=None,
                         line=second['line'], intersection=None), first)['subject_hit']
    if matched:
        choice = 'same'
    elif first['subject'] and second['subject']:
        choice = 'different'
    elif first['subject']:
        choice = 'original_only'
    elif second['subject']:
        choice = 'repeat_only'
    else:
        choice = 'neither'
    shift = None
    if matched:
        shift = center(second['subject'])[0] - center(first['subject'])[0]
    score = grade(pick, second)
    return dict(choice=choice, shift=shift, original=first['line'], repeat=second['line'],
                issued=pick['line'], original_hit=pick['line_hit'],
                repeat_hit=score['line_hit'], repeat_subject=score['subject_hit'])


def study(labels):
    paths = {**SETS, 'fresh': ('precision-validation-01/scores.json', None)}
    claims = read(ROOT/'placement-margin-01.json')['claims']
    rows = {}
    seen = set()
    for batch, source in SOURCES.items():
        scores = read(ROOT/paths[batch][0])
        for line in Path(source+'_validation.sha256').read_text().splitlines():
            digest, path = line.split()
            if digest in seen or sha256(Path(path).read_bytes()).hexdigest() != digest:
                raise ValueError('Duplicate or changed image')
            seen.add(digest)
            name = Path(path).name
            key = batch+'/'+name
            row = compare_marks(scores.pop(name), labels[digest])
            rows[key] = row
            if row['issued']:
                claim = claims[key]
                if claim['supported'] != row['original_hit']:
                    raise ValueError('Original ranking mismatch')
                claim.update(matched=row['repeat_subject'], supported=row['repeat_hit'])
        if scores:
            raise ValueError('Missing images')
    if seen != labels.keys() or claims.keys() != {k for k,r in rows.items() if r['issued']}:
        raise ValueError('Unpaired marks or claims')
    shifts = [abs(r['shift']) for r in rows.values() if r['choice'] == 'same']
    return dict(rows=rows, median_absolute_shift=median(shifts),
                comparisons=compare_claims(claims))


if __name__ == '__main__':
    report = study(read(Path('subject_repeat.json')))
    with Path(sys.argv[1]).open('x') as f:
        json.dump(report, f, indent=2)
        f.write('\n')
