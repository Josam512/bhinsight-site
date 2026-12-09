"""SofLens Natural Colors : couleurs mesurées sur la photo Bausch + Lomb de chaque teinte portée,
relief des stries repris de la même photo (luminosité seule), zone optique et bords recalculés."""
import numpy as np, importlib.util, os, json, base64
from PIL import Image, ImageFilter
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
sf = load('sf', 'soflens.py'); cal = load('cal', 'calibrate_fn.py')
OUT = 256; RO = 122.0; Z = 6

def relief(name, R, cx, cy, r, th):
    """Variation de luminosité de l'iris sur la photo, rapportée à la moyenne de son rayon (1 = neutre)."""
    im = Image.open(f'dl/sl/cl/{sf.SRC[name]}.jpg').convert('L').filter(ImageFilter.MedianFilter(3))
    big = np.asarray(im.resize((im.width * Z, im.height * Z), Image.BICUBIC).filter(ImageFilter.GaussianBlur(Z * 0.3))).astype(np.float32)
    def sample(angle):
        sx = (cx + np.clip(r, 0, 1) * 0.93 * R * np.cos(angle)) * Z; sy = (cy + np.clip(r, 0, 1) * 0.93 * R * np.sin(angle)) * Z
        return big[np.clip(sy, 0, big.shape[0] - 1).astype(int), np.clip(sx, 0, big.shape[1] - 1).astype(int)]
    t = np.clip((np.sin(th) + 0.30) / 0.30, 0, 1); w = t * t * (3 - 2 * t)      # le haut, sous la paupière, reprend le bas en miroir
    lum = w * sample(th) + (1 - w) * sample(-th)
    out = np.ones_like(lum)
    for k in np.arange(0.36, 1.0, 0.02):
        m = (r >= k) & (r < k + 0.02)
        if m.any(): out[m] = lum[m] / max(np.median(lum[m]), 1)
    out = np.clip(out, 0.72, 1.30)                                                # sans le reflet de la lampe ni les cils
    return np.asarray(Image.fromarray(((out - 0.5) * 255).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255 + 0.5

def build(name, with_relief=True):
    cols, R, (cx, cy) = sf.measure(name)
    # le bord de l'iris ne doit pas ramasser le blanc de l'œil : pas plus clair que le milieu de l'anneau
    mid = cols[6:12].mean(axis=1).mean()
    for k in range(12, len(cols)):
        l = cols[k].mean()
        if l > 1.08 * mid: cols[k] = cols[k] * (1.08 * mid / l)
    pig = np.array([cal.invert(c / 255) for c in cols]) * 255
    # la correction par canal tire trop vers le bleu-vert sur un iris très foncé : on n'en garde que la moitié,
    # l'autre moitié conserve la teinte de la photo, simplement éclaircie d'autant
    lum_gain = pig.mean(axis=1, keepdims=True) / np.maximum(cols.mean(axis=1, keepdims=True), 1)
    pig = np.clip(0.5 * pig + 0.5 * cols * lum_gain, 0, 255)
    sf.GAIN = 1.0; sf.texture(name, pig)                                           # profil de couleur + zone optique + bords
    t = np.asarray(Image.open(f'tex/soflens-{name}.png')).astype(np.float32); os.remove(f'tex/soflens-{name}.png')
    if with_relief:
        y, x = np.mgrid[0:OUT, 0:OUT].astype(np.float32); c = OUT / 2 - 0.5
        r = np.hypot(x - c, y - c) / RO; th = np.arctan2(y - c, x - c)
        # on retire la trame calculée (on repart du profil lisse) et on applique le relief de la photo
        ks = np.linspace(0.36, 0.90, len(pig)); smooth = np.stack([np.interp(r, ks, pig[:, i]) for i in range(3)], axis=2)
        t[..., :3] = np.clip(smooth * relief(name, R, cx, cy, r, th)[..., None], 0, 255)
    Image.fromarray(t.astype(np.uint8), 'RGBA').save(f'tex/cal/soflens-{name}.png')

if __name__ == '__main__':
    names = list(sf.SRC)
    for n in names: build(n, with_relief=(n != 'dark-hazel'))                     # Dark Hazel : seule une vignette de 70 px existe
    bg = (58, 36, 22); sheet = Image.new('RGB', (OUT * 5, OUT * 2), bg)
    for i, n in enumerate(names):
        cell = Image.new('RGBA', (OUT, OUT), bg + (255,)); cell.alpha_composite(Image.open(f'tex/cal/soflens-{n}.png')); sheet.paste(cell.convert('RGB'), ((i % 5) * OUT, (i // 5) * OUT))
    sheet.save('tex/sheet-soflens.png')
    data = {}
    for f in sorted(os.listdir('tex/cal')):
        n = f[:-4]; o = f'tex/out/{n}.webp'; Image.open(f'tex/cal/{f}').save(o, 'WEBP', quality=90, method=6, alpha_quality=95)
        data[n] = 'data:image/webp;base64,' + base64.b64encode(open(o, 'rb').read()).decode()
    json.dump(data, open('tex/textures.json', 'w')); print(len(data), 'textures')
