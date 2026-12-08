"""Zawodnik z dwóch arkuszy szablonu (wąski 12 póz + szeroki: 7 póz i 3 portrety) -> sprajty gry.

  python3 studio/walka_sheetcut.py <plik_klucz_wąski> <plik_klucz_szeroki> <klucz_w_grze> <RIGHT|LEFT> <Imię> <id_postaci>

Wszystkie pozy z jednego szablonu mają tę samą skalę -> jedna skala dla wszystkich (bez mierzenia głowy).
Szablon patrzy w prawo. Zawodnika z prawej strony (LEFT) generujemy na odbitym arkuszu (walka_tpl.py swap ... LEFT), żeby napis
na swetrze był czytelny: tu odbijamy arkusz z powrotem do układu szablonu, a gotowe sprajty – jeszcze raz w lewo.
Chód: komórki 1-4 w kolejności 1-4-3-2.
"""
import json, sys, tempfile, time
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut
import walka_make
T = mc.ROOT / 'studio' / 'templates' / 'walka'; A = mc.GAME / 'walka' / 'assets'
NARROW = ['idle', 'block', 'win', 'uppercut', 'jump', 'hit', 'walk0', 'walk3', 'walk2', 'walk1', 'scoop', 'crouch']   # komórki 7-10 = chód 1-4-3-2
H = 330                                            # postawa w grze
KO_LAYOUT = 0.925                                  # leżący był w układzie zmniejszony, żeby zmieścił się w komórce

def gmask(a): return (a[..., 1].astype(int) - np.maximum(a[..., 0], a[..., 2]).astype(int)) < 40

def blobs(sheet):
    a = np.asarray(sheet); m = ndimage.binary_opening(gmask(a), iterations=2)
    lab, n = ndimage.label(ndimage.binary_dilation(m, iterations=6)); sz = ndimage.sum(m, lab, range(1, n + 1))
    return lab, [i + 1 for i, s in enumerate(sz) if s > 3000]

def piece(sheet, lab, ids, pad=24):
    """Jedna postać: tylko jej plama, reszta arkusza -> zieleń."""
    a = np.asarray(sheet).copy(); keep = ndimage.binary_dilation(np.isin(lab, ids), iterations=3); a[~keep] = (0, 255, 0)
    ys, xs = np.nonzero(np.isin(lab, ids))
    return Image.fromarray(a).crop((max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, a.shape[1]), min(ys.max() + pad, a.shape[0])))

def rgba(im, d, name):
    src, dst = f'{d}/{name}_r.png', f'{d}/{name}.png'; im.save(src); cut(src, dst, 99999, 'green')
    o = Image.open(dst).convert('RGBA'); a = np.asarray(o).astype(float)
    a[..., 1] = np.minimum(a[..., 1], np.maximum(a[..., 0], a[..., 2]) + 12)          # zielona poświata na krawędziach
    o = Image.fromarray(a.astype(np.uint8)); bb = o.getbbox(); return o.crop(bb)

def feet(im, low=False):
    al = np.asarray(im)[..., 3] > 80; band = al[int(al.shape[0] * (.6 if low else .93)):]
    xs = np.nonzero(band.any(0))[0]
    return {'fx0': int(xs.min()), 'fx1': int(xs.max())} if len(xs) else {}

def anchor(im, p):
    al = np.asarray(im)[..., 3] > 60; ys, xs = np.nonzero(al); top, bot = ys.min(), ys.max()
    band = al[top + int((bot - top) * .12): top + int((bot - top) * .45)]; cols = band.sum(0)
    return im.width // 2 if p == 'ko' else int((cols * np.arange(len(cols))).sum() / max(1, cols.sum()))

def build(nkey, wkey, key, face, name, card):
    d = tempfile.mkdtemp(); poses = {}
    ns = Image.open(T / f'{nkey}_narrow_raw.png').convert('RGB'); cw, ch = ns.width // 6, ns.height // 2
    if face == 'LEFT': ns = ns.transpose(Image.FLIP_LEFT_RIGHT)
    lab, ids = blobs(ns)
    for i, p in enumerate(NARROW):
        box = (i % 6 * cw, i // 6 * ch, (i % 6 + 1) * cw, (i // 6 + 1) * ch)
        cell = lab[box[1]:box[3], box[0]:box[2]]; mine = [j for j in ids if (cell == j).sum() > 2000]
        poses[p] = rgba(piece(ns, lab, mine), d, p)
    ws = Image.open(T / f'{wkey}_wide_raw.png').convert('RGB')
    if face == 'LEFT': ws = ws.transpose(Image.FLIP_LEFT_RIGHT)
    lab, ids = blobs(ws)
    ref = json.load(open(T / 'tpl_wide_work.json'))
    cent = {j: ndimage.center_of_mass(lab == j)[::-1] for j in ids}
    for p, r in ref.items():
        j = min(ids, key=lambda j: (cent[j][0] - r['c'][0]) ** 2 + (cent[j][1] - r['c'][1]) ** 2)
        poses[p] = rgba(piece(ws, lab, [j]), d, p)
    s0 = H / poses['idle'].height; meta = {}
    for p, im in poses.items():
        if p.endswith('_p'): continue
        s = s0 / (KO_LAYOUT if p == 'ko' else 1)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        ax = anchor(im, p); f = feet(im, p in ('ko', 'kosit', 'sweep'))
        if face == 'LEFT':
            im = im.transpose(Image.FLIP_LEFT_RIGHT); ax = im.width - ax
            if f: f = {'fx0': im.width - 1 - f['fx1'], 'fx1': im.width - 1 - f['fx0']}
        im.save(A / f'{key}_{p}.png', optimize=True); meta[p] = dict({'w': im.width, 'h': im.height, 'ax': ax}, **f)
    for p, out in (('vs_p', 'vs'), ('win_p', 'winp'), ('lose_p', 'losep')):     # portrety: VS do gry, wygrana/przegrana na później
        im = poses[p]; k = 900 / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        if face == 'LEFT': im = im.transpose(Image.FLIP_LEFT_RIGHT)
        im.save(A / f'{key}_{out}.png', optimize=True)
    sj = A / 'sprites.json'; allm = json.loads(sj.read_text()); allm[key] = meta; allm['v'] = int(time.time()); sj.write_text(json.dumps(allm))
    reg = walka_make.registry(); reg[key] = {'name': name, 'card': card, 'face': face, 'hero': card}; walka_make.save_registry(reg)
    print(key, 'gotowy:', ', '.join(f'{p} {m["w"]}×{m["h"]}' for p, m in meta.items()))

if __name__ == '__main__':
    build(*sys.argv[1:7])
