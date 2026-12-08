"""Tło siatkówki rozdzielone na warstwy: czyste niebo / chmury (płyną) / przód (choinki, latarnia, morze, plaża).
  python3 studio/siatka_layers.py game/siatka/assets/bg.jpg ''      ->  sky.jpg, clouds.webp, front.webp
  python3 studio/siatka_layers.py game/siatka/assets/bg2d.jpg 2d    ->  sky2d.jpg, clouds2d.webp, front2d.webp  """
import sys, numpy as np
from PIL import Image
from scipy import ndimage
src, sfx = sys.argv[1], sys.argv[2]
a = np.asarray(Image.open(src).convert('RGB')).astype(float); H, W = a.shape[:2]
R, G, B = a[..., 0], a[..., 1], a[..., 2]; L = a.mean(-1)
# horyzont morza: pierwszy wiersz od góry, w którym środek obrazu robi się niebieskawy
mid = a[:, W // 3:2 * W // 3].mean(1); hz = int(next(y for y in range(H // 3, H) if mid[y, 2] > mid[y, 0] - 15))
warm = (R - B > 35) & (np.arange(H)[:, None] < hz)                       # niebo i chmury są ciepłe; choinki i śnieg na nich – nie
warm = ndimage.binary_opening(warm, iterations=1)
# gładkie niebo: mocne rozmycie samego nieba (z pominięciem chmur – jaśniejszych niż otoczenie)
w = warm.astype(float)
blur = lambda x, s: ndimage.gaussian_filter(x, s)
base = np.stack([blur(a[..., c] * w, 40) for c in range(3)], -1) / np.maximum(blur(w, 40), 1e-3)[..., None]
diff = np.sqrt(((a - base) ** 2).sum(-1))                               # chmura = wyraźnie inny kolor niż gładkie niebo
cloud = warm & (diff > 14)
cloud = ndimage.binary_fill_holes(ndimage.binary_closing(cloud, iterations=3))
lab, n = ndimage.label(cloud); sz = ndimage.sum(cloud, lab, range(1, n + 1)); keep = [i + 1 for i, sl in enumerate(ndimage.find_objects(lab)) if sz[i] > 400 and sl[0].stop < hz - 60 and (sl[1].stop - sl[1].start) < W * .35]
cloud = np.isin(lab, keep)                                               # bez plamek, bez poświaty przy horyzoncie i choinkach
cl = ndimage.gaussian_filter(cloud.astype(float), 1.5) * warm
for _ in range(1):                                                       # niebo bez chmur: jeszcze raz, już bez nich
    w2 = (warm & ~cloud).astype(float)
    base = np.stack([blur(a[..., c] * w2, 30) for c in range(3)], -1) / np.maximum(blur(w2, 30), 1e-3)[..., None]
sky = a.copy(); m = warm[..., None]; sky = np.where(m, base, a)
fg = (~warm).astype(float); fg[hz - 2:] = 1
fg = ndimage.gaussian_filter(fg, .8)
out = lambda n: f'game/siatka/assets/{n}{sfx}'
Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8)).save(out('sky') + '.jpg', quality=88)
Image.fromarray(np.dstack([a, cl * 255]).astype(np.uint8)).crop((0, 0, W, hz)).save(out('clouds') + '.webp', quality=88, method=6)
Image.fromarray(np.dstack([a, fg * 255]).astype(np.uint8)).save(out('front') + '.webp', quality=88, method=6)
print('horyzont', hz, 'chmury px', int(cloud.sum()))
