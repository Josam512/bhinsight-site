"""Découpe chaque lentille des nuanciers Alcon et en fait une texture RGBA (zone imprimée seule)."""
import sys, numpy as np
from PIL import Image
NAMES = ['blue','brilliant-blue','true-sapphire','amethyst','brown','honey','pure-hazel','gray','green','gemstone-green','turquoise','sterling-gray']

def load(path):
    im = Image.open(path).convert('RGBA'); a = np.asarray(im).astype(np.float32)
    rgb = a[...,:3]; al = a[...,3:]/255.0
    return rgb*al + 255*(1-al)            # aplatie sur blanc

def cells(rgb):
    h = 215                                # les libellés commencent plus bas
    dark = (255 - rgb[:h].min(axis=2)) > 12
    cols = dark.sum(axis=0) > 2
    runs=[]; s=None
    for x,v in enumerate(cols):
        if v and s is None: s=x
        if not v and s is not None:
            if x-s>60: runs.append((s,x))
            s=None
    if s is not None and len(cols)-s>60: runs.append((s,len(cols)))
    out=[]
    for x0,x1 in runs:
        rows = dark[:, x0:x1].sum(axis=1) > 2
        ys = np.where(rows)[0]; out.append((x0,x1,ys.min(),ys.max()+1))
    return out

if __name__ == '__main__':
    for tag,path in (('aoc','dl/more/aoc-chart.png'),('flc','dl/more/flc-chart.png')):
        rgb = load(path); cs = cells(rgb)
        print(tag, rgb.shape, len(cs), [(x1-x0, y1-y0) for x0,x1,y0,y1 in cs])
        for n,(x0,x1,y0,y1) in zip(NAMES,cs):
            Image.fromarray(rgb[y0:y1,x0:x1].astype(np.uint8)).save(f'tex/raw-{tag}-{n}.png')
    a=np.asarray(Image.open('tex/raw-aoc-blue.png')).astype(int); b=np.asarray(Image.open('tex/raw-flc-blue.png')).astype(int)
    print('tailles', a.shape, b.shape)
    if a.shape==b.shape: print('écart moyen aoc/flc blue', np.abs(a-b).mean())
