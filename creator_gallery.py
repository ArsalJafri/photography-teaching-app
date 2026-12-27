"""Local visual review of the two models, with separate creator guides."""
from html import escape
from pathlib import Path
import sys

from PIL import Image

from creator_context import MODELS, SOURCE, read

HEAD = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Photo Study · Creator comparisons</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:32px 4%;max-width:1280px;background:#151716;color:#f7f3e9;font:16px/1.5 system-ui}
header,article{border-bottom:1px solid #42443e;padding:20px 0 34px}
h1,h2{font:normal clamp(30px,4vw,52px)/1.12 Georgia;margin:14px 0}
h2{font-size:29px}p{max-width:74ch;color:#cccac3}
small,a,summary{color:#eac080}small{letter-spacing:.1em;text-transform:uppercase}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
figure{margin:0;min-width:0}figcaption{margin:9px 0;font-size:15px}
img,svg{display:block;width:100%;height:auto;background:#090a09;border-radius:6px}
rect,line{vector-effect:non-scaling-stroke;stroke-width:2;fill:none;stroke:#f7c276}
line{stroke:white;stroke-dasharray:6 5}summary{cursor:pointer;padding:20px 0}
@media(max-width:720px){.grid{grid-template-columns:1fr}figure{max-width:480px;margin:auto;width:100%}}
</style><header><small>Photo Study &nbsp; / &nbsp; Recognition lab</small>
<h1>Where does the eye go?</h1>
<p>Compare the creator’s guide with two independent model choices. Gold outlines show the subject selected across four views. A dashed line shows a vertical third retained after both checks. Placement uses the whole subject’s center.</p>
<p>Only the boat in 22 and car in 28 have explicit creator dots in the five thirds studies. The other scenes help explain disagreements. This review does not grade the other composition techniques.</p>
<a href="../reel-review/index.html">Original comparison</a> · <a href="results.json">View evidence</a></header>"""

NOTES = {
    '05': 'Both find the seated person. The whole body and the face have different centers.',
    '09': 'The guide shows a grid over the coast. No single subject was designated for scoring.',
    '17': 'The boat is a reviewer choice. The guide also shows two people and a horizontal alignment.',
    '22': 'The creator marked the boat on the left third. The model check covers horizontal placement only.',
    '28': 'The creator marked the car on the right third. The model check covers horizontal placement only.'
}


def dimensions(path):
    with Image.open(path) as image:
        return f'width="{image.width}" height="{image.height}"'


def panel(name, model, result):
    pick = result['pick']
    title = 'RT-DETR R18' if model == 'r18' else 'Grounding DINO Tiny'
    marks = ''
    caption = 'No stable choice'
    if pick['box']:
        l, t, r, b = pick['box']
        marks = f'<rect x="{l}" y="{t}" width="{r-l}" height="{b-t}"/>'
        caption = escape(pick['label']) + ' · no vertical line'
        if pick['line']:
            side = pick['line']
            caption = escape(pick['label']) + ' · ' + side + ' third'
            if result['retained']:
                x = 1/3 if side == 'left' else 2/3
                marks += f'<line x1="{x}" x2="{x}" y1="0" y2="1"/>'
            else:
                caption += ' withheld'
    return f"""<figure><div style="position:relative">
<img {dimensions(SOURCE/'inputs'/name)} src="../reel-review/inputs/{name}" alt="{title} on {name}">
<svg aria-hidden="true" style="position:absolute;inset:0;height:100%;background:none"
viewBox="0 0 1 1" preserveAspectRatio="none">{marks}</svg></div>
<figcaption><small>{title}</small><br>{caption}</figcaption></figure>"""


def card(name, row):
    key = name[:-4]
    note = NOTES.get(key, '')
    prior = ' · previously studied' if row['prior_diagnostic'] else ''
    panels = ''.join(panel(name, model, row[model]) for model in MODELS)
    return f"""<article id="scene-{key}"><h2>{key} &nbsp; {escape(row['technique'].title())}</h2>
<p>{note}</p><div class="grid"><figure><a href="../reel-review/{key}-guide.png">
<img {dimensions(SOURCE/(key+'-guide.png'))} src="../reel-review/{key}-guide.png" alt="Open guide {key}"></a>
<figcaption><small>Creator guide</small>{prior}</figcaption></figure>{panels}</div></article>"""


def page(rows):
    primary, other = [], []
    for name, row in rows.items():
        group = primary if row['technique'] == 'thirds' else other
        group.append(card(name, row))
    return (HEAD + ''.join(primary) + f'<details><summary>Explore {len(other)} more scenes</summary>'
            + ''.join(other) + '</details></html>')


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    html = page(read(folder/'results.json')['rows'])
    with (folder/'index.html').open('x') as out:
        out.write(html)
