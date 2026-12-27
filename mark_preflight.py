"""Review normalized reference coordinates before inference, without model outputs."""
from html import escape
from pathlib import Path
import json
import os
import sys
from urllib.parse import quote

from PIL import Image

from attention_validation import inputs


def normalized(mark, dimensions):
    label, size, rect, detail = mark
    w,h = size
    if w <= 0 or h <= 0 or detail is not None:
        raise ValueError('Expected positive preview size and whole-subject marks')
    iw,ih = dimensions
    # Both preview dimensions may have been rounded to whole pixels.
    if abs(w*ih-h*iw) > (iw+ih)/2:
        raise ValueError('Preview proportions differ from source')
    if label in ('none','ambiguous'):
        if rect is not None:
            raise ValueError('Unexpected subject rectangle')
        return None
    l,t,r,b = rect
    if not 0 <= l < r <= w or not 0 <= t < b <= h:
        raise ValueError('Review box outside the preview or empty')
    return l/w,t/h,r/w,b/h


def render(folder, output):
    files = inputs(folder)
    marks = json.loads((folder/'marks.json').read_text())
    if files.keys()!=marks.keys():
        raise ValueError('Photo and review membership differ')
    cards = []
    for name,path in files.items():
        with Image.open(path) as im:
            box = normalized(marks[name],im.size)
            w,h = im.size
        src = escape(quote(os.path.relpath(path,output.parent)))
        overlay = ''
        if box:
            l,t,r,b = box
            overlay = f'<i style="left:{100*l}%;top:{100*t}%;width:{100*(r-l)}%;height:{100*(b-t)}%"></i>'
        cards.append(f"""<article id="{escape(path.stem)}"><figure style="width:min(100%,{round(460*w/h)}px)">
        <a href="{src}"><img loading="lazy" src="{src}" width="{w}" height="{h}" alt="{escape(name)}"></a>
        {overlay}</figure><strong>{escape(name)}</strong> · {escape(marks[name][0])}</article>""")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Photo Study · Check reference boxes</title>
<style>
body{max-width:1350px;margin:auto;padding:26px 5%;font:16px/1.55 system-ui;color:#eae9dd;background:#151716}
h1{font:normal 42px Georgia}small,strong{color:#edc282}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:22px}
figure{margin:0 0 9px;position:relative}img{display:block;width:100%;height:auto}i{position:absolute;outline:2px solid #edc282;box-shadow:0 0 0 3px #17181588;pointer-events:none}
label{display:block;position:sticky;top:0;background:#151716;z-index:2;padding:14px 0}article{scroll-margin-top:60px}
body:has(input:checked) i{display:none}p{max-width:70ch}
</style><small>PHOTO STUDY &nbsp; / &nbsp; REFERENCES ONLY</small>
<h1>Check the subject boundaries</h1><p>Inspect each edge against the entire visible subject. Click a photo to see the original.
Scenes marked ambiguous or none have no box. This page cannot change a mark or show a prediction.</p>
<label><input type="checkbox"> Hide boxes</label><main>""" + ''.join(cards) + '</main></html>'


if __name__=='__main__':
    src,dst = map(Path,sys.argv[1:])
    html = render(src,dst)
    with dst.open('x') as out:
        out.write(html)
