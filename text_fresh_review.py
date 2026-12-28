"""Local paired review for the independent Commons photos."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import sys

from text_fresh import SOURCE, read
from text_review import HEADER, VIEWS, card, overlay

METHODS = ('confirmed','tiles')
NAMES = ('Original','Tiles + outline')


class CreditText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self,data):
        self.parts.append(data)


def credit(info):
    artist = CreditText()
    metadata = info['extmetadata']
    artist.feed(metadata['Artist']['value'])
    url = info['descriptionurl']
    if not url.startswith('https://commons.wikimedia.org/wiki/File:'):
        raise ValueError('Expected a Commons file link')
    return (f'<a href="{escape(url)}">{escape(" ".join(artist.parts))}</a> · '
            +escape(metadata['LicenseShortName']['value']))


def totals(report,method):
    rows = [r[method] for r in report.values()]
    controls = [r for r in rows if not r['subjects']]
    found = sum(s['located'] for r in rows for s in r['subjects'].values())
    marked = sum(len(r['subjects']) for r in rows)
    positives = [r for r in rows if r['subjects']]
    reached = sum(any(s['located'] for s in r['subjects'].values()) for r in positives)
    exact = sum(s['exact'] for r in rows for s in r['subjects'].values())
    return [f'{found}/{marked}',f'{reached}/{len(positives)}',exact,sum(len(r['lines']) for r in rows),
            sum(r['proposed'] for r in rows),sum(r['accepted'] for r in rows),
            f"{sum(bool(r['accepted']) for r in controls)}/{len(controls)}"]


def summary(report):
    metrics = [totals(report,m) for m in METHODS]
    rows = ['Distinct signs located','Positive photos with a match',
            'Signs with an exact marked reading','Marked lines located','All proposals',
            'All accepted regions','Control photos with accepted regions']
    html = '<table><tr><th>Measure</th><th>Original</th><th>Tiles + outline</th></tr>'
    for i,label in enumerate(rows):
        html += f'<tr><td>{label}</td><td>{metrics[0][i]}</td><td>{metrics[1][i]}</td></tr>'
    return html+'</table>'


def panel(name,method,title,targets,review,result):
    items = [(k,r) for k,r in review.items() if k.startswith(f'{method}-{name}-')]
    boxes = [overlay(ref,'ref',key) for key,ref in targets.items()]
    for key,row in items:
        p = row['region']
        if row['accepted']:
            boxes.append(overlay(p['box'],'found' if p['hit'] else 'other',p['hit'] or 'Unassigned'))
    matched = [escape(k) for k,v in result['subjects'].items() if v['located']]
    status = ' · '.join(matched) or ('No marked match' if targets else 'Control')
    path = f'{name}.jpg/gray.png'
    html = (f'<article><h3>{title}</h3><div class="photo"><a href="{path}">'
            f'<img src="{path}" alt="{name}"></a>{"".join(boxes)}</div><p>{status}</p>'
            f'<small>{result["accepted"]} of {len(items)} regions accepted</small>')
    if items:
        html += '<details><summary>Inspect crops and votes</summary>'
        html += ''.join(card('text-fresh-01/'+method+'/context',k,r) for k,r in items)
        html += '</details>'
    return html+'</article>'


def render(folder):
    report = read(folder/'report.json')
    scores = read(folder/'x1/scores.json')
    votes = {m:read(folder/m/'context/review.json') for m in METHODS}
    html = HEADER+"""<style>
    h2{margin-top:1.5em}table{max-width:700px;font-size:1em}td,th{padding:.5em;border-bottom:1px solid #555}
    .other{outline:2px solid #ff98ad}summary,label{cursor:pointer}summary{color:#8adcca;margin:1em 0}
    #extras:not(:checked)~section .other{display:none}
    details article{background:#171a19;margin-top:1em}h3{overflow-wrap:anywhere}
    </style><p>Independent Commons test · 11 signs in six photos and six controls.
    One marked line locates a sign. Extra lines on that sign add no credit.
    Two shop photos account for seven signs. The photo count gives each scene equal weight.
    An exact reading requires at least one correctly transcribed marked line on the sign.
    Boxes describe lettering only.</p>"""
    html += summary(report)
    html += """<p>Toggle the marked lines and accepted locations. Pink boxes have no marked match.
    Inspect them separately for additional lettering or a false claim.
    Each crop links to four votes in order. """+' · '.join(VIEWS)+""".
    All four must say sign. The outline shows the exact region presented to the second method.</p>
    <input type="checkbox" id="refs" checked><label for="refs"><em>Marked</em></label>
    <input type="checkbox" id="found" checked><label for="found"><strong>Matched</strong></label>
    <input type="checkbox" id="extras" checked><label for="extras" style="color:#ff98ad">Unassigned</label>"""
    for name,row in report.items():
        html += f'<h2>{escape(name)}</h2>'+credit(read(SOURCE/(name+'.credit.json')))+'<section>'
        for method,title in zip(METHODS,NAMES):
            html += panel(name,method,title,scores[name]['targets'],votes[method],row[method])
        html += '</section>'
    return html+'<p>Source links open Wikimedia Commons. Images are shown in grayscale with crops and overlays.</p></body></html>'


if __name__=='__main__':
    root = Path('results/text-fresh-01')
    with Path(sys.argv[1]).open('x') as f:
        f.write(render(root))
