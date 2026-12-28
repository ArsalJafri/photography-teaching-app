"""Review changed crop centers alongside a separate distant-sign trial."""
from html import escape
from pathlib import Path
import sys

from text_center import batches
from text_review import HEADER,TOGGLES,VIEWS,card,overlay
from text_stress import read


def pair(folder,key,before,after,second='text-center-01'):
    if before['region']!=after['region']:
        raise ValueError(key)
    delta = 'Verdict changed' if before['accepted']!=after['accepted'] else 'Same verdict'
    return (f'<h3>{escape(key)} · {delta}</h3><section>'+
            card(folder,key,before)+card(second,key,after)+'</section>')


def scene(name,row,report,answers):
    labels = []
    for target,ref in row['targets'].items():
        labels.append(overlay(ref,'ref',target))
    for method in ('confirmed','geometry'):
        for i,p in enumerate(row[method]):
            if answers[f'{method}-{name}-{i}']['accepted']:
                labels.append(overlay(p['box'],'found',p['hit'] or 'unassigned'))
    path = f'../text-distant-01/{name}.jpg/gray.png'
    detail = ''
    for subject in report['marked']:
        outcome = ('Reading proposal' if subject in report['after_context'] else
                   'Geometry only' if subject in report['with_geometry'] else 'Missed')
        detail += f'<li>{escape(subject)} · {outcome}</li>'
    if not detail:
        detail='<li>Control</li>'
    return (f'<article><h3>{escape(name)}</h3><div class="photo"><a href="{path}">'
            f'<img src="{path}" alt="{escape(name)}"></a>{"".join(labels)}</div>'
            f'<ul>{detail}</ul></article>')


def render(root):
    centered = read(root/'text-center-01/review.json')
    originals = {k:(str(folder.relative_to(root)),r) for folder,_ in batches(root)
                 for k,r in read(folder/'review.json').items() if k in centered}
    changed = [k for k,r in centered.items() if originals[k][1]['accepted']!=r['accepted']]
    folder = root/'text-distant-01'
    data = read(folder/'compare.json')
    report = read(folder/'subjects.json')
    answers = read(folder/'context/review.json')
    html = HEADER+"""<h2>Distant signs</h2>
    <p>Only a match to a line marked before testing counts. Open a photo for its original
    gray view. Unassigned candidates appear in the crop review below.</p>"""
    html += TOGGLES.replace('Confirmed lines','Accepted locations')
    html += '<section>'+''.join(scene(k,r,report[k],answers) for k,r in data.items())+'</section>'
    html += '<h2>Candidate votes</h2><p>'+' · '.join(VIEWS)+'</p><section class="cards">'
    html += ''.join(card('text-distant-01/context',k,r) for k,r in answers.items())+'</section>'
    outlined = read(root/'text-target-01/review.json')
    prior = {k:(str(folder.relative_to(root)),r) for folder,_ in batches(root)
             for k,r in read(folder/'review.json').items() if k in outlined}
    prior.update({k:('text-distant-01/context',r) for k,r in answers.items()})
    html += ('<h2>Can the model identify the exact target?</h2>'
             '<p>Compare the original with the red outline and a prompt restricted to its interior. '
             'The outlined crop also uses gray padding near the frame edge. '
             'The first bridge box is a known error in the original.</p>')
    for key,r in outlined.items():
        path,old = prior[key]
        html += pair(path,key,old,r,'text-target-01')
    tiles = read(root/'text-tiles-01/context/review.json')
    html += ('<h2>Overlapping sections</h2><p>All tile proposals with the same outline. '
             'These exploratory results use the same distant photos.</p><section class="cards">')
    html += ''.join(card('text-tiles-01/context',k,r) for k,r in tiles.items())+'</section>'
    html += (f'<h2>What changes when the crop stays centered?</h2><p>{len(changed)} of '
             f'{len(centered)} verdicts changed. Each pair shows the original crop first and '
             'the centered crop second. Gray padding marks areas beyond the photo. '
             'These are earlier examples, separate from the distant check.</p>')
    for key in sorted(centered,key=lambda k:k not in changed):
        path,r = originals[key]
        html += pair(path,key,r,centered[key])
    return html+'</body></html>'


if __name__=='__main__':
    with Path(sys.argv[1]).open('x') as f:
        f.write(render(Path('results')))
