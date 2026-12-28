"""Render the saved proposal audit as a local review with toggleable layers."""
from html import escape
import json
from pathlib import Path
import sys

from subject_probes import VIEWS


def box(rect, kind, title):
    l,t,r,b = rect
    return (f'<span class="{kind}" title="{escape(title)}" '
            f'style="left:{100*l}%;top:{100*t}%;width:{100*(r-l)}%;height:{100*(b-t)}%"></span>')


def page(ledger):
    html = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Subject identification · Missed subjects</title>
<style>
body{margin:auto;max-width:1180px;background:#151716;color:#f7f3e9;padding:2rem 4%;font:16px/1.5 system-ui}
h1,h2{font:normal 2.3rem Georgia;margin:1rem 0}h2{font-size:1.6rem}p{max-width:78ch}
nav{position:sticky;top:0;z-index:3;background:#151716fa;border-block:1px solid #444;padding:1rem 0}
label{display:inline-block;margin-right:1rem}input{accent-color:currentColor}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:1rem 2rem}
figure{position:relative;margin:0}img{width:100%;display:block}span{position:absolute;outline:2px solid}
.target{color:#ff86a7}.retained{color:#edc282}.weak{color:#7ee3df}span.weak{outline-style:dashed}
span.target{pointer-events:none}small{color:#c7c9c2}
</style><h1>Where did the detector look?</h1>
<p>Seven grayscale photos, nine missed subjects. Dashed boxes show the four views of the
consistent path with the highest minimum score at each mark, including scores below 0.5.
A shared box appears once. The saved grades are unchanged.</p>
<nav><label class="target"><input type="checkbox" checked value="target">Reference</label>
<label class="retained"><input type="checkbox" checked value="retained">Retained</label>
<label class="weak"><input type="checkbox" checked value="weak">Below threshold</label></nav><main>''']
    for key, row in ledger.items():
        batch, name = key.split('/')
        layers = [box(p['box'],'retained',p['label']) for p in row['retained']]
        descriptions = []
        drawn = set()
        for target, paths in row['paths'].items():
            ref = row['scene']['subjects'][target]
            layers.append(box(ref['box'],'target',target))
            if not paths:
                count = sum(p['iou'][target]>0 for v in row['views'].values() for p in v['proposals'])
                message = 'No overlap in any view' if not count else 'Overlap without a consistent path at the mark'
            else:
                best = max(paths,key=lambda p:p['minimum_score'])
                message = f"{best['label']} · lowest score {best['minimum_score']:.3f}"
                for view, rank in zip(VIEWS,best['ranks'],strict=True):
                    if (view,rank) in drawn:
                        continue
                    drawn.add((view,rank))
                    p = next(p for p in row['views'][view]['proposals'] if p['rank']==rank)
                    layers.append(box(p['box'],'weak',f"{view} #{rank} {p['label']} {p['score']:.3f}"))
            descriptions.append(escape(target+' · '+message))
        src = f'../{batch}/{name}/gray.png'
        html.append(f'<article><h2>{escape(name[:-4])}</h2><figure><img src="{src}" alt="{escape(name)}">'
                    + ''.join(layers) + '</figure><p>' + '<br>'.join(descriptions) + '</p></article>')
    return ''.join(html)+'''</main><script>
for(const input of document.querySelectorAll('input')){
 input.onchange=()=>document.querySelectorAll('span.'+input.value).forEach(el=>el.hidden=!input.checked);
 input.onchange();
}
</script></html>'''


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    html = page(json.loads((folder/'misses.json').read_text()))
    with (folder/'index.html').open('x') as stream:
        stream.write(html)
