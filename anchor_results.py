"""Summarize independent clicks locally, without changing any placement grades."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import os
from urllib.parse import quote
import sys

from anchor_review import ROOT, items, read, score


def identify(row, case, guide):
    marks = row['anchors']
    marks.sort(key=lambda m:(m['point'],m['name']))
    subjects = {}
    for mark,(name,identity,kind) in zip(marks,guide['marks'],strict=True):
        if name != mark['name']:
            raise ValueError('Review names must match in spatial order')
        if subjects.setdefault(identity,kind) != kind:
            raise ValueError('Conflicting subject types')
        mark['subject'] = identity
    row['subjects'] = subjects
    for key,model in [('primary','primary'),('secondary','language')]:
        label = case[model].get('label')
        kind = guide['labels'][label] if label else None
        hits = {m['subject'] for m in marks if m[key] and subjects[m['subject']]==kind}
        row[key] = hits.pop() if len(hits)==1 else None


def summarize(rows):
    named = [r for r in rows if r['choice']=='anchors']
    totals = dict(photos=len(rows), choices=dict(Counter(r['choice'] for r in rows)),
                  subjects=sum(len(r['subjects']) for r in named))
    for key in ('primary','secondary'):
        totals[key] = sum(r[key] is not None for r in named)
    return totals


def report(reply, guide):
    rows = score(reply)
    cases = items()
    for key,row in rows.items():
        if row['anchors']:
            identify(row,cases[key],guide[key])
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
article{scroll-margin-top:110px}ol{padding-left:24px;margin:8px 0}li{overflow-wrap:anywhere}small{display:block;margin-top:6px}table{border-spacing:0 8px;text-align:left}td,th{padding-right:16px}
</style><small>PHOTO STUDY &nbsp; / &nbsp; INDEPENDENT REVIEW</small><h1>Which <em>subjects</em> matched?</h1>"""]
    html.append(f"""<p>{choices.get('anchors',0)} photos with named points · {choices.get('scene',0)} whole scenes · {choices.get('unsure',0)} unsure.
    Only photos with named subjects count. Numbers run left to right.</p>
    <p>Each model returned one selection per photo. A match needs a compatible label and a box
    containing a mark for just one subject of that type. Two eyes count as one cat.
    A group box cannot identify individual riders. This checks identity only.</p>
    <table><tr><th>Selection</th><th>Individual subjects matched</th></tr>""")
    for key,label in [('primary','RT-DETR'),('secondary','Gemma')]:
        html.append(f"<tr><td>{label}</td><td>{totals[key]} / {totals['subjects']}</td></tr>")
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
        def outcome(model):
            if not r['anchors']:
                return ''
            return ' · '+escape(r[model] or 'No individual match')

        html.append(f"""<article id="photo-{i}"><figure><img loading="lazy" alt="Photo {i}"
        src="{path}">{layers}</figure><small>PHOTO {i:02d}</small>{answer}
        <div class="primary">RT-DETR · {escape(primary['label'])}{outcome('primary')}</div>
        <div class="secondary">Gemma · {escape(other.get('label','No choice'))}{outcome('secondary')}</div></article>""")
    html.append("""</main><script>
for(const input of document.querySelectorAll('input')){
 input.onchange=()=>document.querySelectorAll('figure .'+input.value).forEach(el=>el.hidden=!input.checked);
 input.onchange();
}
</script></html>""")
    return ''.join(html)


if __name__=='__main__':
    src,dst = map(Path,sys.argv[1:])
    result = report(read(src),read(dst/'identities.json'))
    html = page(result,dst)
    with (dst/'summary.json').open('x') as f:
        json.dump(result['summary'],f,indent=2)
    with (dst/'index.html').open('x') as f:
        f.write(html)
