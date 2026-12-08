"""Kartka pop-up „Świąteczne miasteczko”: 1–5 osób, każda w swoim miejscu sceny.
Wolne miejsca zajmują postaci świąteczne (Mikołaj, wróżka, elf, renifer w okularach) – gotowe w game/popup/assets/*_fill.png.

Każde miejsce (slot) to gotowy element sceny na magentowym tle (studio/templates/popup_slots/<slot>.png).
Nano Banana przerysowuje w nim osobę na postać wzorcową wybranego człowieka (master.png z wcześniejszej kartki),
potem wycinamy tło i zapisujemy do game/cards/<id>/popup/<slot>.png. Puste miejsca zostają z wymyślonymi ludźmi.
"""
import json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

import make_card as mc
from popup_cut import cut

SLOTS_DIR = mc.ROOT / 'studio' / 'templates' / 'popup_slots'
# kolejność = kolejność wyboru osób na stronie
SLOTS = [
    ('gift_man', '3:4', 'the man standing on the first plan and holding a wrapped red gift box with both hands'),
    ('tree2',    '3:4', 'the person standing on the wooden stepladder next to the Christmas tree, hanging a red bauble with one hand and waving '
                        'with the other (keep the tree, the ladder and the gifts exactly)'),
    ('sleigh',   '4:3', 'the person standing next to the reindeer and gently petting its head (keep the sleigh, the gifts and the reindeer exactly)'),
    ('house_r',  '1:1', 'the person leaning out of the open lit window and waving (keep the house exactly)'),
    ('house_l',  '1:1', 'the person sunbathing on the striped deck chair on the snowy roof, seen from the side, legs stretched to the right, '
                        'holding sunglasses lifted in one hand and smiling at the viewer (keep the house and the deck chair exactly)'),
]
SLOT_NAMES = [s[0] for s in SLOTS]


def slot_prompt(who, name):
    name = mc.clean_name(name).upper()
    knit = (f' The sweater has the name "{name}" knitted into the front, just above the snowflake band, in big chunky white knitted letters, '
            f'clearly readable – spell it exactly "{name}", keep Polish letters.') if name else ''
    return ('Image 1 is an element of a 3D Christmas pop-up card: ' + who + '. ' + mc.EXAMPLE +
            'Image 2 is our finished 3D character. Redraw image 1 with the character from image 2 in place of that person: ' + mc.KEEP + knit +
            ' Keep EXACTLY from image 1: the framing and size, the pose, the position, the hands, everything else in the element and the '
            'flat pure magenta #FF00FF background. Same modern Disney / Pixar 3D render style. Nothing cropped. No other text.')


GENRES = {
    'pop':     ['modern Christmas pop', 'catchy pop hook', 'bright synths', 'sleigh bells', '112 BPM'],
    'dance':   ['dance pop', 'four-on-the-floor dance beat', 'funky bass', 'bright synth stabs', 'sleigh bells', '118 BPM'],
    'funk':    ['funk', 'R&B', 'neo soul', 'groovy slap bass', 'warm Rhodes electric piano', 'wah guitar', 'sleigh bells', '98 BPM'],
    'jazz':    ['swing jazz', 'big band Christmas', 'walking upright bass', 'brushed drums', 'brass section', 'sleigh bells', '120 BPM'],
    'rock':    ['Christmas rock', 'energetic electric guitars', 'punchy drums', 'sleigh bells', '128 BPM'],
    'klasyka': ['classic Christmas carol style', 'orchestral', 'strings and celesta', 'warm choir pads', 'sleigh bells', '90 BPM'],
}


def make_music(out_path, firm, genre, log=print):
    """Piosenka 30 s z refrenem „Wesołych Świąt życzy <firma>” (ElevenLabs Music, plan z tekstem)."""
    import urllib.request
    key = mc._key('ELEVENLABS_API_KEY', 'elevenlabs.key')
    if not key: log('   muzyka: brak klucza ElevenLabs – zostaje domyślna'); return False
    firm = (firm or '').strip()[:40]
    hook = ['Wesołych Świąt, Wesołych Świąt', f'Wesołych Świąt życzy {firm}' if firm else 'Wesołych Świąt dla wszystkich was']
    styles = GENRES.get(genre) or GENRES['pop']
    plan = {'positive_global_styles': styles + ['Christmas', 'female lead vocals singing in Polish', 'clear Polish diction'],
            'negative_global_styles': ['english lyrics', 'children choir'],
            'sections': [
                {'section_name': 'Intro', 'positive_local_styles': ['sleigh bells', 'instrumental groove'], 'negative_local_styles': ['vocals'], 'duration_ms': 5000, 'lines': []},
                {'section_name': 'Chorus 1', 'positive_local_styles': ['catchy hook'], 'negative_local_styles': [], 'duration_ms': 11000, 'lines': hook},
                {'section_name': 'Chorus 2', 'positive_local_styles': ['backing harmonies'], 'negative_local_styles': [], 'duration_ms': 11000, 'lines': hook},
                {'section_name': 'Outro', 'positive_local_styles': ['final chord', 'bell shimmer'], 'negative_local_styles': ['vocals'], 'duration_ms': 3000, 'lines': []}]}
    req = urllib.request.Request('https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128', data=json.dumps({'composition_plan': plan}).encode(),
                                 headers={'xi-api-key': key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: Path(out_path).write_bytes(r.read())
        log('   muzyka gotowa'); return True
    except Exception as e:
        log(f'   muzyka nie wyszła ({e}) – zostaje domyślna'); return False


def make_popup(card_id, people, firm='', genre='', log=print, step=None, selftest=False):
    """people: lista do 5 pozycji [(imię, master PIL) albo None] w kolejności SLOTS."""
    step = step or (lambda *a: None)
    d = mc.GAME / 'cards' / card_id / 'popup'; d.mkdir(parents=True, exist_ok=True)
    work = mc.ROOT / 'studio' / 'work' / card_id; work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    jobs = [(i, SLOTS[i], p) for i, p in enumerate(people[:len(SLOTS)]) if p]
    step(5, 'Ustawiamy wszystkich w świątecznym miasteczku…', 92, 80 if genre else 70)

    def job(arg):
        i, (slot, aspect, who), (name, master) = arg
        tpl = Image.open(SLOTS_DIR / f'{slot}.png').convert('RGB')
        if selftest: out = tpl
        else:
            log(f'Rysuję: {slot} ({name})…')
            out = mc.magnific_image(slot_prompt(who, name), [(tpl, 'image/png', 'Image 1: element'),
                                                             (master, 'image/png', 'Image 2: the finished character')], aspect=aspect)
            out = out.convert('RGB').resize(tpl.size, Image.LANCZOS)
        raw = work / f'popup_{slot}_raw.png'; out.save(raw)
        cut(raw, d / f'{slot}.png', 900, 'mag')
        Image.open(d / f'{slot}.png').save(d / f'{slot}.webp', 'WEBP', quality=86, method=6)   # lekka wersja dla telefonu (PNG zostaje zapasowo)
        return slot

    music = None
    with ThreadPoolExecutor(len(jobs) + 1) as ex:
        fm = ex.submit(make_music, mc.GAME / 'cards' / card_id / 'music.mp3', firm, genre, log) if (genre and not selftest) else None
        done = list(ex.map(job, jobs))
        if fm and fm.result(): music = f'cards/{card_id}/music.mp3'
    step(95, 'Składamy kartkę…', 99, 3)
    names = [p[0] if p else '' for p in people[:len(SLOTS)]]
    card = {'id': card_id, 'name': next((n for n in names if n), ''), 'game': 'popup', 'ai': True,
            'people': names, 'count': len(names), 'firm': (firm or '').strip()[:40], 'genre': genre, 'music': music,
            'popup': {s: f'cards/{card_id}/popup/{s}.png' for s in done},
            'meta': {'seconds': round(time.time() - t0)}}
    first = next((p for p in people if p), None)
    if first is not None and not selftest:
        try:
            mc.life_icon(first[1]).save(mc.GAME / 'cards' / card_id / 'life_icon.png', optimize=True)
            card['life'] = f'cards/{card_id}/life_icon.png'
        except Exception as e: log(f'   ikona pominięta: {e}')
    (mc.GAME / 'cards' / card_id / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    log(f'Gotowe! ({card["meta"]["seconds"]} s)'); step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'popup'}


def make_hero(card_id, name, photo, photo2=None, log=print, step=None, selftest=False):
    """Sama postać (do profilu), bez gry: master.png + ikona + card.js."""
    step = step or (lambda *a: None)
    from PIL import ImageOps
    work = mc.ROOT / 'studio' / 'work' / card_id; work.mkdir(parents=True, exist_ok=True)
    d = mc.GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    step(5, 'Oglądamy zdjęcie i rysujemy postać…', 90, 35)
    if selftest:
        master = Image.new('RGB', (896, 1120), mc.GREEN)
    else:
        photo = ImageOps.exif_transpose(photo).convert('RGB'); photo.thumbnail((1280, 1280))
        refs = [(photo, 'image/jpeg', 'Image 1: photo of the person')]
        if photo2 is not None:
            photo2 = ImageOps.exif_transpose(photo2).convert('RGB'); photo2.thumbnail((1280, 1280))
            refs.append((photo2, 'image/jpeg', 'Image 2: the same person from the side'))
        master = mc.magnific_image(mc.master_prompt('', mc.pick_outfit(card_id), photo2 is not None, name), refs, aspect='4:5')
        photo = photo2 = None
    master.save(work / 'master.png')
    card = {'id': card_id, 'name': name, 'game': 'hero', 'ai': True}
    if not selftest:
        try: mc.life_icon(master).save(d / 'life_icon.png', optimize=True); card['life'] = f'cards/{card_id}/life_icon.png'
        except Exception as e: log(f'   ikona pominięta: {e}')
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'hero'}
