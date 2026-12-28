"""Diagnostic red outline for distinguishing an exact region from nearby signs."""
from pathlib import Path
import sys
from PIL import ImageDraw

from text_center import centered, window
from text_context import PROMPT, run
from text_distant import cases as distant
from text_geometry import cases as geometry
from text_stress import cases as stress

TARGET = PROMPT.replace('What carries the lettering at the center of this crop?',
    'Look only INSIDE the thin red rectangle. If it contains no lettering, return other. '
    'Ignore all signs outside the rectangle. What carries the lettering inside it?')


def outlined(image,box,mirror):
    im = centered(image,box,mirror).convert('RGB')
    x,y,u,v = window(image.size,box,mirror)
    left,top = round(x-u),round(y-v)
    l,t,r,b = box
    if mirror:
        l,r = 1-r,1-l
    width = max(1,round(min(im.size)/100))
    border = (round(l*image.width)-left-width,round(t*image.height)-top-width,
              round(r*image.width)-left+width,round(b*image.height)-top+width)
    ImageDraw.Draw(im).rectangle(border,outline='red',width=width)
    return im


def selected(root):
    yield from distant(root/'text-distant-01')
    for key,source,p in geometry(root):
        if key in ('geometry-n36-0','geometry-n39-0','geometry-a3-0',
                   'geometry-nw4-1','geometry-nw4-2'):
            yield key,source,p
    for key,source,p in stress(root/'text-stress-01'):
        if key in ('probe-t33-glass','auto-l7-0','probe-v15-plate'):
            yield key,source,p


if __name__=='__main__':
    run(Path('results'),Path(sys.argv[1]),selected,outlined,TARGET)
