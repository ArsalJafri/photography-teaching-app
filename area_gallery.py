"""Render issued line claims from the separate prospective trial."""
from html import escape
from pathlib import Path
import sys

from area_trial import LABELS, SOURCE, read, reference
from line_competition import select


def overlay(box, css):
    if box is None:
        return ''
    l, t, r, b = box
    return (f'<rect class="{css}" x="{1000*l}" y="{1000*t}" '
            f'width="{1000*(r-l)}" height="{1000*(b-t)}"/>')


def build(folder):
    records = read(folder/'results.json')
    labels = read(LABELS)
    outcomes = records['overall']['calibrated']
    titles = dict(lost='Correct but withheld', remaining='Unsupported and kept',
                  prevented='Unsupported and withheld', kept='Correct and kept')
    cards = []
    for key, title in titles.items():
        for name in outcomes[key]:
            mark = reference(labels[name])
            row = records['rows'][name]
            selected = select(read(folder/'r18'/(name+'.json')), 'stable')
            url = (SOURCE/name).resolve().relative_to(folder.resolve().parent.parent)
            x = 1000 / 3 if row['line'] == 'left' else 2000 / 3
            cards.append(f'''<article><header><b>{title}</b><span>{escape(name[:-4])}</span></header>
<div class="frame"><img src="../../{escape(str(url))}" alt="{escape(name)}">
<svg viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">
<path class="guide" d="M{x} 0V1000"/>{overlay(mark['subject'],'mark')}{overlay(selected['box'],'model')}</svg></div>
<p>{escape(row['label'].capitalize())} · {row['line']} third · {row['share']:.1%} area share</p></article>''')
    if len(cards) != len(records['rows']):
        raise ValueError('Incomplete gallery')
    return (Path('area_gallery.html').read_text()
            .replace('TOTAL', str(records['photos'])).replace('CLAIMS', str(len(cards)))
            .replace('SPLIT', format(records['split'], '.2%')).replace('CARDS', '\n'.join(cards)))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    page = build(folder)
    with (folder/'index.html').open('x') as output:
        output.write(page)
