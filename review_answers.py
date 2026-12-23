"""Read a completed Review 01 packet and compare whole subjects separately."""
import json
from pathlib import Path
import re
import sys

from blind_review import packet
from placement_layers import center, contains, grade, reference
from repeat_review import ROOT, SETS, SOURCES, read


def parse(text):
    words = text.split()
    if words[:2] != ['Review', '01'] or len(words) != 14:
        raise ValueError('Expected Review 01 followed by exactly 12 choices')
    answers = []
    for i, token in enumerate(words[2:], 1):
        if token == 'N':
            answers.append(reference(['none', [1000, 1000], None, None]))
            continue
        if not re.fullmatch(r'[PBO][0-9]{1,4}(,[0-9]{1,4}){3}', token):
            raise ValueError(f'Invalid choice at photo {i}')
        box = list(map(int, token[1:].split(',')))
        x, y, right, bottom = box
        if not (x < right <= 1000 and y < bottom <= 1000):
            raise ValueError(f'Invalid box at photo {i}')
        # Other has geometry but no known class. Do not infer one from predictions.
        ref = reference(['boat' if token[0] == 'B' else 'person', [1000, 1000], box, None])
        if token[0] == 'O':
            ref['category'] = 'other'
        answers.append(ref)
    return answers


def agreement(previous, answer):
    a, b = previous['subject'], answer['subject']
    if not a or not b:
        choice = 'both empty' if not a and not b else 'one empty'
    elif not (contains(a, center(b)) and contains(b, center(a))):
        choice = 'different location'
    elif answer['category'] == 'other' and previous['category'] not in ('person', 'boat'):
        choice = 'class unresolved'
    elif previous['category'] != answer['category']:
        choice = 'different class'
    else:
        choice = 'same subject'
    return dict(choice=choice, previous_line=previous['line'],
                same_line=previous['line'] == answer['line'])


def compare(sample, repeat, answer):
    pick = sample['stable']
    hit = None
    if pick['line']:
        if answer['category'] != 'other' or pick['label'] in ('person', 'boat'):
            hit = grade(pick, answer)['line_hit']
    return dict(answer=answer, original=agreement(sample['reference'], answer),
                repeat=agreement(repeat, answer), issued=pick['line'], supported=hit)


def review(text):
    answers = parse(text)
    keys = packet(read(ROOT/'repeat-01.json')['rows'])
    paths = {**SETS, 'fresh': ('precision-validation-01/scores.json', None)}
    marks = read(Path('subject_repeat.json'))
    rows = {}
    for batch, source in SOURCES.items():
        scores = read(ROOT/paths[batch][0])
        for line in Path(source+'_validation.sha256').read_text().splitlines():
            digest, path = line.split()
            name = Path(path).name
            key = batch+'/'+name
            if key in keys:
                rows[key] = (scores[name], reference(marks[digest]))
    return {key: compare(*rows[key], answer)
            for key, answer in zip(keys, answers, strict=True)}


if __name__ == '__main__':
    report = review(sys.stdin.read())
    with Path(sys.argv[1]).open('x') as f:
        json.dump(report, f, indent=2)
        f.write('\n')
