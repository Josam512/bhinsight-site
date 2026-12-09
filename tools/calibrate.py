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

def worn_ring(path, cx=132.5, cy=126.0, R=42.5):
    """Couleur moyenne de la zone imprimée sur la photo Alcon de la lentille portée (même cadrage pour les 12 teintes)."""
    a = np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    r = np.hypot(x - cx, y - cy) / R; th = np.degrees(np.arctan2(y - cy, x - cx))
    m = (r > 0.70) & (r < 0.93) & (th > -15) & (th < 195)            # anneau imprimé, sans la paupière du haut
    px = a[m]; l = px.mean(axis=1)
    keep = (l >= np.percentile(l, 15)) & (l <= np.percentile(l, 90))
    return px[keep].mean(axis=0)

WORN = {'blue': 'Blue-colorblends-frl', 'brilliant-blue': 'BrilliantBlue-colorblends', 'gray': 'Gray-colorblends', 'true-sapphire': 'TrueSapphire',
        'amethyst': 'amethystcolorblends', 'brown': 'brown-colorblends', 'gemstone-green': 'gemstonegreencolorblends', 'green': 'greencolorblends',
        'honey': 'honeycolorblends', 'pure-hazel': 'purehazelcolorblends', 'sterling-gray': 'sterlinggraycolorblends', 'turquoise': 'turquoisecolorblendss'}
os.makedirs('tex/cal', exist_ok=True)
print('Alcon : gain par canal appliqué au nuancier à plat pour retrouver la teinte portée')
for name, worn in WORN.items():
    t = np.asarray(Image.open(f'tex/alcon-{name}.png')).astype(np.float32)
    m = t[..., 3] > 200; flat = t[..., :3][m].mean(axis=0) / 255
    target = worn_ring(f'dl/flc/{worn}.png') / 255
    gain = np.clip(invert(target) / flat, 0.5, 1.25)
    t[..., :3] = np.clip(t[..., :3] * gain, 0, 255)
    Image.fromarray(t.astype(np.uint8), 'RGBA').save(f'tex/cal/alcon-{name}.png')
    print(f'  {name:15s} porté {np.round(target * 255).astype(int)} à plat {np.round(flat * 255).astype(int)} gain {np.round(gain, 2)}')
print('SofLens : pigment déduit de la couleur portée, rayon par rayon')
for name in sf.SRC:
    cols, R, ctr = sf.measure(name)
    pig = np.array([invert(c / 255) for c in cols]) * 255
    sf.GAIN = 1.0; sf.texture(name, pig)
    os.replace(f'tex/soflens-{name}.png', f'tex/cal/soflens-{name}.png')
    print(f'  {name:11s} porté {np.round(cols[9]).astype(int)} pigment {np.round(pig[9]).astype(int)}')
data = {}
for f in sorted(os.listdir('tex/cal')):
    n = f[:-4]; o = f'tex/out/{n}.webp'
    Image.open(f'tex/cal/{f}').save(o, 'WEBP', quality=90, method=6, alpha_quality=95)
    data[n] = 'data:image/webp;base64,' + base64.b64encode(open(o, 'rb').read()).decode()
json.dump(data, open('tex/textures.json', 'w')); print(len(data), 'textures')
