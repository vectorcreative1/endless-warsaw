"""Pozy do „Świątecznego pojedynku” arkuszami 2K: 6 póz na jednym obrazku zamiast 6 osobnych (taniej ok. 5×).

  python3 studio/walka_sheet.py <klucz> <RIGHT|LEFT> <nazwa_arkusza>      # np. tomek2k RIGHT tall1

Wzór: postawa <klucz>_idle_raw.png (1 obrazek 1K, jak dotąd). Do modelu idzie postawa + układ 3×2 z sześcioma kopiami postawy,
model przerysowuje każdą kopię w inną pozę. Potem kroimy po komórkach -> <klucz>_<poza>_raw.png (dalej jak zwykle walka_cut.py).
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from walka_gen import POSES, T

SHEETS = {'tall1': ['punch', 'uppercut', 'throw', 'hit', 'block', 'win'],
          'tall2': ['scoop', 'jump', 'walk0', 'walk1', 'walk2', 'walk3'],
          'wide':  ['kick', 'crouch', 'sweep', 'flykick', 'ko', 'kosit']}
W, H, COLS, ROWS = 1600, 900, 3, 2          # układ wzoru 16:9; wynik 2K ma te same proporcje
POS = ['TOP-LEFT', 'TOP-MIDDLE', 'TOP-RIGHT', 'BOTTOM-LEFT', 'BOTTOM-MIDDLE', 'BOTTOM-RIGHT']

def green_mask(im):
    a = np.asarray(im.convert('RGB')).astype(int)
    return (a[..., 1] - np.maximum(a[..., 0], a[..., 2])) < 40

def layout(idle):
    """Sześć kopii postawy na zielonym tle – ta sama wielkość w każdej komórce."""
    m = green_mask(idle); ys, xs = np.nonzero(m)
    fig = idle.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    cw, ch = W // COLS, H // ROWS; s = ch * .78 / fig.height
    fig = fig.resize((int(fig.width * s), int(fig.height * s)), Image.LANCZOS)
    fm = Image.fromarray((green_mask(fig) * 255).astype('uint8'))
    out = Image.new('RGB', (W, H), (0, 255, 0))
    for i in range(COLS * ROWS):
        cx, cy = i % COLS, i // COLS
        out.paste(fig, (cx * cw + (cw - fig.width) // 2, cy * ch + ch - fig.height - int(ch * .08)), fm)
    return out

def split(sheet, names, key, k=1.0):
    """Każda plama postaci trafia do komórki, w której leży jej środek; z komórki robimy osobny „raw” na zielonym tle."""
    m = ndimage.binary_closing(green_mask(sheet), iterations=3)
    lab, n = ndimage.label(m); idx = range(1, n + 1)
    size = ndimage.sum(m, lab, idx); com = ndimage.center_of_mass(m, lab, idx)
    cw, ch = sheet.width / COLS, sheet.height / ROWS; boxes = {i: [] for i in range(len(names))}
    for j, (sz, (y, x)) in enumerate(zip(size, com)):
        if sz < size.max() * .01: continue
        c = min(int(x // cw), COLS - 1) + COLS * min(int(y // ch), ROWS - 1)
        if c < len(names): boxes[c].append(j + 1)
    for c, name in enumerate(names):
        if not boxes[c]: print(f'   {name}: PUSTA KOMÓRKA'); continue
        part = np.isin(lab, boxes[c]); ys, xs = np.nonzero(part); pad = 30
        x0, y0, x1, y1 = max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, sheet.width), min(ys.max() + pad, sheet.height)
        a = np.asarray(sheet.convert('RGB')).copy(); a[~ndimage.binary_dilation(part, iterations=4)] = (0, 255, 0)   # sąsiedzi znikają
        c = Image.fromarray(a).crop((x0, y0, x1, y1))
        c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)   # do skali postawy: pomiar głowy i reszta jak przy 1K
        c.save(T / f'{key}_{name}_raw.png'); print(f'   {name}: {c.width}×{c.height}')

def make_sheet(key, face, sheet_name, res='2K'):
    names = SHEETS[sheet_name]; back = 'LEFT' if face == 'RIGHT' else 'RIGHT'
    idle = Image.open(T / f'{key}_idle_raw.png').convert('RGB'); lay = layout(idle)
    lay.save(T / f'{key}_{sheet_name}_layout.png')
    cells = ' '.join(f'{POS[i]}: {POSES[n][1].replace("{F}", face).replace("{B}", back)}.' for i, n in enumerate(names))
    P = ('Image 1 shows our character in a fighting stance, facing ' + face + '. Image 2 is a layout sheet: a grid of 3 columns and 2 rows with '
         'SIX copies of the same character. Redraw the sheet keeping exactly the same grid, keep every figure inside its own cell, '
         'with clear green space between the figures (no figure touches or overlaps another). Every figure is the SAME character as in image 1 '
         '(same face, hair, glasses or no glasses exactly as in image 1, same clothes – identical, same lighting), seen exactly from the SIDE, '
         'FACING ' + face + ', the SAME SIZE (same head size) as the copies in image 2, whole figure visible, nothing cropped. '
         'Each cell shows a different pose: ' + cells + ' No text on the clothes except the name knitted on the sweater if image 1 has one. '
         'No labels, no numbers, no grid lines, no borders. Same modern Disney / Pixar 3D render style. ' + mc.BG)
    out = mc.magnific_image(P, [(idle, 'image/png', 'Image 1: the character'), (lay, 'image/png', 'Image 2: the layout sheet')],
                            aspect='16:9', res=res)
    out.save(T / f'{key}_{sheet_name}_sheet.png'); print(f'{key}: arkusz {sheet_name} {out.size}')
    ys = np.nonzero(green_mask(idle).any(1))[0]                  # wysokość postaci w postawie vs w komórce wzoru
    split(out, names, key, (ys.max() - ys.min()) / (H / ROWS * .78 * out.width / W))

def resplit(key, sheet_name):
    idle = Image.open(T / f'{key}_idle_raw.png').convert('RGB'); out = Image.open(T / f'{key}_{sheet_name}_sheet.png').convert('RGB')
    ys = np.nonzero(green_mask(idle).any(1))[0]
    split(out, SHEETS[sheet_name], key, (ys.max() - ys.min()) / (H / ROWS * .78 * out.width / W))

if __name__ == '__main__':
    make_sheet(sys.argv[1], sys.argv[2].upper(), sys.argv[3], *(sys.argv[4:5] or []))
