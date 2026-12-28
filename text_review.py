"""Local visual audit of the locked text check and two crop runs."""
from html import escape
import json
from pathlib import Path
import sys

from text_trial import VIEWS


def overlay(box, kind, label):
    l,t,r,b = box[:4]
    return (f'<span class="{kind}" title="{escape(label)}" style="left:{l*100}%;'
            f'top:{t*100}%;width:{(r-l)*100}%;height:{(b-t)*100}%"></span>')


def photo(name,row,folder='text-confirm-01'):
    lines = []
    boxes = []
    for key,ref in row['targets'].items():
        boxes.append(overlay(ref,'ref',ref[4]))
        values = [', '.join(escape(p['text']) for p in row[method] if p['hit']==key) or '—'
                  for method in ('native','confirmed')]
        lines.append(f'<tr><td>{escape(ref[4])}</td><td>{values[0]}</td><td>{values[1]}</td></tr>')
    for p in row['confirmed']:
        boxes.append(overlay(p['box'],'found',p['text']))
    scores = ('<table><tr><th>Marked</th><th>Native</th><th>Confirmed</th></tr>'+
              ''.join(lines)+'</table>') if lines else f"Control · {len(row['confirmed'])} confirmed"
    return f"""<article><h3>{escape(name)}</h3><div class="photo">
    <a href="../{folder}/{name}.jpg/gray.png"><img src="../{folder}/{name}.jpg/gray.png"
    alt="{escape(name)} grayscale"></a>{''.join(boxes)}</div>{scores}</article>"""


def card(folder,key,row):
    region = row['region']
    if 'expected' in region:
        label = 'Manual · expected '+region['expected']
    else:
        label = region.get('text','Location only')
        if 'hit' in region:
            label += ' · '+(region['hit'] or 'unassigned')
    verdict = '<strong>Sign</strong>' if row['accepted'] else '<em>Held</em>'
    views = ' · '.join(f'<a href="../{folder}/{key}-{v}.png">{escape(row["answers"][v])}</a>'
                       for v in VIEWS)
    return f"""<article><div class="crop"><img loading="lazy" src="../{folder}/{key}-gray.png"
    alt="{escape(key)} crop"></div><small>{escape(key)}</small><h3>{escape(label)} {verdict}</h3>
    {views}</article>"""


HEADER = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lettering in context</title><style>
body{background:#151817;color:#eee9dc;font:16px/1.5 system-ui;margin:4% auto;width:92%;max-width:1420px}
h1,h2{font:normal clamp(2rem,4vw,4rem) Georgia;margin:1em 0 .3em}h2{font-size:2rem}
p{max-width:74ch}h3{margin:.4em 0}small{color:#ccc}a,strong{color:#8adcca}em{color:#ffcc78}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:16px}
article{background:#222725;padding:16px;border-radius:10px;overflow-wrap:anywhere}
.photo{position:relative;margin:auto;width:fit-content;max-width:100%}
img{display:block;width:auto;max-width:100%;max-height:360px;margin:auto}
span{position:absolute;pointer-events:none}.ref{outline:2px dashed #ffcc78}.found{outline:2px solid #49e8ca}
#refs:not(:checked)~section .ref,#found:not(:checked)~section .found{display:none}
table{width:100%;margin-top:1em;text-align:left;font-size:.85em}td,th{width:33%;vertical-align:top}
.crop{display:grid;place-items:center;height:200px;background:#161918;margin-bottom:1em}
.crop img{max-height:200px}.cards{grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr))}
</style><body><h1>Lettering in context</h1>"""
INTRO = """
<p>Six sign photos and six controls. Compare the marked lines with both methods.
Open a photo for the original gray view. Additional boxes show incidental lettering.
These are text locations. They do not describe the full subject boundary.</p>"""
TOGGLES = """
<input type="checkbox" id="refs" checked><label for="refs"><em>Marked lines</em></label>
<input type="checkbox" id="found" checked><label for="found"><strong>Confirmed lines</strong></label>"""


def render(root):
    data = json.loads((root/'text-confirm-01/compare.json').read_text())
    html = HEADER+INTRO+TOGGLES+'<section>'+''.join(photo(k,r) for k,r in data.items())+'</section>'
    html += ('<h2>What carries the text?</h2><p>Open each answer to see its crop, in order. '
             + ' · '.join(VIEWS)+'. Only four sign votes pass. Several lines can belong to one object.</p>')
    for folder,groups in [('text-context-02',[('confirm','Confirmed lines'),('control','Screen controls')]),
                          ('text-context-01',[('check','Manual probes · excluded from detection scores'),
                                              ('pilot','Native pilot'),('transfer','Native transfer')])]:
        rows = json.loads((root/folder/'review.json').read_text())
        for prefix,title in groups:
            html += f'<h2>{title}</h2><section class="cards">'
            html += ''.join(card(folder,k,r) for k,r in rows.items() if k.startswith(prefix+'-'))
            html += '</section>'
    return html+'</body></html>'


if __name__=='__main__':
    with Path(sys.argv[1]).open('x') as f:
        f.write(render(Path('results')))
