"""Recale chaque texture pour que, une fois passée dans le rendu de l'essayage sur un iris brun,
elle donne la couleur que montre le fabricant sur ses photos de lentille portée."""
import numpy as np, importlib.util, json, base64, os
from PIL import Image
spec = importlib.util.spec_from_file_location('sf', 'soflens.py'); sf = importlib.util.module_from_spec(spec); spec.loader.exec_module(sf)
IRIS = np.array([72, 46, 36]) / 255.0          # iris brun moyen, comme les modèles des photos fabricants
I = 0.85                                       # opacité par défaut de la lentille dans l'essayage

def soft_light(cb, cs):
    d = np.where(cb <= 0.25, ((16 * cb - 12) * cb + 4) * cb, np.sqrt(cb))
    return np.where(cs <= 0.5, cb - (1 - 2 * cs) * cb * (1 - cb), cb + (2 * cs - 1) * (d - cb))

def over(cb, ab, cs, a_s, blend):
    csb = (1 - ab) * cs + ab * blend(cb, cs)
    ao = a_s + ab * (1 - a_s)
    return (a_s * csb + (1 - a_s) * ab * cb) / ao, ao

def pipeline(p, s=IRIS):
    """Couleur finale à l'écran pour un pigment p posé sur un iris s (mêmes étapes que drawLenses)."""
    c, a = p, I
    c, a = over(c, a, s, 0.85, soft_light)
    c, a = over(c, a, s, 0.18, lambda cb, cs: cb * cs)
    c, a = over(c, a, s, 0.60, np.maximum)
    return a * c + (1 - a) * s

GRID = np.linspace(0, 1, 512)
def invert(target):
    """Pigment qui, une fois rendu, donne la couleur cible (par canal)."""
    out = np.zeros(3)
    for ch in range(3):
        res = pipeline(GRID, IRIS[ch]); out[ch] = GRID[np.argmin(np.abs(res - target[ch]))]
    return out

