"""Independent visual audit of placement. Do not expose this to blinded reviewers."""
from html import escape
from pathlib import Path
import sys

from line_confirmation import ROOT, audit, read

STUDIES = ('line-check-01','nested-01','attention-new-01','attention-01','attention-transfer-01')
HEAD = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Photo Study · Vertical thirds</title>
<style>
*{box-sizing:border-box}body{background:#151716;color:#f8f4eb;margin:auto;padding:32px 4%;max-width:1320px;font:16px/1.5 system-ui}
h1,h2{font:normal clamp(32px,4vw,54px)/1.1 Georgia;letter-spacing:-.03em}h2{font-size:30px}small,summary,em{color:#edc282}p{max-width:75ch;color:#d0d1ca}summary,label{cursor:pointer}
nav{display:flex;gap:10px 24px;flex-wrap:wrap;background:#151716f7;position:sticky;top:0;z-index:2;padding:14px 0;border-block:1px solid #46463e}
input{accent-color:#edc282}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:30px 25px}
figure{position:relative;margin:0}img{width:100%;display:block}span,i{position:absolute;pointer-events:none}
span{outline:2px solid currentColor}i{width:12px;height:12px;transform:translate(-50%,-50%);border-radius:50%;background:currentColor;border:1px solid black}
.r18{color:#f8bc58}.gemma{color:#7ee3df}.ref{color:#e6a9ff}.line{top:0;bottom:0;border-left:2px dashed #fff;outline:none}
strong,small{display:block;margin-top:8px}summary{padding:20px 0}details{border-top:1px solid #41423c;margin-top:24px}td,th{padding:5px 14px 5px 0;text-align:left}table{margin-bottom:20px}
</style><small>PHOTO STUDY &nbsp; / &nbsp; OFFLINE EVALUATION</small><h1>Do the centers <em>agree?</em></h1>
<p>Each photo already had a vertical line. The check keeps it only if both boxes contain each other’s center and both centers fall near the same vertical third. The dashed guide is the original line.</p>
<p>Supported means the original choice matched the review mark and its line. Unsupported includes ambiguous scenes. The reference box is hidden initially and appears only for marked subjects.</p>
<nav><label class="r18"><input type="checkbox" value="r18" checked> RT-DETR</label>
<label class="gemma"><input type="checkbox" value="gemma" checked> Gemma</label>
<label class="ref"><input type="checkbox" value="ref"> Review mark</label>
<label><input type="checkbox" value="line" checked> Vertical third</label></nav>"""


def outline(box, key):
    if not box:
        return ''
    l,t,r,b = box
    x,y = (l+r)*50,(t+b)*50
    return (f'<span class="{key}" style="left:{100*l}%;top:{100*t}%;width:{100*(r-l)}%;height:{100*(b-t)}%"></span>'
            f'<i class="{key}" style="left:{x}%;top:{y}%"></i>')


def card(batch,name,case,decision):
    side = decision['side']
    line = 100/3 if side=='left' else 200/3
    marks = outline(case['primary']['box'],'r18')+outline(case['language'].get('box'),'gemma')
    marks += outline(case.get('reference'),'ref')
    grade = 'Supported' if decision['supported'] else 'Unsupported'
    choice = 'Keep' if decision['rules']['both'] else 'Withhold'
    labels = []
    for source in ('primary','other'):
        x = decision[source+'_x']
        labels.append(f"{escape(decision[source+'_label'])} · {100*x:.1f}%" if x is not None else 'No selection')
    return f"""<article><figure><img loading="lazy" alt="{name}" src="../{batch}/gray/{name}.png">
    <span class="line" style="left:{line}%"></span>{marks}</figure>
    <small>{name} · {side} third</small><strong>{grade} · {choice}</strong>
    <div class="r18">{labels[0]}</div><div class="gemma">{labels[1]}</div></article>"""


def page():
    html = [HEAD]
    for batch in STUDIES:
        new = batch==STUDIES[0]
        data = audit(ROOT/batch)
        cases = read(ROOT/batch/'results.json')['rows']['cases']
        if new:
            html.append('<h2>Fresh test · 51 photos</h2><p>Review caution · The locked dog mark in d49 is displaced to the left. Its original grade is preserved below.</p>')
        else:
            html.append(f'<details><summary>Earlier study · {batch}</summary>')
        html.append('<table><tr><th>Check</th><th>Supported kept</th><th>Unsupported kept</th></tr>')
        for rule,label in [('original','Original'),('region','Region'),('side','Line'),('both','Both')]:
            s = data['summary'][rule]
            html.append(f"<tr><td>{label}</td><td>{len(s['kept'])}</td><td>{len(s['remaining'])}</td></tr>")
        html.append('</table><section>')
        for name,decision in data['cases'].items():
            html.append(card(batch,name,cases[name],decision))
        html.append('</section>' if new else '</section></details>')
    html.append("""<script>
for(const input of document.querySelectorAll('input')){
 input.onchange=()=>document.querySelectorAll('figure .'+input.value).forEach(el=>el.hidden=!input.checked);
 input.onchange();
}
</script></html>""")
    return ''.join(html)


if __name__=='__main__':
    html = page()
    with Path(sys.argv[1]).open('x') as f:
        f.write(html)
