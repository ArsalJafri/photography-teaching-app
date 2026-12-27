"""Review scene judgments separately from grades and earlier attention overlays."""
from html import escape
from pathlib import Path
import sys

from attention_score import ROOT, read


def page(folder):
    html = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Photo Study · Single subjects</title>
<style>
*{box-sizing:border-box}body{max-width:1280px;margin:auto;padding:36px 4%;background:#151716;color:#faf5ea;font:16px/1.5 system-ui}
h1,h2{font:normal clamp(30px,4vw,50px)/1.1 Georgia}h2{font-size:30px}p{max-width:74ch;color:#d6d6d3}
small,summary,a{color:#efc47c}summary{cursor:pointer;padding:20px 0}section{border-top:1px solid #454641;margin-top:32px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:30px 18px}
article{max-width:520px}figure{margin:0;position:relative}img{display:block;width:100%;height:auto}
span{position:absolute;outline:2px solid #efc47c}strong,small{display:block;margin-top:8px}
table{text-align:left;border-spacing:0 8px;margin-bottom:16px}td,th{padding-right:20px;font-size:14px}
</style><small>PHOTO STUDY &nbsp; / &nbsp; OFFLINE REVIEW</small>
<h1>Is there one main subject?</h1>
<p>The gold box shows the detector’s selection. A separate model saw the grayscale photo alone and described its focus.
The extra check keeps a choice only when both boxes contain each other’s center and the description identifies one dominant subject.</p>
<p>Each card shows a single reviewer’s grade and the effect of the extra check. Unsupported includes ambiguous scenes.
These two batches were examined before the prompt was designed.</p>"""]
    for batch, title in [('nested-01','Riders, windows and vehicles'),('attention-new-01','Animals, boats and street scenes')]:
        data = read(folder/batch/'results.json')
        original = read(ROOT/batch/'results.json')
        html.append(f'<section><h2>{title}</h2><a href="../{batch}/index.html">Attention maps</a>')
        for group, heading in [('rows','Vertical lines'),('non_line_controls','Other subject choices')]:
            rows = data[group]['cases']
            if group != 'rows':
                html.append(f'<details><summary>{heading} · {len(rows)}</summary>')
            else:
                html.append(f'<h3>{heading}</h3>')
            html.append('<table><tr><th>Check</th><th>Supported kept</th><th>Unsupported kept</th></tr>')
            for key,label in [('mutual','Two-way boxes'),('single','Single subject'),('combined','Both checks')]:
                s = data[group]['summary'][key]
                good,bad = len(s['kept']),len(s['remaining'])
                html.append(f"<tr><td>{label}</td><td>{good} / {good+len(s['lost'])}</td><td>{bad} / {bad+len(s['prevented'])}</td></tr>")
            html.append('<div class="grid">')
            for n,r in rows.items():
                pick = original[group]['cases'][n]['primary']
                l,t,right,b = pick['box']
                label = escape(pick['label'])
                verdict = 'Supported' if r['supported'] else 'Unsupported'
                change = 'keep' if r['rules']['combined'] else 'withhold'
                role,focus = (escape(r['vote'][k]) for k in ('role','focus'))
                html.append(f"""<article><figure><img loading="lazy" src="../{batch}/gray/{n}.png" alt="{n}">
<span style="left:{100*l}%;top:{100*t}%;width:{100*(right-l)}%;height:{100*(b-t)}%"></span></figure>
<small>{n[:-4]} · {verdict} · {change}</small><strong>{label} → {role}</strong>{focus}</article>""")
            html.append('</div>')
            if group != 'rows':
                html.append('</details>')
        html.append('</section>')
    return ''.join(html)+'</html>'


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    html = page(folder)
    with (folder/'index.html').open('x') as out:
        out.write(html)
