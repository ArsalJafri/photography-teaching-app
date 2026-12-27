"""Inspect retained grayscale detections and flag possible repeats offline."""
from collections import Counter
from html import escape
from itertools import combinations
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote

from candidate_ranks import ROOT, matches, read, tracks


def pairs(boxes):
    return [(i, j) for i, j in combinations(sorted(boxes), 2)
            if matches(boxes[i], boxes[j])]


def inspect(cases, notes):
    rows = []
    expected = {k for k, c in cases.items() if c['consistent_boxes']}
    if set(notes) != expected:
        raise ValueError('Review membership mismatch')
    for key in sorted(expected):
        batch, name = key.split('/')
        data = read(ROOT / batch / 'r18' / (name + '.json'))
        boxes = {p[0][0]: p[0][1] for p in tracks(data)}
        if len(boxes) != cases[key]['consistent_boxes'] or set(map(str, boxes)) != set(notes[key]):
            raise ValueError('Check retained ranks for ' + key)
        flags = pairs(boxes)
        for rank, box in sorted(boxes.items()):
            label, verdict, note = notes[key][str(rank)]
            if label != box['label']:
                raise ValueError('Check saved label for ' + key)
            related = [i for i, j in flags if j == rank]
            rows.append(dict(photo=key, rank=rank, **box, earlier=related,
                             verdict=verdict, note=note))
    return dict(counts=dict(Counter(r['verdict'] for r in rows)), rows=rows)


def page(result, folder):
    html = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Subject review</title><style>
body{margin:4vw auto;padding:0 5%;max-width:1250px;background:#151716;color:#faf6ed;font:16px/1.5 system-ui}
h1{font:normal clamp(36px,5vw,60px) Georgia;margin:10px 0}small,b{color:#edc282}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:28px 20px}
figure{margin:0;position:relative;cursor:zoom-in}img{display:block;width:100%}
i{position:absolute;outline:2px solid #edc282;box-shadow:0 0 0 3px #0008}
article.full{grid-column:1/-1}article.full figure{max-width:960px;cursor:zoom-out}
button{background:transparent;color:inherit;padding:8px 14px;border:1px solid #888;border-radius:20px;margin:0 5px 18px 0;cursor:pointer}
button[aria-pressed=true]{background:#edc282;color:#171817}p{max-width:70ch}
</style><small>PHOTO STUDY &nbsp; / &nbsp; SUBJECTS</small><h1>Inside each box</h1>
<p>One visual review of the four-view detections. Select a photo to enlarge it.
A possible repeat means two boxes with the same label each contain the other’s center.</p>''']
    for label, count in [('All', len(result['rows'])), *result['counts'].items()]:
        html.append(f'<button aria-pressed="{str(label=="All").lower()}" data-mode="{escape(label)}">{escape(label)} · {count}</button>')
    html.append('<main>')
    for r in result['rows']:
        batch, name = r['photo'].split('/')
        src = quote(os.path.relpath((ROOT/batch/'gray'/(name+'.png')).resolve(), folder.resolve()))
        l, t, right, bottom = r['box']
        flag = ' · Possible repeat of '+', '.join('#'+str(i) for i in r['earlier']) if r['earlier'] else ''
        html.append(f'''<article data-mode="{escape(r['verdict'])}">
<figure tabindex="0" role="button" aria-label="Toggle size for {escape(name)} rank {r['rank']}">
<img loading="lazy" src="{src}" alt="{escape(r['label'])}">
<i style="left:{l*100}%;top:{t*100}%;width:{(right-l)*100}%;height:{(bottom-t)*100}%"></i></figure>
<small>{escape(name)} · #{r['rank']} · {r['score']:.2f}{flag}</small>
<div><b>{escape(r['label'])}</b> · {escape(r['verdict'])}</div>{escape(r['note'])}</article>''')
    html.append('''</main><script>
const buttons=document.querySelectorAll('button');
for(const b of buttons)b.onclick=()=>{
 for(const item of buttons)item.setAttribute('aria-pressed',item===b);
 for(const card of document.querySelectorAll('article'))
  card.hidden=b.dataset.mode!=='All' && card.dataset.mode!==b.dataset.mode;
};
for(const f of document.querySelectorAll('figure')){
 f.onclick=()=>{f.parentNode.classList.toggle('full');f.scrollIntoView({block:'nearest'})};
 f.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();f.click()}};
}
</script></html>''')
    return ''.join(html)


if __name__ == '__main__':
    candidates, notes, folder = map(Path, sys.argv[1:])
    result = inspect(read(candidates)['cases'], read(notes))
    with (folder/'boxes.json').open('x') as f:
        json.dump(result, f, indent=2)
    with (folder/'index.html').open('x') as f:
        f.write(page(result, folder))
