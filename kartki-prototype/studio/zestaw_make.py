"""„Zestaw kartek” – 5 świątecznych kartek z postacią użytkownika.
Szablony (studio/templates/zestaw): base/<k>.png – scena z postacią-zastępcą (znak zapytania, „IMIĘ”), plate/<k>.png – ta sama scena bez osoby,
napisy (złote litery 3D, sprawdzona polska pisownia) wycięte z zielonego tła: napis_<n>.png.
Złożenie: kartka (po podmianie postaci) + napis u góry; głowa postaci zasłania dół napisu (maska osoby = różnica kartka – plate)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc

Z = mc.ROOT / 'studio' / 'templates' / 'zestaw'
CARDS = [('1_choinka', 'swieta'), ('2_sanie', 'swieta'), ('3_kakao', 'swieta'), ('4_sylwester', 'nowy'), ('5_balwan', 'swieta')]
NAPIS = {'swieta': 'napis_swieta_c.png', 'nowy': 'napis_nowy_c.png'}   # bez poświaty z generacji (poświatę dokładamy sami)


CUT = {}


def napis(n):
    """Napis bez zielonego tła i bez poświaty z generacji, przycięty (cache: napis_<n>_cut.png). Litery = piksele, gdzie R ≥ G (złoto, czerwień) albo śnieg."""
    out = Z / f'napis_{n}_cut.png'
    if out.exists(): return Image.open(out)
    import cv2
    src = np.asarray(Image.open(Z / NAPIS[n]).convert('RGB')).astype(np.int32); r, g, b = src[..., 0], src[..., 1], src[..., 2]
    letter = ((r >= g + 4) & (r > 90)) | ((np.minimum(np.minimum(r, g), b) > 185) & (np.abs(r - g) < 40))
    m = cv2.morphologyEx(letter.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n_, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    for k in range(1, n_):
        if st[k, 4] < 150: m[lab == k] = 0
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8)
    rgb = src.copy(); rgb[..., 1] = np.minimum(g, r)
    im = Image.fromarray(np.dstack([rgb, (a * 255)]).astype(np.uint8), 'RGBA')
    ys, xs = np.nonzero(a > .3)
    im = im.crop((xs.min() - 4, ys.min() - 4, xs.max() + 5, ys.max() + 5))
    arr = np.asarray(im).copy()
    for x0, y0, x1, y1 in CUT.get(n, []): arr[y0:y1, x0:x1, 3] = 0
    im = Image.fromarray(arr); im.save(out); return im


def glow(t, r):
    """Miękka ciepła poświata pod napisem."""
    a = t.split()[3].filter(ImageFilter.GaussianBlur(r))
    g = Image.new('RGBA', t.size, (255, 190, 90, 0)); g.putalpha(a.point(lambda v: int(v * .55))); return g


def person_mask(card, plate):
    """Maska osoby: piksele różne od pustej sceny, tylko kawałki połączone z ciałem (resztę różnic – fajerwerki, koc – pomijamy)."""
    import cv2
    a = np.asarray(card.convert('RGB')).astype(np.float32); b = np.asarray(plate.convert('RGB').resize(card.size, Image.LANCZOS)).astype(np.float32)
    a_s = cv2.GaussianBlur(a, (0, 0), 2); b_s = cv2.GaussianBlur(b, (0, 0), 2)
    d = np.abs(a_s - b_s).sum(2)
    m = (d > 60).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1: return np.zeros(m.shape, np.float32)
    big = 1 + int(np.argmax(st[1:, 4]))                       # największy kawałek = osoba
    keep = (lab == big).astype(np.uint8)
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    # wypełnij dziury (twarz podobna do tła itp.)
    cnts, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); keep = np.zeros_like(keep); cv2.drawContours(keep, cnts, -1, 1, -1)
    return cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.5)


def compose(card, key, n, overlap=.035):
    card = card.convert('RGB'); W, H = card.size
    plate = Image.open(Z / 'plate' / f'{key}.png')
    pm = person_mask(card, plate)
    ys = np.nonzero(pm.max(1) > .5)[0]; head_top = ys.min() if len(ys) else int(H * .3)
    t = napis(n)
    w = int(W * .86); h = round(t.height * w / t.width)
    top = int(H * .025)
    bottom_target = head_top + int(H * overlap)              # napis kończy się trochę poniżej czubka głowy
    if top + h > bottom_target:                               # za wysoki – zmniejsz
        h2 = max(int(H * .14), bottom_target - top); w = round(w * h2 / h); h = h2
    else:
        top = bottom_target - h if bottom_target - h < int(H * .08) else top
    t = t.resize((w, h), Image.LANCZOS)
    out = card.convert('RGBA'); out.alpha_composite(glow(t, max(6, W // 90)), ((W - w) // 2, top)); out.alpha_composite(t, ((W - w) // 2, top))
    # głowa (osoba) z powrotem na wierzch
    P = Image.fromarray((np.clip(pm, 0, 1) * 255).astype(np.uint8))
    out = Image.composite(card.convert('RGBA'), out, P)
    return out.convert('RGB')


if __name__ == '__main__':
    import json
    dst = Path(sys.argv[1]) if len(sys.argv) > 1 else Z / 'podglad'
    dst.mkdir(parents=True, exist_ok=True)
    for key, n in CARDS:
        compose(Image.open(Z / 'base' / f'{key}.png'), key, n).save(dst / f'{key}.jpg', quality=90)
        print(key)


# ---------------------------------------------------------------- podmiana postaci (1 wywołanie na kartkę) + napis
POSE = {'1_choinka': 'standing next to the Christmas tree, one hand raised waving',
        '2_sanie': 'sitting in the red sleigh holding the reins and waving with one hand',
        '3_kakao': 'sitting in the armchair holding the mug of hot cocoa with both hands, the cat on his lap',
        '4_sylwester': 'standing on the terrace holding a sparkler in one hand and waving with the other, wearing the shiny party hat',
        '5_balwan': 'standing next to the snowman, putting the red scarf on it'}


def swap(key, master, draw=None):
    tpl = Image.open(Z / 'base' / f'{key}.png').convert('RGB')
    P = ('Image 1 is a finished Christmas card illustration. Redraw Image 1 EXACTLY – same scene, every object, composition, colours, light and framing – '
         'but replace the placeholder person (the bald man with a question mark instead of a face and "IMIĘ" on his sweater) with the character from Image 2, '
         'in exactly the same place, pose and size (' + POSE[key] + '). '
         + mc.EXAMPLE.replace(' and the sack', '').replace('his sweater', 'his sweater') + mc.KEEP +
         ' The face is clearly visible and friendly. No text anywhere except the name knitted on the sweater (if Image 2 has one). Modern Disney / Pixar 3D render.')
    return (draw or mc.magnific_image)(P, [(tpl, 'image/png', 'Image 1: the card'), (master, 'image/png', 'Image 2: the finished character')], '4:5')


def make_zestaw(card_id, people, log=print, step=None, selftest=False):
    """people = [(imię, id postaci)] – na razie 1 osoba na wszystkich 5 kartkach."""
    import json, time
    from concurrent.futures import ThreadPoolExecutor
    step = step or (lambda *a: None); t0 = time.time()
    name, hid = people[0]
    master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    step(8, 'Rysujemy 5 kartek z Twoją postacią…', 90, 75)
    done = []
    def job(i):
        key, n = CARDS[i]
        if selftest: img = Image.open(Z / 'base' / f'{key}.png').convert('RGB')
        else:
            log(f'Kartka {i + 1}: {key}…'); img = swap(key, master)
        out = compose(img.resize((1080, 1350), Image.LANCZOS), key, n)
        out.save(d / f'zestaw_{i + 1}.jpg', quality=90)
        done.append(i); step(8 + 17 * len(done), f'Gotowe kartki: {len(done)} z 5…', min(98, 8 + 17 * (len(done) + 1)), 40)
        return f'cards/{card_id}/zestaw_{i + 1}.jpg'
    with ThreadPoolExecutor(5) as ex: imgs = list(ex.map(job, range(len(CARDS))))
    card = {'id': card_id, 'game': 'zestaw', 'name': name, 'people': [name], 'hero': hid, 'cards': imgs,
            'life': f'cards/{hid}/life_icon.png', 'ai': True, 'meta': {'seconds': round(time.time() - t0)}}
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'zestaw'}
