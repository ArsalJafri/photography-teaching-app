"""Compare displaced context crops with equal-size, centered gray-padded crops."""
from pathlib import Path
import sys

from PIL import Image
from text_context import cases, confirmation_cases, run
from text_geometry import cases as geometry
from text_stress import cases as stress
from text_trial import center


def window(size,box,mirror):
    w,h = size
    x,y = center(box)
    x = (1-x if mirror else x)*w
    y *= h
    side = max(2*(box[2]-box[0])*w,6*(box[3]-box[1])*h)
    u,v = min(.85*w,side)/2,min(.85*h,side)/2
    return x,y,u,v


def displaced(size,box):
    x,y,u,v = window(size,box,False)
    w,h = size
    cx,cy = max(u,min(w-u,x))/w,max(v,min(h-v,y))/h
    l,t,r,b = box
    return not (l<=cx<=r and t<=cy<=b)


def centered(image,box,mirror):
    x,y,u,v = window(image.size,box,mirror)
    left,top,right,bottom = (round(c) for c in (x-u,y-v,x+u,y+v))
    out = Image.new('L',(right-left,bottom-top),127)
    out.paste(image.convert('L'),(-left,-top))
    return out


def batches(root):
    yield root/'text-stress-01/context',stress(root/'text-stress-01')
    yield root/'text-geometry-01',geometry(root)
    yield root/'text-context-01',cases(root)
    yield root/'text-context-02',confirmation_cases(root)


def selected(root):
    for _,items in batches(root):
        for key,source,p in items:
            with Image.open(source/'gray.png' if source.is_dir() else source) as im:
                if displaced(im.size,p['box']):
                    yield key,source,p


if __name__=='__main__':
    run(Path('results'),Path(sys.argv[1]),selected,centered)
