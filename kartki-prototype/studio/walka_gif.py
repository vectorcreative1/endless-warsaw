"""Podgląd chodu z arkusza szablonu: 4 klatki z dołu po lewej, w kolejności 1-4-3-2, wycięte jak w grze.

  python3 studio/walka_gif.py <klucz>  ->  templates/walka/sredni_m/<klucz>_chod.gif
"""
import sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
from popup_cut import cut
T = Path(__file__).resolve().parent / 'templates' / 'walka'
ORDER = [0, 3, 2, 1]

def gif(key, src=None):
    sh = Image.open(src or T / f'{key}_narrow_raw.png').convert('RGB'); cw, ch = sh.width // 6, sh.height // 2
    d = tempfile.mkdtemp(); fr = []
    for c in ORDER:
        sh.crop((c * cw, ch, (c + 1) * cw, 2 * ch)).save(f'{d}/r.png'); cut(f'{d}/r.png', f'{d}/c.png', 99999, 'green')
        im = Image.open(f'{d}/c.png').convert('RGBA'); al = np.asarray(im)[..., 3] > 80; ys, xs = np.nonzero(al)
        band = al[ys.min():ys.min() + (ys.max() - ys.min()) // 2]; fr.append((im, ys.max(), int(np.nonzero(band.any(0))[0].mean())))
    s, out = .55, []
    for im, foot, cx in fr:
        im2 = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS); bg = Image.new('RGBA', (420, 480), (40, 52, 110, 255))
        bg.alpha_composite(im2, (210 - int(cx * s), 450 - int(foot * s))); out.append(bg.convert('RGB'))
    p = T / 'sredni_m' / f'{key}_chod.gif'; out[0].save(p, save_all=True, append_images=out[1:], duration=160, loop=0); return p

if __name__ == '__main__':
    for k in sys.argv[1:]: print(gif(k))
