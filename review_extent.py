"""Audit whole-subject and face framing separately from frozen grades."""
import json
from pathlib import Path
import sys

from review_answers import ROOT, SETS, center, contains, grade, packet, read


def inspect_mark(row, pick, face_mark):
    answer = row['answer']
    box, target = pick['box'], answer['subject']
    if face_mark and (answer['category'] != 'person' or not target):
        raise ValueError('A face mark needs a person box')
    if pick['line'] != row['issued']:
        raise ValueError('Claim mismatch')
    same_class = bool(box and target and pick['label'] == answer['category'])
    nested = bool(same_class and contains(box, target[:2]) and contains(box, target[2:]))
    strict = grade(pick, answer)['subject_hit']
    if not box:
        match = 'no selection'
    elif not target:
        match = 'no marked subject'
    elif face_mark and nested:
        match = 'face inside person'
    elif strict:
        match = 'mutual centers'
    else:
        match = 'unresolved'
    return dict(mark='face' if face_mark else 'original', match=match,
                strict_subject=strict, nested=nested,
                marked_x=center(target)[0] if target else None,
                selected_x=center(box)[0] if box else None,
                marked_line=answer['line'], issued=pick['line'],
                same_line=(pick['line'] == answer['line']) if pick['line'] else None,
                original_support=row['supported'])


def study(answers, keys, face_numbers):
    if list(answers) != keys or not set(face_numbers) <= set(range(1, len(keys)+1)):
        raise ValueError('Check review order and photo numbers')
    paths = {**SETS, 'fresh': ('precision-validation-01/scores.json', None)}
    rows = {}
    for i, key in enumerate(keys, 1):
        batch, name = key.split('/')
        pick = read(ROOT/paths[batch][0])[name]['stable']
        rows[key] = inspect_mark(answers[key], pick, i in face_numbers)
    return rows


if __name__ == '__main__':
    answers = read(ROOT/'review-answers-01.json')
    keys = packet(read(ROOT/'repeat-01.json')['rows'])
    report = study(answers, keys, [int(n) for n in sys.argv[2:]])
    with Path(sys.argv[1]).open('x') as f:
        json.dump(report, f, indent=2)
        f.write('\n')
