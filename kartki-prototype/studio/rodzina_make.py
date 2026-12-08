"""Trzy proste gry bez rysowania (0 wywołań AI) – z gotowej postaci wzorcowej (studio/work/<id>/master.png):
  bombki  – „Bombki z twarzami”: łączenie bombek z twarzami bliskich (1–6 osób),
  chor    – „Rodzinny chór”: bliscy śpiewają kolędę, stukasz w tego, kto ma zaśpiewać (1–6 osób),
  oplatek – „Opłatek”: nadawca podaje opłatek, odbiorca odłamuje kawałek i czyta życzenia (1 osoba).
Wycinki osoby są wspólne dla wszystkich kart: game/cards/<id osoby>/face256.png (główka-naklejka), figure.png (cała postać bez tła).
"""
import json, sys, time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc

GAMES = ('bombki', 'chor', 'oplatek')
NECK = {'mikolaj': 428}                      # Mikołaj: broda i futro kaptura mylą szukanie szyi


def face(hid):
    out = mc.GAME / 'cards' / hid / 'face256.png'
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        src = mc.ROOT / 'studio' / 'work' / hid / ('avatar_src.png' if (mc.ROOT / 'studio' / 'work' / hid / 'avatar_src.png').exists() else 'master.png')
        mc.life_icon(Image.open(src), size=256, neck=NECK.get(hid)).save(out, optimize=True)
    return f'cards/{hid}/face256.png'


def head(hid):
    """Główka bez białej obwódki – nadruk na bombce."""
    out = mc.GAME / 'cards' / hid / 'head256.png'
    if not out.exists():
        w = mc.ROOT / 'studio' / 'work' / hid
        src = w / ('avatar_src.png' if (w / 'avatar_src.png').exists() else 'master.png')
        mc.life_icon(Image.open(src), size=256, neck=NECK.get(hid), ring=False).save(out, optimize=True)
    return f'cards/{hid}/head256.png'


def figure(hid):
    out = mc.GAME / 'cards' / hid / 'figure.png'
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        im = mc.chroma_key(Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB'))
        a = np.asarray(im)[..., 3] > 60
        from scipy import ndimage
        lab, n = ndimage.label(a)
        if n > 1:                                   # tylko postać (bez okruchów tła)
            big = np.argmax(ndimage.sum(a, lab, range(1, n + 1))) + 1
            keep = ndimage.binary_dilation(lab == big, iterations=6)
            arr = np.asarray(im).copy(); arr[..., 3] = arr[..., 3] * keep; im = Image.fromarray(arr)
        im = im.crop(im.getbbox())
        s = 760 / im.height; im = im.resize((round(im.width * s), 760), Image.LANCZOS)
        im.save(out, optimize=True)
    return f'cards/{hid}/figure.png'


def make(card_id, game, people, extra=None, log=print, step=None, selftest=False):
    """people: [(imię, id osoby)]; extra (opłatek): recipient, message."""
    step = step or (lambda *a: None); t0 = time.time(); extra = extra or {}
    step(10, {'bombki': 'Wieszamy bombki z Waszymi twarzami…', 'chor': 'Ustawiamy chór na schodkach…',
              'oplatek': 'Kładziemy opłatek na sianku…'}[game], 90, 4)
    ppl = []
    for name, hid in people:
        p = {'name': name, 'id': hid, 'face': face(hid), 'head': head(hid)}
        if game in ('chor', 'oplatek'): p['figure'] = figure(hid)
        ppl.append(p)
    card = {'id': card_id, 'game': game, 'name': people[0][0], 'people': [n for n, _ in people], game: ppl,
            'life': f'cards/{people[0][1]}/life_icon.png', 'meta': {'seconds': round(time.time() - t0)}}
    if game == 'oplatek':
        card['recipient'] = str(extra.get('recipient', ''))[:24]
        card['message'] = str(extra.get('message', ''))[:160]
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': game}


if __name__ == '__main__':          # python3 studio/rodzina_make.py <id osoby>  – same wycinki
    for h in sys.argv[1:]: print(face(h), head(h), figure(h))
