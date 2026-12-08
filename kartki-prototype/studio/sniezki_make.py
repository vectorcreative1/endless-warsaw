"""Gra „Bitwa na śnieżki”: osoby z profilu wyglądają zza śnieżnych górek, trzeba je trafić śnieżką.

Każda osoba: 2 rysunki na zielonym tle (z postaci wzorcowej master.png):
  peek – górna połowa ciała, wychyla się zza górki i droczy się,
  throw – rzuca śnieżką w nas,
  hit  – ta sama osoba właśnie oberwała śnieżką w twarz (wszystkie trzy na jednym arkuszu – ta sama skala).
Gotowe obrazki osoby są wspólne dla wszystkich gier (game/sniezki/people/<id osoby>_peek.png) – druga gra z tą osobą nic nie kosztuje.

  python3 studio/sniezki_make.py marta-sanki tomek-1fdb      # same rysunki osób (bez karty)
"""
import json, sys, threading, time
from pathlib import Path

from PIL import Image
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut

T = mc.ROOT / 'studio' / 'templates' / 'sniezki'
P = mc.GAME / 'sniezki' / 'people'
H = 300                     # wysokość postaci w pozie „peek” w grze (px, ekran 1280×720); pozostałe pozy w TEJ SAMEJ skali

# Wszystkie pozy jednej osoby rysujemy na JEDNYM arkuszu (obok siebie) – wtedy twarz, ciało i kadr w pasie są identyczne.
POSES = ['peek', 'throw', 'hit']
SHEET = ('Make a CHARACTER SHEET: the SAME character drawn THREE times side by side in one row, in a playful snowball fight, all three seen from '
         'the front, each shown only from the waist up – every figure is cut straight across at the waist by the bottom edge of the image, at '
         'exactly the same height. All three figures EXACTLY the same size and scale, heads at the same height and the same size. '
         'LEFT: the whole upper body fully visible (NOT hidden behind any wall or edge), leaning slightly with a cheeky teasing grin, holding a snowball in one raised hand next to the face, looking at the viewer. '
         'MIDDLE: throwing the snowball straight at the viewer – the throwing arm stretched forward towards the camera, exactly ONE snowball, '
         'just leaving the hand, the other hand empty, determined playful face. '
         'RIGHT: just got hit right in the face by a snowball – white snow splattered on the face and hair, eyes squeezed shut, mouth open in a '
         'funny shout, both hands up in surprise. ')
GAPS = ('Clear empty green gaps between the figures (they must not touch or overlap), and an empty green margin on the left, right and top – '
        'hands, elbows and hair fully inside the image, nothing touching the image edges except the waist at the bottom. '
        'No snow bank, no ground, no text. ')


def prompt():
    return ('Image 1 is our finished 3D character. ' + SHEET + mc.KEEP.replace('image 2', 'image 1') +
            ' Same body proportions and head size as image 1, the face must look exactly like image 1 (same face shape, nose, eyes, ears). '
            'Modern Disney / Pixar 3D render style. ' + GAPS + mc.BG)


def _fg(a):
    return ~((a[..., 1] > 90) & (a[..., 1] - np.maximum(a[..., 0], a[..., 2]) > 50))


def touches_edge(raw):
    """Czy coś dotyka lewego, prawego albo górnego brzegu arkusza (ucięta ręka, łokieć, czubek głowy)."""
    fg = _fg(np.asarray(Image.open(raw).convert('RGB')).astype(int))
    return max(fg[:, :3].mean(), fg[:, -3:].mean(), fg[:3].mean()) > .02


def _segments(alpha, n):
    """Kolumny z postaciami (oddzielone pustym tłem). Drobne kawałki (śnieżka, płatek) doklejamy do najbliższej postaci."""
    col = (alpha > 60).sum(0) > 2
    seg, x = [], 0
    while x < len(col):
        if col[x]:
            x0 = x
            while x < len(col) and col[x]: x += 1
            seg.append([x0, x])
        x += 1
    while len(seg) > n:                                   # najwęższy kawałek łączymy z bliższym sąsiadem
        i = min(range(len(seg)), key=lambda i: seg[i][1] - seg[i][0])
        j = i - 1 if i == len(seg) - 1 or (i > 0 and seg[i][0] - seg[i - 1][1] < seg[i + 1][0] - seg[i][1]) else i + 1
        a, b = sorted((i, j)); seg[a] = [seg[a][0], seg[b][1]]; del seg[b]
    return seg


def split_ok(raw, n):
    if touches_edge(raw): return False
    fg = _fg(np.asarray(Image.open(raw).convert('RGB')).astype(int)).astype(np.uint8) * 255
    seg = _segments(fg, n)
    if not (len(seg) == n and min(b - a for a, b in seg) > fg.shape[1] * .12): return False
    for x0, x1 in seg:                                   # prosta pionowa krawędź = postać ucięta (wychyla się zza niewidocznej ściany)
        m = fg[:, x0:x1] > 0; rows = np.nonzero(m.any(1))[0]
        if not len(rows): return False
        r = rows[len(rows) // 4:]                        # bez czubka głowy
        L = np.array([np.argmax(m[y]) for y in r]); R = np.array([len(m[y]) - 1 - np.argmax(m[y][::-1]) for y in r])
        for e in (L, R):
            v, c = np.unique(e, return_counts=True)
            if c.max() > len(r) * .18: return False
    return True


def draw(prompt_text, refs, raw, n, aspect='21:9', log=print, tries=3):
    """Arkusz na zielonym tle; jeśli coś jest ucięte brzegiem albo postacie się stykają – rysujemy jeszcze raz."""
    for t in range(tries):
        mc.magnific_image(prompt_text, refs, aspect=aspect).save(raw)
        if split_ok(raw, n): return
        log(f'   {raw.name}: postać ucięta albo postacie się stykają – rysuję jeszcze raz')
    log(f'   {raw.name}: nadal niedobry po {tries} próbach')


def split(raw, outs, height, ref=0, log=print):
    """Wycina tło, dzieli arkusz na postacie. Wszystkie w jednej skali (postać nr ref ma wysokość height), dół równo w pasie."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = d + '/c.png'; cut(raw, f, 99999, 'green'); im = Image.open(f).convert('RGBA')
    a = np.asarray(im)
    # pas: równa linia dla wszystkich – najniższy wiersz, w którym WSZYSTKIE postacie mają jeszcze ciało (bez kawałków pod pasem)
    seg = _segments(a[..., 3], len(outs))
    rows = [np.nonzero((a[:, x0:x1, 3] > 60).sum(1) > (x1 - x0) * .08)[0] for x0, x1 in seg]
    bottom = min(int(r.max()) for r in rows) + 1
    parts = []
    for x0, x1 in seg:
        p = im.crop((x0, 0, x1, bottom)); bb = p.getbbox(); parts.append(p.crop((bb[0], bb[1], bb[2], bottom)))
    s = height / parts[ref].height
    meta = {}
    for p, (k, o) in zip(parts, outs.items()):
        q = p.resize((max(1, round(p.width * s)), max(1, round(p.height * s))), Image.LANCZOS); q.save(o, optimize=True)
        meta[k] = [q.width, q.height]
    return meta


def ball_point(path):
    """Gdzie na rysunku „throw” jest śnieżka w ręce (ułamki szerokości/wysokości) – stąd wylatuje rzut."""
    from scipy import ndimage
    a = np.asarray(Image.open(path).convert('RGBA')).astype(int)
    w = (a[..., 3] > 200) & (a[..., :3].min(-1) > 205) & (a[..., :3].max(-1) - a[..., :3].min(-1) < 30)
    lab, n = ndimage.label(w)
    if not n: return [.2, .3]
    sz = ndimage.sum(w, lab, range(1, n + 1)); i = int(np.argmax(sz)) + 1
    y, x = ndimage.center_of_mass(lab == i)
    return [round(x / a.shape[1], 3), round(y / a.shape[0], 3)]


def person(hid, log=print, force=False):
    """Rysunki jednej osoby (jeśli już są – nic nie robi). Zwraca słownik do card.js."""
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    out = {p: P / f'{hid}_{p}.png' for p in POSES}
    meta_f = P / f'{hid}.json'
    raw = T / f'{hid}_sheet_raw.png'
    if force or not meta_f.exists() or not all(f.exists() for f in out.values()):
        if force or not raw.exists() or not split_ok(raw, 3):
            master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
            draw(prompt(), [(master, 'image/png', 'Image 1: the finished character')], raw, 3, log=log)
        split(raw, out, H, log=log)
        meta_f.write_text(json.dumps({'ball': ball_point(out['throw'])}))
        log(f'{hid}: gotowe')
    m = json.loads(meta_f.read_text())
    return {'peek': f'sniezki/people/{hid}_peek.png', 'throw': f'sniezki/people/{hid}_throw.png',
            'hit': f'sniezki/people/{hid}_hit.png', 'ball': m['ball']}


SANTA_SHEET = ('Image 1 shows the art style only (do not copy the person). Make a CHARACTER SHEET in exactly the same modern Disney / Pixar 3D '
               'render style and lighting as image 1: SANTA CLAUS (classic red suit with white fur, big white beard, red hat) drawn TWO times side by '
               'side in one row, in a playful snowball fight game, both seen from the front, each only from the waist up – cut straight across at the '
               'waist by the bottom edge of the image, at exactly the same height, both EXACTLY the same size and scale. '
               'LEFT: he peeks out, proudly holding a big wrapped Christmas present (shiny GOLD paper, wide RED ribbon, big red bow) in both hands in '
               'front of his chest, jolly smile, looking at the viewer. '
               'RIGHT: he has JUST BEEN HIT in the face by a snowball, white snow splattered on his face and beard, eyes squeezed shut, mouth open in a '
               'funny "oh no!", both EMPTY hands thrown up in surprise (he is NOT holding anything). ' + GAPS + mc.BG)
GIFT = ('Image 1 shows the art style only. Draw a single big wrapped Christmas present box: shiny GOLD wrapping paper with a wide RED satin ribbon '
        'crossing it and a big red bow on top, seen slightly from the front and above, centred, same Disney / Pixar 3D render style. ' + mc.BG)


def santa(log=print, force=False):
    """Mikołaj z prezentem (nie wolno w niego trafiać) – wspólny dla wszystkich gier."""
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    out = {'santa_peek': P / 'santa_peek.png', 'santa_hit': P / 'santa_hit.png'}
    raw = T / 'santa_sheet_raw.png'
    style = Image.open(T / 'marta-sanki_sheet_raw.png' if (T / 'marta-sanki_sheet_raw.png').exists() else T / 'marta-sanki_peek_raw.png').convert('RGB')
    if force or not raw.exists() or not split_ok(raw, 2):
        draw(SANTA_SHEET, [(style, 'image/png', 'Image 1: art style reference')], raw, 2, aspect='16:9', log=log)
    split(raw, out, round(H * 1.05), log=log)
    g = P / 'gift.png'
    if not g.exists():
        graw = T / 'gift_raw.png'
        if not graw.exists(): mc.magnific_image(GIFT, [(style, 'image/png', 'Image 1: art style reference')], aspect='1:1').save(graw)
        cut(graw, g, 1400, 'green'); im = Image.open(g).convert('RGBA'); im = im.crop(im.getbbox())
        im.resize((120, round(im.height * 120 / im.width)), Image.LANCZOS).save(g, optimize=True)
    log('santa: gotowe')


def make_sniezki(card_id, people, log=print, step=None, selftest=False):
    """people: [(imię, id osoby), ...] (1–6 osób)."""
    step = step or (lambda *a: None)
    t0 = time.time()
    step(5, 'Rysujemy wszystkich za śnieżnymi górkami…', 85, 60)
    res, errs = {}, []
    def one(name, hid):
        try: res[hid] = person(hid, log)
        except BaseException as e: errs.append(f'{name}: {e}')
    th = [threading.Thread(target=one, args=p) for p in people]
    for t in th: t.start()
    for t in th: t.join()
    if errs: raise RuntimeError('; '.join(errs))
    step(95, 'Lepimy śnieżki…', 100, 3)
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    card = {'id': card_id, 'game': 'sniezki', 'name': people[0][0], 'people': [n for n, _ in people],
            'sniezki': [dict(name=n, face=f'cards/{h}/life_icon.png' if (mc.GAME / 'cards' / h / 'life_icon.png').exists() else None, **res[h]) for n, h in people], 'meta': {'seconds': round(time.time() - t0)}}
    life = mc.GAME / 'cards' / people[0][1] / 'life_icon.png'
    if life.exists(): card['life'] = f'cards/{people[0][1]}/life_icon.png'
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'sniezki'}


if __name__ == '__main__':
    force = '-f' in sys.argv
    for h in [a for a in sys.argv[1:] if a != '-f']: print(santa(force=force) if h == 'santa' else person(h, force=force))
