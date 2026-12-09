"""Transforme chaque lentille découpée du nuancier Alcon en texture RGBA 256×256 :
zone imprimée seule (centre et bord transparents), reflet du visuel retiré."""
import numpy as np
from PIL import Image
NAMES = ['blue','brilliant-blue','true-sapphire','amethyst','brown','honey','pure-hazel','gray','green','gemstone-green','turquoise','sterling-gray']
OUT = 256; RO = 122.0                      # rayon externe de l'impression dans la texture

def polar_grid(n, c):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    dx, dy = x - c, y - c
    return np.hypot(dx, dy), np.arctan2(dy, dx)

def process(name):
    rgb = np.asarray(Image.open(f'tex/raw-aoc-{name}.png').convert('RGB')).astype(np.float32)
    n = min(rgb.shape[0], rgb.shape[1])
    y0 = (rgb.shape[0] - n) // 2; x0 = (rgb.shape[1] - n) // 2; rgb = rgb[y0:y0 + n, x0:x0 + n]
    c = (n - 1) / 2.0
    r, th = polar_grid(n, c)
    clear = np.median(rgb[r < 0.12 * n].reshape(-1, 3), axis=0)          # couleur de la zone optique, au centre
    d = np.linalg.norm(rgb - clear, axis=2)
    # profil radial médian de l'écart à la couleur « claire » → rayons interne et externe de l'impression
    rr = np.arange(0, n // 2)
    prof = np.array([np.median(d[(r >= k) & (r < k + 1)]) for k in rr])
    peak = prof[int(0.25 * n):int(0.42 * n)].max()
    inside = np.where(prof > 0.5 * peak)[0]
    r_in, r_out = inside.min(), inside.max() + 1
    ring = (r > r_in + 3) & (r < r_out - 2)
    ref = np.percentile(d[ring], 60)
    a = np.clip(d / (0.62 * ref), 0, 1)
    # reflet blanc du visuel (en haut à gauche) : là où la moitié gauche est nettement plus claire que son miroir droit,
    # on reprend le côté droit, qui reçoit le même éclairage sans le reflet.
    lum = rgb.mean(axis=2); mir = rgb[:, ::-1]; mir_a = a[:, ::-1]
    xs = np.arange(n)[None, :].repeat(n, 0)
    glint = (r > r_in - 2) & (r < r_out + 3) & (xs < c) & ((lum - mir.mean(axis=2)) > 14)
    F = __import__('PIL.ImageFilter', fromlist=['x'])
    g = Image.fromarray((glint * 255).astype(np.uint8)).filter(F.MedianFilter(3)).filter(F.MaxFilter(9)).filter(F.GaussianBlur(2.5))
    glint_soft = np.clip(np.asarray(g).astype(np.float32) / 255 * 1.6, 0, 1)
    rgb = rgb * (1 - glint_soft[..., None]) + mir * glint_soft[..., None]
    a = a * (1 - glint_soft) + mir_a * glint_soft
    # fondu interne : sur les photos Alcon de la lentille portée, l'iris naturel transparaît largement près de la zone optique,
    # et l'impression ne devient dense que vers les deux tiers du rayon. On reproduit ce dégradé.
    t = np.clip((r - r_in) / (0.3 * (r_out - r_in)), 0, 1)
    a = a * (0.5 + 0.5 * t * t * (3 - 2 * t))
    # bord externe : coupe douce au-delà de l'impression ; centre : rien en deçà du rayon interne
    a *= np.clip((r_out + 0.5 - r) / 2.5, 0, 1) * np.clip((r - (r_in - 2.5)) / 2.5, 0, 1)
    # couleur du pigment seul (on retire la part de blanc vue à travers)
    aa = np.clip(a, 0.15, 1)[..., None]
    pig = np.clip((rgb - (1 - aa) * clear) / aa, 0, 255)
    rgba = np.dstack([pig, a * 255]).astype(np.uint8)
    # recadrage : rayon externe de l'impression → RO
    scale = RO / r_out; size = int(round(n * scale))
    im = Image.fromarray(rgba, 'RGBA').resize((size, size), Image.LANCZOS)
    out = Image.new('RGBA', (OUT, OUT), (0, 0, 0, 0))
    off = int(round(OUT / 2 - (c + 0.5) * scale))
    out.alpha_composite(im, (off, off)) if off >= 0 else out.alpha_composite(im.crop((-off, -off, -off + OUT, -off + OUT)))
    out.save(f'tex/alcon-{name}.png')
    return r_in, r_out, r_in / r_out

if __name__ == '__main__':
    for name in NAMES: print(name, process(name))
    for bg, tag in (((58, 36, 22), 'brun'), ((96, 110, 122), 'gris-bleu'), ((255, 255, 255), 'blanc')):
        sheet = Image.new('RGB', (OUT * 6, OUT * 2), bg)
        for i, name in enumerate(NAMES):
            t = Image.open(f'tex/alcon-{name}.png'); cell = Image.new('RGBA', (OUT, OUT), bg + (255,)); cell.alpha_composite(t)
            sheet.paste(cell.convert('RGB'), ((i % 6) * OUT, (i // 6) * OUT))
        sheet.save(f'tex/sheet-{tag}.png')
