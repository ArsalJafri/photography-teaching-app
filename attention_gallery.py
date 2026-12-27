"""Build the local spatial review from saved predictions only."""
import base64
from html import escape
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from attention_score import read

HEAD = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Photo Study · Attention review</title>
<style>
*{box-sizing:border-box}body{max-width:1320px;margin:auto;padding:32px 4%;font:16px/1.5 system-ui;
background:#151716;color:#f7f3e9}h1,h2{font:normal clamp(30px,4vw,48px)/1.1 Georgia}
h2{font-size:29px}p{max-width:76ch;color:#cdcfc6}a,small,summary{color:#eac080}
nav{position:sticky;top:0;z-index:2;background:#151716f7;border-block:1px solid #46463e;
padding:15px 0;display:flex;flex-wrap:wrap;gap:10px 20px;font-size:14px}
label,summary{cursor:pointer}input{accent-color:#eac080}summary{padding:20px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:28px 20px}
article{scroll-margin-top:125px}figure{margin:0;position:relative;max-height:465px}
img{display:block;width:100%;height:100%}canvas{position:absolute;inset:0;width:100%;height:100%}
.box,.point{position:absolute;pointer-events:none}.box{outline:2px solid #f0c275}
.point{border:1.5px solid #101110;width:13px;height:13px;border-radius:50%;transform:translate(-50%,-50%)}
.hidden{display:none}b{display:block;margin-top:10px}small{display:block;margin:6px 0}
</style><small>PHOTO STUDY &nbsp; / &nbsp; OFFLINE REVIEW</small><h1>What draws the eye?</h1>
<p>The gold outline is the detector’s original choice. The dots show independent estimates of where to look.
Turn on the heatmap to see DeepGaze III’s prediction after a simulated central fixation.
Intensity is scaled within each photo.</p>
<p>The vote uses DeepGaze, a single foreground mask and Gemma’s box center. Two points inside
the outline count as support. Missing points cast no vote. A point inside a box cannot verify the object’s name.</p>
<nav>"""
COLORS = dict(deepgaze='#ff8777',foreground='#76e7d2',gemma='#c2a6ff',apple='#9bcaff')


def card(folder, name, row, group):
    path = folder/'gray'/(name+'.png')
    with Image.open(path) as im:
        w,h = im.size
    density = np.load(folder/'deepgaze'/(name+'.npy'),allow_pickle=False)
    low = np.asarray(Image.fromarray(density).resize((96,96),Image.Resampling.BOX))
    heat = base64.b64encode(np.uint8(255*low/low.max()).tobytes()).decode()
    layers = [f'<canvas class="heat hidden" width="96" height="96" data-map="{heat}"></canvas>']
    if group == 'creator':
        title = 'Creator study'
        description = 'No automatic grade'
    else:
        l,t,r,b = row['primary']['box']
        layers.append(f'<span class="box" style="left:{100*l}%;top:{100*t}%;width:{100*(r-l)}%;height:{100*(b-t)}%"></span>')
        title = escape(row['primary']['label'])
        if group == 'rows':
            title += ' · '+row['primary']['line']+' third'
        grade = 'Supported' if row['supported'] else 'Unsupported'
        if group == 'non_line_controls':
            grade = 'Matched' if row['supported'] else 'Unmatched'
        description = grade + (' · vote keeps' if row['support']['majority'] else ' · vote withholds')
    for method, point in row['points'].items():
        if point:
            x,y = point
            layers.append(f'<span class="point {method}" style="left:{100*x}%;top:{100*y}%;background:{COLORS[method]}"></span>')
    label = escape(row['language'].get('label',row['language']['status']))
    return f"""<article id="{name.split('.')[0]}"><figure style="aspect-ratio:{w}/{h};width:min(100%,{465*w/h}px)">
<img loading="lazy" src="gray/{name}.png" alt="{name}">{''.join(layers)}</figure>
<b>{name.split('.')[0]} · {title}</b><small>{description}</small>Gemma · {label}</article>"""


def controls():
    html = [HEAD]
    for key, label in [('deepgaze','DeepGaze III'),('foreground','Foreground'),
                       ('gemma','Gemma'),('apple','Apple attention'),('box','Detector'),('heat','Heatmap')]:
        checked = '' if key=='heat' else 'checked'
        html.append(f'<label style="color:{COLORS.get(key,"#eac080")}"><input type="checkbox" value="{key}" {checked}> {label}</label>')
    return html


SCRIPT = """<script>
for(const c of document.querySelectorAll('canvas')){
 const ctx=c.getContext('2d'), im=ctx.createImageData(96,96), data=atob(c.dataset.map);
 for(let i=0;i<data.length;i++)im.data.set([255,100,35,Math.round(200*Math.sqrt(data.charCodeAt(i)/255))],i*4);
 ctx.putImageData(im,0,0);
}
for(const input of document.querySelectorAll('input'))input.onchange=()=>{
 for(const el of document.querySelectorAll('.'+input.value))el.classList.toggle('hidden',!input.checked);
};
</script></html>"""


def page(folder):
    result = read(folder/'results.json')
    html = controls()
    html.append('''</nav><h2>What each check would keep</h2>
    <p>15 existing vertical lines and 56 separate subject controls. Higher is better for correct lines
    and matched subjects. Lower is better for unsupported lines and unmatched subjects.
    This is a retrospective study. The 29 creator images are separate.</p>
    <div style="overflow:auto"><table style="text-align:left;border-spacing:14px 8px">
    <tr><th>Check</th><th>Correct lines</th><th>Unsupported lines</th>
    <th>Matched subjects</th><th>Unmatched subjects</th></tr>''')
    for key,label in [('deepgaze','DeepGaze III'),('foreground','Foreground'),('gemma','Gemma'),
                      ('majority','Two of three'),('unanimous','All three'),
                      ('apple','Apple attention'),('apple_majority','Two of three with Apple replacing DeepGaze'),
                      ('center','Image center')]:
        cells = []
        for group in ('rows','non_line_controls'):
            data = result[group]['support'][key]
            for kept,lost in [('kept','lost'),('remaining','prevented')]:
                n = len(data[kept])
                cells.append(f'<td>{n} / {n+len(data[lost])}</td>')
        html.append(f'<tr><th>{label}</th>'+''.join(cells)+'</tr>')
    html.append('</table></div><h2>Vertical thirds</h2>')
    for key,title in [('rows',''),('creator','Creator references'),('non_line_controls','Subject controls')]:
        if title:
            html.append(f'<details><summary>{title}</summary>')
        html.append('<div class="grid">')
        for n,row in result[key]['cases'].items():
            html.append(card(folder,n,row,key))
        html.append('</div></details>' if title else '</div>')
    html.append(SCRIPT)
    return ''.join(html)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    html = page(root)
    with (root/'index.html').open('x') as f:
        f.write(html)
