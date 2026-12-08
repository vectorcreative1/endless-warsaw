"""Kartka „Wróżba od…” (gra koleżanki, game/wrozba – README tam): poza wróżki `fortune_idle` dla nadawcy + card.js.

  card.js: game "wrozba", sender, senderCard, recipient, message, version ("ogolna" | "nowy-rok"), year, picks (4 wylosowane wróżby).
  Poza: cards/<senderCard>/wrozba/fortune_idle.png (od pasa w górę, przezroczyste tło) – raz na osobę, potem darmowo.
"""
import json, random, sys, tempfile, time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut

# opis pozy z README gry (sprawdzony przez autorkę na Marcie)
POSE = ('Image 1 is our finished 3D character. Draw this exact character as a friendly fortune teller, seen from the waist up, facing the viewer in a '
        'slight three-quarter view, sitting behind a table (the table is NOT drawn), both forearms resting forward as if on a tabletop, hands open and '
        'slightly raised as if hovering over a crystal ball (no ball drawn), playful mysterious smile, one eyebrow slightly raised. Outfit: the SAME red '
        'sweater with the knitted name exactly as in image 1, plus a soft fringed shawl in deep plum with small gold embroidered stars draped over the '
        'shoulders, and a matching plum headscarf tied around the head with a small gold coin trim – hair still visible. Big gold hoop earrings. Same '
        'modern Disney / Pixar 3D render style, same lighting as image 1. Leave an empty green margin above the head and on both sides – nothing touching '
        'the image edges except the bottom. ')
RANGES = {'ogolna': 10, 'nowy-rok': 6}                # ile wróżb w każdej sferze (README: 0–9 / 0–5)


def fortune_pose(hid, log=print):
    out = mc.GAME / 'cards' / hid / 'wrozba' / 'fortune_idle.png'
    if out.exists(): return out
    master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
    raw = mc.ROOT / 'studio' / 'work' / hid / 'fortune_idle_raw.png'
    prompt = POSE + mc.KEEP.replace('image 2', 'image 1') + ' ' + mc.BG
    for t in range(2):
        mc.magnific_image(prompt, [(master, 'image/png', 'Image 1: the finished character')], aspect='3:4').save(raw)
        a = np.asarray(Image.open(raw).convert('RGB')).astype(int)
        fg = ~((a[..., 1] > 90) & (a[..., 1] - np.maximum(a[..., 0], a[..., 2]) > 50))
        if fg[:4].mean() < .02: break                    # czubek chusty nie ucięty
        log('   wróżka: ucięta u góry – rysuję jeszcze raz')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        cut(raw, d + '/c.png', 99999, 'green'); im = Image.open(d + '/c.png').convert('RGBA')
    im = im.crop(im.getbbox())
    maxh = round(im.width / .92)                         # README: ok. 1 : 0,92 – model czasem dorysowuje nogi pod stołem, ucinamy
    if im.height > maxh: im = im.crop((0, 0, im.width, maxh))
    s = 900 / im.height; im = im.resize((round(im.width * s), 900), Image.LANCZOS)
    im.save(out, optimize=True); log('wróżka gotowa')
    return out


def make_wrozba(card_id, sender, extra, log=print, step=None, selftest=False):
    """sender: (imię, id osoby); extra: recipient, message, version, year."""
    step = step or (lambda *a: None); t0 = time.time()
    name, hid = sender
    step(5, 'Przebieramy Cię za wróżkę: chusta, szal i złote kolczyki…', 90, 40)
    fortune_pose(hid, log)
    step(92, 'Tasujemy karty i rozgrzewamy kryształową kulę…', 100, 3)
    version = extra.get('version') if extra.get('version') in RANGES else 'ogolna'
    picks = [random.randrange(RANGES[version]) for _ in range(4)]     # losowane przy tworzeniu – link zawsze pokaże te same wróżby
    card = {'id': card_id, 'game': 'wrozba', 'sender': name, 'senderCard': hid,
            'recipient': str(extra.get('recipient', ''))[:24], 'message': str(extra.get('message', ''))[:120],
            'version': version, 'picks': picks, 'people': [name], 'meta': {'seconds': round(time.time() - t0)}}
    if version == 'nowy-rok': card['year'] = int(extra.get('year') or time.localtime().tm_year + 1)
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    life = mc.GAME / 'cards' / hid / 'life_icon.png'
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'wrozba'}


if __name__ == '__main__':
    print(fortune_pose(sys.argv[1]))
