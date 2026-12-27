"""Summarize independent clicks locally, without changing any placement grades."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import os
from urllib.parse import quote
import sys

from anchor_review import ROOT, items, read, score


def summarize(rows):
    named = [r['anchors'] for r in rows if r['choice']=='anchors']
    totals = dict(photos=len(rows), choices=dict(Counter(r['choice'] for r in rows)),
                  multiple=sum(len(a)>1 for a in named),
                  additional=sum(len(a)-1 for a in named))
    for key in ('primary','secondary'):
        totals[key] = dict(first=sum(a[0][key] for a in named),
                           any_mark=sum(any(p[key] for p in a) for a in named),
                           additional=sum(p[key] for a in named for p in a[1:]),
                           all_marks=sum(all(p[key] for p in a) for a in named))
    return totals


def report(reply):
    rows = score(reply)
    cases = items()
    summaries = {'all':summarize(list(rows.values()))}
    for name,issued in [('lines',True),('controls',False)]:
        summaries[name] = summarize([r for k,r in rows.items()
                                     if bool(cases[k]['primary']['line'])==issued])
    return dict(summary=summaries,rows=rows)


def box(rect, kind):
    if not rect:
        return ''
    l,t,r,b = rect
    return f'<span class="{kind}" style="left:{100*l}%;top:{100*t}%;width:{100*(r-l)}%;height:{100*(b-t)}%"></span>'


def page(result, folder):
    totals = result['summary']['all']
    choices = totals['choices']
    html = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Photo Study · Your review</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:32px 5%;max-width:1300px;background:#151716;color:#f7f3e9;font:16px/1.5 system-ui}
h1{font:normal clamp(36px,5vw,58px)/1.08 Georgia;margin:18px 0}em,small,.primary{color:#edc282}.secondary{color:#7ee3df}
p{max-width:75ch;color:#d0d1ca}nav{position:sticky;top:0;z-index:2;display:flex;gap:12px 20px;flex-wrap:wrap;padding:14px 0;background:#151716fa;border-block:1px solid #424540}
label{cursor:pointer}input{accent-color:#edc282}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(330px,100%),1fr));gap:36px 24px;margin-top:24px}
figure{position:relative;margin:0 0 12px}img{display:block;width:100%}span,i{position:absolute;pointer-events:none}
span{outline:2px solid currentColor}span.secondary{outline-style:dashed}i{background:#faf6ed;color:#171817;transform:translate(-50%,-50%);text-align:center;border-radius:50%;border:1px solid #111;font:600 13px/23px system-ui;width:25px;height:25px}
i:first-of-type{background:#edc282}article{scroll-margin-top:110px}ol{padding-left:24px;margin:8px 0}li{overflow-wrap:anywhere}small{display:block;margin-top:6px}table{border-spacing:0 8px;text-align:left}td,th{padding-right:16px}
</style><small>PHOTO STUDY &nbsp; / &nbsp; INDEPENDENT REVIEW</small><h1>What you <em>noticed first</em></h1>"""]
    html.append(f"""<p>{choices.get('anchors',0)} photos with named points · {choices.get('scene',0)} whole scenes · {choices.get('unsure',0)} unsure.
    You marked more than one point on {totals['multiple']} photos.</p>
    <p>The counts show where your taps landed. A box can contain several subjects or details.
    Whole scenes and unsure responses are listed separately and excluded from the tap counts.</p>
    <table><tr><th>Box</th><th>First tap</th><th>Any tap</th><th>Later taps</th></tr>""")
    for key,label in [('primary','RT-DETR'),('secondary','Gemma')]:
        data = totals[key]
        n = choices.get('anchors',0)
        html.append(f"""<tr><td>{label}</td><td>{data['first']} / {n}</td>
        <td>{data['any_mark']} / {n}</td><td>{data['additional']} / {totals['additional']}</td></tr>""")
    html.append("""</table><nav><label><input type="checkbox" checked value="marks"> Your taps</label>
    <label class="primary"><input type="checkbox" checked value="primary"> RT-DETR</label>
    <label class="secondary"><input type="checkbox" value="secondary"> Gemma</label></nav><main>""")
    cases = items()
    for i,(key,r) in enumerate(result['rows'].items(),1):
        batch,name = key.split('/')
        case = cases[key]
        path = quote(os.path.relpath((ROOT/batch/'gray'/(name+'.png')).resolve(),folder.resolve()))
        primary,other = case['primary'],case['language']
        layers = box(primary['box'],'primary')+box(other.get('box'),'secondary')
        for j,mark in enumerate(r['anchors'],1):
            x,y = mark['point']
            layers += f'<i class="marks" style="left:{x*100}%;top:{y*100}%">{j}</i>'
        if r['anchors']:
            answer = '<ol>'+''.join('<li>'+escape(m['name'])+'</li>' for m in r['anchors'])+'</ol>'
        else:
            answer = '<p>'+{'scene':'The scene as a whole','unsure':'Unsure'}[r['choice']]+'</p>'
        html.append(f"""<article id="photo-{i}"><figure><img loading="lazy" alt="Photo {i}"
        src="{path}">{layers}</figure><small>PHOTO {i:02d}</small>{answer}
        <div class="primary">RT-DETR · {escape(primary['label'])}</div>
        <div class="secondary">Gemma · {escape(other.get('label','No choice'))}</div></article>""")
    html.append("""</main><script>
for(const input of document.querySelectorAll('input')){
 input.onchange=()=>document.querySelectorAll('figure .'+input.value).forEach(el=>el.hidden=!input.checked);
 input.onchange();
}
</script></html>""")
    return ''.join(html)


if __name__=='__main__':
    src,dst = map(Path,sys.argv[1:])
    result = report(read(src))
    html = page(result,dst)
    with (dst/'summary.json').open('x') as f:
        json.dump(result['summary'],f,indent=2)
    with (dst/'index.html').open('x') as f:
        f.write(html)
