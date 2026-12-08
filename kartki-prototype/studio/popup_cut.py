"""Wycina warstwy kartki pop-up z magentowego tła (studio/templates/popup/*_raw.png -> game/popup/assets/*.png)."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
def cut(src, dst, maxs=900, mode='dist'):
    a = np.asarray(Image.open(src).convert('RGB')).astype(float)
    bgc = np.median(np.concatenate([a[:8].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)]), 0)
    d = np.sqrt(((a - bgc) ** 2).sum(-1))
    alpha = np.clip((d - 45) / 55, 0, 1)
    if mode == 'green':                            # zielone tło (bijatyka): liczy się tylko przewaga zieleni
        gd = a[..., 1] - np.maximum(a[..., 0], a[..., 2])
        alpha = np.clip((40 - gd) / 25, 0, 1)
    if mode == 'mag':                              # tło z gradientem: liczy się „różowość” (R i B wyraźnie nad G)
        mg = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]
        alpha = np.clip((95 - mg) / 45, 0, 1)
    fg = ndimage.binary_fill_holes(ndimage.binary_closing(alpha > .5, iterations=2))
    lab, n = ndimage.label(fg); sz = ndimage.sum(fg, lab, range(1, n + 1))
    keep = ndimage.binary_dilation(np.isin(lab, 1 + np.nonzero(sz > sz.max() * .02)[0]), iterations=2)
    alpha = alpha * keep
    # krawędź: kolor najbliższego „pewnego” piksela w środku (bez różowej obwódki)
    solid = alpha > .99
    core = ndimage.binary_erosion(solid, iterations=4)
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    rim = ~core                                   # pas ~4 px przy krawędzi też dostaje kolor ze środka
    rgb = np.where(rim[..., None], a[iy, ix], a)
    alpha = np.where(solid & ~ndimage.binary_erosion(solid, iterations=1), alpha * .85, alpha)
    # różowy odblask tła na jasnym (śnieg): R i B nie wyżej niż G
    mag = np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1]; lum = rgb.mean(-1)
    spread = rgb.max(-1) - rgb.min(-1)
    fix = (mag > 0) & (lum > 150) & (spread < 45)        # tylko prawie biały śnieg z różowym odblaskiem, nie skóra
    for c in (0, 2): rgb[..., c] = np.where(fix, np.minimum(rgb[..., c], rgb[..., 1] + 6), rgb[..., c])
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)); im = im.crop(im.getbbox())
    im.thumbnail((maxs, maxs), Image.LANCZOS); im.save(dst, optimize=True); return im.size
if __name__ == '__main__':
    for k in sys.argv[1:]:
        print(k, cut(f'studio/templates/popup/{k}_raw.png', f'game/popup/assets/{k}.png', 1400 if k.startswith('drift') else 900))
