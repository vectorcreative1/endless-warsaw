"""Sprajty do bijatyki: wycięcie zielonego tła, wspólna skala, kotwica (środek tułowia, stopy) -> game/walka/assets/."""
import json, sys
import numpy as np
from PIL import Image
sys.path.insert(0, 'studio')
from popup_cut import cut
from walka_scale import scale as measure, head_scale   # skala pozy względem postawy: po głowie, a gdy się nie da – po tułowiu
MIN_INL = 25                                      # tyle zgodnych punktów = pomiar pewny
T = 'studio/templates/walka/'; A = 'game/walka/assets/'
H = 330                                                         # wysokość postawy w grze (px, ekran 1280×720)
REL = {'win': 1.1, 'flykick': .78, 'block': 1.0, 'kosit': .62, 'scoop': .84, 'jump': .93, 'idle': 1, 'punch': 1, 'throw': 1, 'hit': 1.02, 'kick': 1.0, 'crouch': .76, 'uppercut': 1.22, 'sweep': .66}
KO_W = {'wladimir': .95, 'zenia': 1.0}                          # długość leżącego (× wzrost); krępa sylwetka wygląda na leżąco za duża
FIX = {('franek', 'scoop'): .94}                  # korekta „na oko”: pomiar się zgadza, ale pochylenie do widza wygląda na większe
SAME = ('hit', 'scoop', 'throw', 'punch', 'block', 'win', 'jump', 'uppercut', 'walk0', 'walk1', 'walk2', 'walk3')   # ten sam format (3:4) co postawa
def auto_scale(k, p):
    """Automatyczna kontrola wielkości: ile razy postać w pozie jest większa niż w postawie.
    1) po głowie (sztywna – najpewniejsze), 2) po tułowiu, gdy dużo punktów, 3) po tułowiu słabiej – tylko dla póz w tym samym formacie."""
    idle, pose = T + f'{k}_idle_raw.png', T + f'{k}_{p}_raw.png'
    hk, hn = head_scale(idle, pose)
    if hk and hn >= 7 and .65 < hk < 1.5: return hk, f'głowa x{hk:.3f} ({hn} pkt)'
    bk, bn = measure(idle, pose)
    if bk and bn >= MIN_INL: return bk, f'tułów x{bk:.3f} ({bn} pkt)'
    if bk and bn >= 15 and p in SAME and .8 < bk < 1.25: return bk, f'tułów, słabiej x{bk:.3f} ({bn} pkt)'
    return None, f'BRAK POMIARU (głowa {hn}, tułów {bn} pkt)'

FLIP = set()                                                     # wszystko generowane od razu w dobrą stronę
FLIPW = set()                                     # wygenerowane w złą stronę
import os
meta = json.load(open(A + 'sprites.json')) if os.path.exists(A + 'sprites.json') else {}
report = []
def feet(im, low=False):
    """Gdzie postać dotyka ziemi (dolne 7% wysokości) – pod tym rysujemy cień."""
    al = np.asarray(im)[..., 3] > 80; band = al[int(al.shape[0] * (.6 if low else .93)):]           # leżący / siedzący: dotyka ziemi całym ciałem
    xs = np.nonzero(band.any(0))[0]
    return {'fx0': int(xs.min()), 'fx1': int(xs.max())} if len(xs) else {}
for k in (sys.argv[1:] or ['tomek', 'franek', 'marta', 'kasia', 'zenia', 'wladimir']):
    meta[k] = {}
    for p in ['idle', 'punch', 'kick', 'crouch', 'uppercut', 'sweep', 'throw', 'hit', 'ko', 'jump', 'scoop', 'kosit', 'flykick', 'block', 'win']:
        out = A + f'{k}_{p}.png'
        cut(T + f'{k}_{p}_raw.png', out, 1400, 'green')
        im = Image.open(out).convert('RGBA')
        a = np.asarray(im)[..., :3].astype(float); al = np.asarray(im)[..., 3]
        # zielona poświata na krawędziach -> zielony nie wyżej niż czerwony/niebieski
        g = np.minimum(a[..., 1], np.maximum(a[..., 0], a[..., 2]) + 12); a[..., 1] = g   # zielony odblask także w środku (dłonie, krawędzie)
        im = Image.fromarray(np.dstack([a, al]).astype(np.uint8))
        if (k, p) in FLIP: im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if p == 'idle': s = s0 = H / im.height; how = 'postawa'
        else:
            kk, how = auto_scale(k, p)
            if kk: s = s0 / kk
            elif p in SAME: s = s0; how += ' -> jak postawa'               # ten sam format co postawa: pewne pomiary dają ~1.0
            elif p == 'ko': s = H * KO_W.get(k, 1.12) / im.width; how += ' -> reguła'   # leżący: długość ≈ wzrost
            else: s = H * REL[p] / im.height; how += ' -> reguła'
        if (k, p) in FIX: s *= FIX[(k, p)]; how += f' · korekta x{FIX[(k, p)]}'
        report.append(f'{k:7} {p:9} skala {s / s0:5.3f} × postawy   {how}')
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        al = np.asarray(im)[..., 3] > 60
        ys, xs = np.nonzero(al)
        top, bot = ys.min(), ys.max()
        band = al[top + int((bot - top) * .12): top + int((bot - top) * .45)]       # tułów: środek masy pasa pod głową
        cols = band.sum(0); ax = int((cols * np.arange(len(cols))).sum() / max(1, cols.sum())) if p != 'ko' else im.width // 2
        im.save(out, optimize=True)
        meta[k][p] = dict({'w': im.width, 'h': im.height, 'ax': ax}, **feet(im, p in ('ko', 'kosit', 'sweep')))
    # chód: arkusz z 4 klatkami -> osobne klatki, wspólna skala (średnia wysokość = postawa)
    from scipy import ndimage
    import os
    if os.path.exists(T + f'{k}_walk0_raw.png'):                  # osobne klatki chodu
        frames = []
        for j in range(4):
            cut(T + f'{k}_walk{j}_raw.png', f'/tmp/w{j}.png', 1400, 'green'); frames.append(Image.open(f'/tmp/w{j}.png').convert('RGBA'))
    else:
        frames = None
    if frames is None:
     cut(T + f'{k}_walksheet_raw.png', '/tmp/walksheet.png', 2400, 'dist')
     sh = Image.open('/tmp/walksheet.png').convert('RGBA'); al = np.asarray(sh)[..., 3] > 60
     lab, n = ndimage.label(ndimage.binary_dilation(al, iterations=3)); sz = ndimage.sum(al, lab, range(1, n + 1))
     big = sorted(np.argsort(sz)[::-1][:4] + 1, key=lambda i: ndimage.find_objects(lab)[i - 1][1].start)
     frames = []
     for i in big:
         sl = ndimage.find_objects(lab)[i - 1]; fr = sh.crop((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop))
         m = (lab[sl] == i); a2 = np.asarray(fr).copy(); a2[..., 3] = np.where(m, a2[..., 3], 0); frames.append(Image.fromarray(a2))
     if k == 'franek': frames = frames[::-1]                     # idzie w lewo – kolejność kroków od prawej
    sw = H / np.mean([f.height for f in frames])
    for j, fr in enumerate(frames):
        kk, how = auto_scale(k, f'walk{j}') if os.path.exists(T + f'{k}_walk{j}_raw.png') else (None, 'arkusz')
        s = s0 / kk if kk else sw
        report.append(f'{k:7} walk{j}     skala {s / s0:5.3f} × postawy   {how}')
        fr = fr.resize((round(fr.width * s), round(fr.height * s)), Image.LANCZOS)
        if (k, j) in FLIPW: fr = fr.transpose(Image.FLIP_LEFT_RIGHT)    # klatka patrząca w złą stronę
        fa = np.asarray(fr).astype(float); fa[..., 1] = np.minimum(fa[..., 1], np.maximum(fa[..., 0], fa[..., 2]) + 12); fr = Image.fromarray(fa.astype(np.uint8))
        a3 = np.asarray(fr)[..., 3] > 60; ys, xs = np.nonzero(a3); top, bot = ys.min(), ys.max()
        band = a3[top + int((bot - top) * .12): top + int((bot - top) * .45)]; cols = band.sum(0)
        ax = int((cols * np.arange(len(cols))).sum() / max(1, cols.sum()))
        fr.save(A + f'{k}_walk{j}.png', optimize=True); meta[k][f'walk{j}'] = dict({'w': fr.width, 'h': fr.height, 'ax': ax}, **feet(fr))
import time
# drugi krok kontroli: gotowe obrazki z gry jeszcze raz porównane z postawą (po głowie)
import tempfile
def _on_green(path, d):
    im = Image.open(path).convert('RGBA'); im = im.resize((im.width * 3, im.height * 3), Image.LANCZOS)
    bg = Image.new('RGB', (im.width + 80, im.height + 80), (0, 200, 0)); bg.paste(im, (40, 40), im)
    out = os.path.join(d, os.path.basename(path)); bg.save(out); return out
with tempfile.TemporaryDirectory() as d:
    for k in (sys.argv[1:] or ['tomek', 'franek', 'marta', 'kasia', 'zenia', 'wladimir']):
        fi = _on_green(A + f'{k}_idle.png', d)
        for p in meta[k]:
            if p == 'idle': continue
            hk, hn = head_scale(fi, _on_green(A + f'{k}_{p}.png', d))
            want = FIX.get((k, p), 1)
            if hk and hn >= 9 and abs(hk / want - 1) > .04 and .8 < hk / want < 1.25:     # sama poprawia: skaluje gotowy obrazek do wielkości postawy
                c = want / hk; im = Image.open(A + f'{k}_{p}.png'); im = im.resize((round(im.width * c), round(im.height * c)), Image.LANCZOS); im.save(A + f'{k}_{p}.png', optimize=True)
                m = meta[k][p]; meta[k][p] = dict(m, w=im.width, h=im.height, **{q: round(m[q] * c) for q in ('ax', 'fx0', 'fx1') if q in m})
                report.append(f'POPRAWIONE {k} {p}: głowa była x{hk:.3f} postawy ({hn} pkt) -> przeskalowane x{c:.3f}')
print('\n'.join(report))
bad = [r for r in report if 'BRAK POMIARU' in r]
print(f'\nKONTROLA WIELKOŚCI: {len(report) - len(bad)} póz zmierzonych automatycznie, {len(bad)} bez pomiaru (reguła)')
meta['v'] = int(time.time())                                    # wersja – przeglądarka pobierze nowe obrazki
open(A + 'sprites.json', 'w').write(json.dumps(meta))
