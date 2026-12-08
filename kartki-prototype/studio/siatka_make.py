"""Siatkówka na śniegu: pozy osoby do gry (widok z boku, patrzy w PRAWO), wszystkie na jednym arkuszu – ta sama skala.

  python3 studio/siatka_make.py tomek-1fdb franek-sanki      # rysunki do game/siatka/people/<id>_<poza>.png + <id>.json
"""
import json, sys, tempfile, threading, time
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut
from sniezki_make import _fg, _segments

T = mc.ROOT / 'studio' / 'templates' / 'siatka'
P = mc.GAME / 'siatka' / 'people'
H = 300                                   # wysokość pozy „ready” (px)
POSES = ['ready', 'run', 'bump', 'set', 'spike']
SHEET = ('Make a CHARACTER SHEET for a 2D side-view SNOW VOLLEYBALL video game: the SAME character drawn FIVE times side by side in one row, '
         'every figure seen exactly from the SIDE (profile), FACING RIGHT, full body from head to shoes, all EXACTLY the same size and scale. '
         '1) READY: volleyball ready stance – knees bent, leaning forward, both forearms in front at waist height, hands together. '
         '2) RUNNING to the right – one leg forward, one back, arms swinging. '
         '3) BUMP (forearm pass): both arms straight and together in front at hip height, wrists joined, knees bent, looking up at the ball in front. '
         '4) SET (overhead pass): standing tall, both hands raised above the forehead with the fingers open like holding a ball, looking up. '
         '5) SPIKE: jumping high in the air, body arched, the hitting arm raised high above the head with an open palm ready to hit, the other arm forward, '
         'feet off the ground and knees bent. '
         'Winter clothes as in image 1 (the same Christmas sweater, trousers and shoes). ')
GAPS = ('Clear empty green gaps between the five figures (they must not touch or overlap), an empty green margin around all of them, '
        'nothing touching the image edges. No ball, no net, no ground, no snow, no text. ')


NOADD = ('Accessories exactly as in image 1: glasses ONLY if image 1 has glasses – never add glasses, a hat, a cap or jewellery that image 1 does not show. ')


STYLE2D = (' Draw it as a FLAT 2D CARTOON ILLUSTRATION (modern animated TV cartoon / storybook look): clean dark outlines, flat colours with simple cel shading, '
           'the same face, hair and clothes as image 1 but drawn in 2D – NOT a 3D render. ' + NOADD)


LEFTX = ('VERY IMPORTANT: ALL FIVE FIGURES FACE LEFT – the nose, the chest and the toes point to the LEFT edge of the image, the back of the head is on the right side, '
         'like a mirror image of a character facing right; the running figure runs to the LEFT. ')


def prompt(side='RIGHT', style='3d'):
    if side == 'LEFT': return LEFTX + prompt_('LEFT', style)
    return prompt_(side, style)


def prompt_(side='RIGHT', style='3d'):
    if style == '2d':
        return ('Image 1 is our character. ' + SHEET.replace('FACING RIGHT', 'FACING ' + side).replace('to the right', 'to the ' + side.lower()) + mc.KEEP.replace('image 2', 'image 1').replace('same render style.', '') + STYLE2D +
                'Same body proportions and head size as image 1, the face must look exactly like image 1. ' + GAPS + mc.BG)
    return ('Image 1 is our finished 3D character. ' + SHEET.replace('FACING RIGHT', 'FACING ' + side).replace('to the right', 'to the ' + side.lower()) + mc.KEEP.replace('image 2', 'image 1') +
            ' Same body proportions and head size as image 1, the face must look exactly like image 1. It must be a full 3D CGI RENDER exactly like image 1 (modern Disney / Pixar film: soft 3D shading, realistic materials, knitted texture) – NOT a flat 2D cartoon drawing, NO black outlines. ' + GAPS + mc.BG)


def sheet_ok(raw, n=5):
    fg = _fg(np.asarray(Image.open(raw).convert('RGB')).astype(int))
    if max(fg[:, :3].mean(), fg[:, -3:].mean(), fg[:3].mean(), fg[-3:].mean()) > .02: return False
    seg = _segments(fg.astype(np.uint8) * 255, n)
    return len(seg) == n and min(b - a for a, b in seg) > fg.shape[1] * .05


def person(hid, log=print, force=False, side='RIGHT', style='3d', rev=False):
    sx = ('' if side == 'RIGHT' else '_L') + ('_2d' if style == '2d' else '')                                     # zestaw zwrócony w lewo (gracz po prawej) – napis na swetrze się nie odwraca
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    raw = T / f'{hid}{sx}_sheet_raw.png'; meta_f = P / f'{hid}{sx}.json'
    if not force and meta_f.exists(): return json.loads(meta_f.read_text())
    if force or not raw.exists() or not sheet_ok(raw):
        master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
        for t in range(3):
            mc.magnific_image(prompt(side, style), [(master, 'image/png', 'Image 1: the finished character')], aspect='21:9').save(raw)
            if sheet_ok(raw): break
            log(f'   {hid}: arkusz niedobry – rysuję jeszcze raz')
    with tempfile.TemporaryDirectory() as d:
        f = d + '/c.png'; cut(raw, f, 99999, 'green'); im = Image.open(f).convert('RGBA')
    a = np.asarray(im); seg = _segments(a[..., 3], 5)
    parts = []
    for x0, x1 in seg:
        p = im.crop((x0, 0, x1, im.height)); parts.append(p.crop(p.getbbox()))
    if rev: parts = parts[::-1]                                              # arkusz odbity lustrzanie: pozy od prawej do lewej
    s = H / parts[0].height                                                 # wspólna skala: „ready” = H
    meta = {}
    for p, name in zip(parts, POSES):
        q = p.resize((max(1, round(p.width * s)), max(1, round(p.height * s))), Image.LANCZOS); q.save(P / f'{hid}{sx}_{name}.png', optimize=True)
        al = np.asarray(q)[..., 3] > 100; hgt = al.shape[0]
        band = al[int(hgt * .3):int(hgt * .7)]; xs = np.nonzero(band)[1]          # środek tułowia (bez rąk i nóg)
        meta[name] = {'w': q.width, 'h': q.height, 'ax': int(np.median(xs)) if len(xs) else q.width // 2}
    meta_f.write_text(json.dumps(meta)); log(f'{hid}: gotowe {[(k, v["h"]) for k, v in meta.items()]}')
    return meta


if __name__ == '__main__':
    force = '-f' in sys.argv; side = 'LEFT' if '-L' in sys.argv else 'RIGHT'; style = '2d' if '-2d' in sys.argv else '3d'
    ids = [a for a in sys.argv[1:] if a not in ('-f', '-L', '-2d')]; errs = []
    def one(h):
        try: person(h, force=force, side=side, style=style)
        except Exception as e: errs.append(f'{h}: {e}')
    th = [threading.Thread(target=one, args=(h,)) for h in ids]; [t.start() for t in th]; [t.join() for t in th]
    print('błędy:', errs)


# ---------- dla dowolnej osoby z profilu: zestaw „w prawo”, „w lewo” (odbicie + poprawiony napis), poza „smash” ----------
from PIL import ImageOps


def _red(im):
    """Powierzchnia czerwonego swetra – razem z zacienionymi fałdami (stary próg r>120 gubił cień i zawyżał skalę o ~20%)."""
    a = np.asarray(im.convert('RGBA')).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return int(((a[..., 3] > 150) & (r > 55) & (r > 1.7 * g) & (r > 1.5 * b)).sum())


def _meta(im):
    al = np.asarray(im)[..., 3] > 100; band = al[int(im.height * .3):int(im.height * .7)]; xs = np.nonzero(band)[1]
    return {'w': im.width, 'h': im.height, 'ax': int(np.median(xs)) if len(xs) else im.width // 2}


def face_dir(im):
    """> 0 – patrzy w prawo, < 0 – w lewo: twarz (skóra) leży z przodu głowy. Słabe (|d| < .08) przy rękach nad głową – wtedy nie rozstrzyga."""
    a = np.asarray(im.convert('RGBA')).astype(int); al = a[..., 3] > 100
    ys = np.nonzero(al.any(1))[0]; top = ys[0]; hh = max(8, int((ys[-1] - top) * .16))
    head = al[top:top + hh]; r, g, b = (a[top:top + hh, :, i] for i in range(3))
    skin = head & (r > 140) & (r > g + 15) & (g > b) & (r - b > 40)
    xs = np.nonzero(head)[1]; sx = np.nonzero(skin)[1]
    if len(sx) < 20 or len(xs) == 0: return 0.0
    return (sx.mean() - xs.mean()) / max(1, xs.max() - xs.min())


def _upper(im, n=64):
    im = im.convert('RGBA'); im = im.crop(im.getbbox())
    return np.asarray(im.crop((0, 0, im.width, int(im.height * .55))).resize((n, n)))[..., 3] > 100


def _mirrored(im, ref):
    """Czy poza jest odwrócona względem podobnej pozy ref (bieg ↔ bieg): sylwetka głowy i tułowia pasuje lepiej po odbiciu."""
    iou = lambda a, b: (a & b).sum() / max(1, (a | b).sum())
    r = _upper(ref); return iou(_upper(ImageOps.mirror(im)), r) > iou(_upper(im), r) + .1


def fix_pose(hid, st, pose, ref_pose, log=print):
    """Kontrola po wygenerowaniu: (1) kierunek – model czasem rysuje postać zwróconą w drugą stronę; wtedy obie wersje (prawa i lewa)
    są odwrócone, więc zamieniamy je miejscami (napis na swetrze zostaje czytelny); (2) wielkość względem pozy wzorcowej."""
    files = {sx: P / f'{hid}{sx}{st}_{pose}.png' for sx in ('', '_L')}
    metas = {sx: json.loads((P / f'{hid}{sx}{st}.json').read_text()) for sx in ('', '_L')}
    im = {sx: Image.open(f).convert('RGBA') for sx, f in files.items()}
    ref = Image.open(P / f'{hid}{st}_{ref_pose}.png').convert('RGBA')
    d = face_dir(im[''])
    wrong = _mirrored(im[''], ref) if pose.startswith('run') else d < -.08
    if wrong:
        log(f'   {hid} {pose}: postać patrzy w złą stronę – zamieniam wersje prawą i lewą'); im = {'': im['_L'], '_L': im['']}
    for sx in ('', '_L'):
        r = Image.open(P / f'{hid}{sx}{st}_{ref_pose}.png').convert('RGBA'); q = im[sx]
        s = r.height / q.height if pose.startswith('run') else (_red(r) / max(1, _red(q))) ** .5
        if abs(s - 1) > .05:
            log(f'   {hid}{sx} {pose}: skala ×{s:.2f}'); q = q.resize((max(1, round(q.width * s)), max(1, round(q.height * s))), Image.LANCZOS)
        if wrong or abs(s - 1) > .05: q.save(files[sx], optimize=True)
        metas[sx][pose] = _meta(q); (P / f'{hid}{sx}{st}.json').write_text(json.dumps(metas[sx]))


def _fix_text(img, name, log=print):
    p = ('Edit image 1. It is a mirrored picture, so the knitted letters on the red sweaters read backwards. Fix ONLY the knitted name so it reads correctly '
         f'from left to right as "{name}" (same knitted white letters, same size and place; keep it hidden where it is not visible). Keep EVERYTHING else exactly '
         'the same – figures, poses, facing direction, faces, clothes, framing, positions and the flat green background. ' + mc.BG)
    return mc.magnific_image(p, [(img, 'image/png', 'Image 1: the image to edit')], aspect='21:9' if img.width > img.height * 1.5 else '1:1')


def left_set(hid, name, style='3d', log=print):
    st = '_2d' if style == '2d' else ''
    if (P / f'{hid}_L{st}.json').exists(): return
    flip = ImageOps.mirror(Image.open(T / f'{hid}{st}_sheet_raw.png').convert('RGB'))
    out = T / f'{hid}_L{st}_sheet_raw.png'
    try: _fix_text(flip, name).save(out)
    except Exception: flip.save(out)
    if not sheet_ok(out): flip.save(out)                    # edycja coś popsuła – zostaje samo odbicie
    person(hid, side='LEFT', style=style, rev=True, log=log)


def _pose_from_raw(raw, out_png, ref_png, mirror=False):
    with tempfile.TemporaryDirectory() as d:
        cut(raw, d + '/c.png', 99999, 'green'); im = Image.open(d + '/c.png').convert('RGBA')
    im = im.crop(im.getbbox())
    if mirror: im = ImageOps.mirror(im)
    s = (_red(Image.open(ref_png)) / max(1, _red(im))) ** .5           # ta sama powierzchnia swetra = ta sama skala
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS); im.save(out_png, optimize=True)
    al = np.asarray(im)[..., 3] > 100; band = al[int(im.height * .3):int(im.height * .7)]; xs = np.nonzero(band)[1]
    return {'w': im.width, 'h': im.height, 'ax': int(np.median(xs)) if len(xs) else im.width // 2}


def smash(hid, name, style='3d', log=print):
    st = '_2d' if style == '2d' else ''
    meta = json.loads((P / f'{hid}{st}.json').read_text())
    if 'smash' in meta: return
    spike = Image.open(P / f'{hid}{st}_spike.png').convert('RGBA'); g = Image.new('RGB', (spike.width + 160, spike.height + 160), (0, 255, 0)); g.paste(spike, (80, 80), spike)
    sty = 'the SAME flat 2D cartoon illustration style with clean outlines as image 1' if style == '2d' else 'the SAME 3D CGI render style (Disney / Pixar) as image 1, NOT a 2D drawing'
    p = ('Image 1 shows our character in the air about to hit a volleyball. Draw the SAME character (same face, hair, clothes, same size) in '
         f'{sty}, seen exactly from the SIDE facing RIGHT, a moment LATER: the volleyball SPIKE FOLLOW-THROUGH in mid-air – the hitting arm has just '
         'swung forward and DOWN and is now in front of the body pointing down-forward with an open palm, the body bent forward over it, knees bent, '
         'feet off the ground, the other arm back. Whole figure visible, nothing cropped, empty green margin around. No ball. ' + NOADD + mc.BG)
    raw = T / f'{hid}{st}_smash_raw.png'
    mc.magnific_image(p, [(g, 'image/png', 'Image 1: the character')], aspect='1:1').save(raw)
    meta['smash'] = _pose_from_raw(raw, P / f'{hid}{st}_smash.png', P / f'{hid}{st}_spike.png'); (P / f'{hid}{st}.json').write_text(json.dumps(meta))
    rawL = T / f'{hid}_L{st}_smash_raw.png'
    try: _fix_text(ImageOps.mirror(Image.open(raw).convert('RGB')), name).save(rawL); mirror = False
    except Exception: rawL = raw; mirror = True
    mL = json.loads((P / f'{hid}_L{st}.json').read_text())
    mL['smash'] = _pose_from_raw(rawL, P / f'{hid}_L{st}_smash.png', P / f'{hid}_L{st}_spike.png', mirror); (P / f'{hid}_L{st}.json').write_text(json.dumps(mL))


def player_set(hid, name, style='3d', log=print):
    person(hid, log=log, style=style); log(f'{name}: pozy')
    left_set(hid, name.upper(), style, log); log(f'{name}: druga strona')
    smash(hid, name.upper(), style, log); log(f'{name}: ścięcie')
    run2(hid, name.upper(), style, log); log(f'{name}: bieg')
    st = '_2d' if style == '2d' else ''                                      # kontrola kierunku i wielkości dorysowanych póz
    fix_pose(hid, st, 'run2', 'run', log); fix_pose(hid, st, 'smash', 'spike', log)


def make_siatka(card_id, people, log=print, step=None, selftest=False):
    """people: [(imię, id osoby) × 2] – z lewej i z prawej."""
    step = step or (lambda *a: None); t0 = time.time()
    step(5, 'Rysujemy zawodników w pozach do siatkówki…', 90, 150)
    errs = []
    def one(n, h):
        if h in ('mikolaj', 'mikolajka'): return             # nasz Mikołaj / Mikołajka – pozy gotowe, nic nie rysujemy
        try: player_set(h, n, '3d', log)
        except BaseException as e: errs.append(f'{n}: {e}')
    th = [threading.Thread(target=one, args=p) for p in people]; [t.start() for t in th]; [t.join() for t in th]
    if errs: raise RuntimeError('; '.join(errs))
    step(95, 'Pompujemy śnieżną piłkę…', 100, 3)
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    card = {'id': card_id, 'game': 'siatka', 'name': people[0][0], 'people': [n for n, _ in people], 'p1': people[0][1], 'p2': people[1][1],
            'meta': {'seconds': round(time.time() - t0)}}
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'siatka'}


def run2(hid, name, style='3d', log=print):
    """Druga klatka biegu: druga noga z przodu (bieg animowany na przemian)."""
    st = '_2d' if style == '2d' else ''
    meta = json.loads((P / f'{hid}{st}.json').read_text())
    if 'run2' in meta: return
    run = Image.open(P / f'{hid}{st}_run.png').convert('RGBA'); g = Image.new('RGB', (run.width + 160, run.height + 160), (0, 255, 0)); g.paste(run, (80, 80), run)
    p = ('Image 1 shows our character running to the right. Draw the SAME character (same face, hair, clothes, same size, same 3D CGI render style – NOT 2D) '
         'running to the RIGHT, seen exactly from the SIDE, in the OTHER phase of the running stride: the leg that is behind in image 1 is now IN FRONT and the front '
         'leg is now behind, the arms also swapped (the other arm forward). Whole figure visible, nothing cropped, empty green margin around. ' + NOADD + mc.BG)
    raw = T / f'{hid}{st}_run2_raw.png'
    mc.magnific_image(p, [(g, 'image/png', 'Image 1: the character')], aspect='1:1').save(raw)
    meta['run2'] = _pose_from_raw(raw, P / f'{hid}{st}_run2.png', P / f'{hid}{st}_run.png'); (P / f'{hid}{st}.json').write_text(json.dumps(meta))
    rawL = T / f'{hid}_L{st}_run2_raw.png'
    try: _fix_text(ImageOps.mirror(Image.open(raw).convert('RGB')), name).save(rawL); mirror = False
    except Exception: rawL = raw; mirror = True
    mL = json.loads((P / f'{hid}_L{st}.json').read_text())
    mL['run2'] = _pose_from_raw(rawL, P / f'{hid}_L{st}_run2.png', P / f'{hid}_L{st}_run.png', mirror); (P / f'{hid}_L{st}.json').write_text(json.dumps(mL))
