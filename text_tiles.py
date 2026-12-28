"""Explore small lettering in overlapping half-frame tiles at double scale."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image
from text_stress import read
from text_trial import METHODS, VIEWS, center, evaluate
from text_confirm import confirmed
from text_geometry import additional


def windows(size):
    w,h = size
    a,b = (w+1)//2,(h+1)//2
    return [(x,y,x+a,y+b) for y in (0,(h-b)//2,h-b) for x in (0,(w-a)//2,w-a)]


def restore(item,window,size):
    x,y,r,b = window
    w,h = size
    l,t,u,v = item['box']
    return dict(item,box=[(x+l*(r-x))/w,(y+t*(b-y))/h,(x+u*(r-x))/w,(y+v*(b-y))/h])


def owner(box,tiles,size):
    x,y = center(box)
    w,h = size
    return min(range(len(tiles)),key=lambda i:
               (center(tiles[i])[0]-x*w)**2+(center(tiles[i])[1]-y*h)**2)


def scan(binary,image):
    tiles = windows(image.size)
    with TemporaryDirectory() as temp:
        files = []
        for i,tile in enumerate(tiles):
            im = image.crop(tile)
            path = Path(temp)/f'{i}.png'
            im.resize((im.width*2,im.height*2),Image.Resampling.LANCZOS).save(path)
            files.append(path)
        lines = subprocess.check_output([binary,*files],text=True).splitlines()
    out = {m:[] for m in METHODS}
    for i,(tile,line) in enumerate(zip(tiles,lines,strict=True)):
        for m,items in json.loads(line).items():
            if m in METHODS:
                for item in items:
                    p = restore(item,tile,image.size)
                    if owner(p['box'],tiles,image.size)==i:
                        out[m].append(p)
    return out


def proposals(row):
    empty = {'results':{m:{v:[] for v in VIEWS} for m in METHODS}}
    return confirmed(row,empty)+additional(row,empty)


def detect(binary,folder, references=Path('text_distant.json'), source=Path('results/text-distant-01')):
    folder.mkdir()
    marks = read(references)
    raw = {}
    for k in marks:
        raw[k] = {v:scan(binary,Image.open(source/(k+'.jpg')/(v+'.png'))) for v in VIEWS}
        print(k,flush=True)
    with (folder/'raw.json').open('x') as f:
        json.dump(raw,f,ensure_ascii=False)
    scores = evaluate(raw,marks)
    for row in scores.values():
        row['tiles'] = proposals(row)
    with (folder/'scores.json').open('x') as f:
        json.dump(scores,f,ensure_ascii=False,indent=2)


if __name__=='__main__':
    detect(sys.argv[1],Path(sys.argv[2]))
