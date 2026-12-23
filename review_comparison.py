"""Display the independent marks alongside the three earlier boxes, without rescoring."""
import base64
from html import escape
import sys
from pathlib import Path

from review_answers import ROOT, SETS, SOURCES, packet, read, reference


def outcome(row):
    if not row['issued']:
        return 'No claim'
    if row['supported'] is None:
        return 'Class unresolved'
    if row['supported']:
        return 'Supported'
    if row['answer']['line'] == row['issued']:
        return 'Same line, box or class differs'
    return 'Different line' if row['answer']['line'] else 'Outside both bands'


def summary(rows):
    issued = [r for r in rows if r['issued']]
    same = sum(r['answer']['line'] == r['issued'] for r in issued)
    supported = sum(r['supported'] is True for r in issued)
    return (f'{len(issued)} line claims in {len(rows)} selected photos. '
            f'{same} matched your line. {supported} passed both the subject and line checks.')


def frame(image, boxes):
    layers = []
    for i, box in enumerate(boxes):
        if box is None:
            continue
        x, y, right, bottom = box
        layers.append(f'<rect class="c{i}" x="{x*1000}" y="{y*1000}" '
                      f'width="{(right-x)*1000}" height="{(bottom-y)*1000}"/>')
    return (f'<div class="frame"><img alt="" src="data:image/jpeg;base64,{image}">'
            '<svg viewBox="0 0 1000 1000" preserveAspectRatio="none">'
            '<path class="c4" d="M333.333 0V1000M666.667 0V1000"/>'
            + ''.join(layers) + '</svg></div>')


def build():
    answers = read(ROOT/'review-answers-01.json')
    keys = packet(read(ROOT/'repeat-01.json')['rows'])
    if list(answers) != keys:
        raise ValueError('Review order mismatch')
    labels = read(Path('subject_repeat.json'))
    paths = {**SETS, 'fresh': ('precision-validation-01/scores.json', None)}
    cards = {}
    for batch, source in SOURCES.items():
        scores = read(ROOT/paths[batch][0])
        for line in Path(source+'_validation.sha256').read_text().splitlines():
            digest, path = line.split()
            name = Path(path).name
            key = batch+'/'+name
            if key not in answers:
                continue
            row = answers[key]
            answer = row['answer']
            sample = scores[name]
            pick = sample['stable']
            boxes = [answer['subject'], pick['box'], sample['reference']['subject'],
                     reference(labels[digest])['subject']]
            image = base64.b64encode(Path(path).read_bytes()).decode()
            cards[key] = (f'<article><h2>{keys.index(key)+1:02d} · {escape(outcome(row))}</h2>'
                          + frame(image, boxes)
                          + f'<p>Your mark · {answer["category"] or "no single subject"} · '
                          f'{answer["line"] or "no line"}<br>Detector · {pick["label"] or "no selection"}'
                          f' · {row["issued"] or "no line"}</p></article>')
    template = Path('review_comparison.html').read_text()
    return template.replace('SUMMARY', summary(answers.values())).replace(
        'CARDS', ''.join(cards[k] for k in keys))


if __name__ == '__main__':
    html = build()
    with Path(sys.argv[1]).open('x') as f:
        f.write(html)
