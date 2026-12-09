"""Textures SofLens Natural Colors : profil de couleur mesuré sur les visuels Bausch + Lomb (œil porté), teinte par teinte.
Il n'existe pas d'image de la lentille à plat : la trame est donc recalculée, seules les couleurs viennent des visuels."""
import numpy as np
from PIL import Image, ImageFilter
SRC = {'amazon': 'amazon', 'aquamarine': 'aquamarine', 'dark-hazel': 'dark-hazel', 'emerald': 'emerald', 'india': 'india',
       'indigo': 'indigo', 'jade': 'jade', 'topaz': 'topaz', 'pacific': 'x93', 'platinum': 'y91'}
OUT = 256; RO = 122.0; Z = 4

def measure(name, path=None, zc=(0.5, 0.5)):
    im = Image.open(path or f'dl/sl/cl/{SRC[name]}.jpg').convert('RGB')
    big = np.asarray(im.resize((im.width * Z, im.height * Z), Image.BICUBIC)).astype(np.float32)
    h, w = big.shape[:2]; lum = big.mean(axis=2)
    y, x = np.mgrid[0:h, 0:w]
    # pupille : la tache la plus sombre, cherchée dans la zone centrale de l'image
    zone = (np.abs(x - w * zc[0]) < w * 0.3) & (np.abs(y - h * zc[1]) < h * 0.3)
    sm = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3 * Z))).astype(np.float32)
    sm[~zone] = 255
    cy, cx = np.unravel_index(np.argmin(sm), sm.shape)
    dark = zone & (lum < np.percentile(lum[zone], 6)) & (np.hypot(x - cx, y - cy) < w * 0.12)
    cy, cx = y[dark].mean(), x[dark].mean()
    r = np.hypot(x - cx, y - cy); th = np.degrees(np.arctan2(y - cy, x - cx))
    side = ((np.abs(th) < 25) | (np.abs(th) > 155))                      # à gauche et à droite : ni paupière ni cils
    low = (th > 15) & (th < 165)                                          # demi-iris du bas
    rr = np.arange(2, int(w * 0.28))
    prof = np.array([np.median(lum[side & (r >= k) & (r < k + 1)]) for k in rr])
    grad = np.gradient(np.convolve(prof, np.ones(5) / 5, mode='same'))
    start = int(w * 0.07)                                                 # au-delà de la pupille
    R = rr[start + np.argmax(grad[start:])]                               # bord de l'iris : plus forte montée vers le blanc
    cols = []
    for k in np.linspace(0.36, 0.90, 17):
        m = (side | low) & (r >= (k - 0.03) * R) & (r < (k + 0.03) * R)
        px = big[m]; l = px.mean(axis=1)
        if len(px) < 8: cols.append(cols[-1] if cols else np.zeros(3)); continue
        keep = (l >= np.percentile(l, 20)) & (l <= np.percentile(l, 85))  # sans reflet ni cil
        cols.append(px[keep].mean(axis=0))
    return np.array(cols), R / Z, (cx / Z, cy / Z)

GAIN = 1.0

def texture(name, cols):
    cols = np.clip(cols * GAIN, 0, 255)
    rng = np.random.default_rng(11)
    y, x = np.mgrid[0:OUT, 0:OUT].astype(np.float32); c = OUT / 2 - 0.5
    r = np.hypot(x - c, y - c) / RO; th = np.arctan2(y - c, x - c)
    ks = np.linspace(0.36, 0.90, len(cols))
    rgb = np.stack([np.interp(r, ks, cols[:, i]) for i in range(3)], axis=2)
    # trame : stries radiales fines, comme l'impression de la lentille
    n_ang = 720; streak = rng.normal(0, 1, n_ang); streak = np.convolve(np.r_[streak, streak], np.ones(3) / 3, mode='same')[:n_ang]
    coarse = np.interp(np.arange(n_ang), np.arange(0, n_ang + 1, 20), np.r_[rng.normal(0, 1, n_ang // 20), 0]); coarse[-20:] = np.linspace(coarse[-20], coarse[0], 20)
    idx = ((th + np.pi) / (2 * np.pi) * n_ang).astype(int) % n_ang
    mod = 1 + 0.10 * streak[idx] + 0.07 * coarse[idx]
    rgb = np.clip(rgb * mod[..., None], 0, 255)
    # zone optique dégagée, bord interne irrégulier, bord externe doux
    jag = 0.44 + 0.035 * coarse[idx] + 0.02 * streak[idx]
    a = np.clip((r - jag) / 0.07, 0, 1) * np.clip((1.0 - r) / 0.035, 0, 1) * 0.93
    Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), 'RGBA').save(f'tex/soflens-{name}.png')

if __name__ == '__main__':
    hexa = lambda c: '#%02x%02x%02x' % tuple(int(round(v)) for v in c)
    # étalonnage : pour quatre teintes Alcon, rapport entre la couleur du nuancier à plat et la même teinte portée
    pairs = [('blue', 'Blue-colorblends-frl'), ('green', 'greencolorblends'), ('gray', 'Gray-colorblends'), ('honey', 'honeycolorblends'), ('turquoise', 'turquoiseblendss' if False else 'turquoisecolorblendss')]
    ratios = []
    for tex, worn in pairs:
        t = np.asarray(Image.open(f'tex/alcon-{tex}.png')).astype(np.float32); m = t[..., 3] > 200
        flat = t[..., :3][m].mean()
        cols, R, ctr = measure(None, f'dl/flc/{worn}.png', (0.5, 0.78))
        on_eye = cols[6:14].mean(); ratios.append(flat / on_eye); print(f'  étalonnage {tex:10s} à plat {flat:5.1f} porté {on_eye:5.1f} rapport {flat / on_eye:.2f} (iris {R:.0f}px)')
    GAIN = float(np.clip(np.median(ratios), 1.0, 1.8)); print('gain retenu', round(GAIN, 2))
    for name in SRC:
        cols, R, ctr = measure(name); texture(name, cols)
        print(f'{name:11s} rayon iris {R:5.1f}px centre ({ctr[0]:.0f},{ctr[1]:.0f}) intérieur {hexa(cols[3])} milieu {hexa(cols[9])} bord {hexa(cols[15])}')
    names = list(SRC)
    for bg, tag in (((58, 36, 22), 'brun'), ((255, 255, 255), 'blanc')):
        sheet = Image.new('RGB', (OUT * 5, OUT * 2), bg)
        for i, n in enumerate(names):
            cell = Image.new('RGBA', (OUT, OUT), bg + (255,)); cell.alpha_composite(Image.open(f'tex/soflens-{n}.png'))
            sheet.paste(cell.convert('RGB'), ((i % 5) * OUT, (i // 5) * OUT))
        sheet.save(f'tex/sheet-soflens-{tag}.png')
