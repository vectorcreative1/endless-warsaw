import hashlib
"""„Rodzinny chór” 2.0: scena pod drewnianym daszkiem, widzowie tyłem w cieniu na pierwszym planie, każda osoba w dwóch pozach:
  idle – stoi ze śpiewnikiem, uśmiecha się, usta zamknięte,
  sing – śpiewa całym sobą (usta szeroko otwarte).
Obie pozy na jednym arkuszu (ta sama skala). Gotowe: game/chor/people/<id>_idle.png, _sing.png (+ <id>.json).
Scena i widzowie raz na zawsze: game/chor/assets/stage.jpg, crowd.png.

  python3 studio/chor_make.py stage            # scena + widzowie (2 wywołania)
  python3 studio/chor_make.py marta-7572 ...   # pozy osób (1 wywołanie na osobę)
"""
import json, sys, tempfile, time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut
import sniezki_make as sm

A = mc.GAME / 'chor' / 'assets'
P = mc.GAME / 'chor' / 'people'
T = mc.ROOT / 'studio' / 'templates' / 'chor'
H = 620                    # wysokość postaci (px, scena 1280×720)

STAGE = ('Wide cinematic 3D render in modern Disney / Pixar style. A cosy outdoor Christmas evening in a small snowy Polish town square. '
         'In the middle: a small wooden stage under a wooden gable roof supported by four thick wooden posts (like a Christmas market '
         'pavilion), the roof edge covered with snow and decorated with fir garlands, red ribbons and warm string lights, two lanterns '
         'hanging on the front posts. The stage floor is made of wooden planks, raised about one metre above the ground, with two small '
         'wooden steps on the side. The stage is EMPTY – no people, no microphones, no instruments – brightly lit by warm golden spotlights '
         'from the front, a soft glow on the back wall made of wooden boards with a big fir wreath. Around the stage: blurred market stalls '
         'with lights, snowy rooftops, a dark blue night sky with gentle falling snow. The stage fills the middle 60% of the width, its floor '
         'line at about 78% of the image height. No people anywhere, no text, no logos.')
CROWD = ('Wide 3D render in modern Disney / Pixar style: a row of audience members seen FROM BEHIND, only heads and shoulders, watching '
         'a concert – about eight people of different heights and ages side by side, slightly overlapping, in winter coats, knitted hats with '
         'pompoms, earmuffs and scarves; one parent with a small child on the shoulders; one person raising a phone, one holding a small candle. '
         'They are in deep shadow – dark silhouettes with only a thin warm golden rim light on hair, hat edges and shoulders from a stage in '
         'front of them. We never see any face. The row fills the whole width, cut by the bottom edge of the image; heads reach about 55% '
         'of the image height from the bottom. Background: one flat pure green colour #00FF00 above and between the heads, no gradient, '
         'no shadows on the background. Do not use green on the people.')
SHEET = ('Make a CHARACTER SHEET: the SAME character drawn TWO times side by side, both FULL BODY from head to shoes, standing, seen from '
         'the front in a slight three-quarter view, singing in a Christmas choir. In BOTH drawings the character holds an open red songbook '
         '(a folder) with both hands at chest height, the same pose of the body and legs, the same size and scale, feet at the same height. '
         'LEFT: waiting for their turn – gentle smile, MOUTH CLOSED, looking at the songbook. '
         'RIGHT: SINGING with full heart – mouth WIDE OPEN in a round "O" as if holding a long note, eyebrows raised, eyes half closed with joy, '
         'head slightly tilted up, chest out. ')
GAPS = ('A clear empty green gap between the two figures (they must not touch), and an empty green margin on all sides – hair, hands and '
        'shoes fully inside the image. No floor, no shadow, no text other than the name on the sweater. ')


def stage(log=print):
    A.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    if not (A / 'stage.jpg').exists():
        log('Rysuję scenę…')
        im = mc.magnific_image(STAGE, [], aspect='16:9', res='2K').convert('RGB'); im.save(T / 'stage_raw.png')
        im.resize((1920, round(1920 * im.height / im.width)), Image.LANCZOS).save(A / 'stage.jpg', quality=86)
    if not (A / 'crowd.png').exists():
        log('Rysuję widzów…')
        raw = T / 'crowd_raw.png'; mc.magnific_image(CROWD, [], aspect='21:9', res='2K').save(raw)
        with tempfile.TemporaryDirectory() as d:
            cut(raw, d + '/c.png', 99999, 'green'); im = Image.open(d + '/c.png').convert('RGBA')
        bb = im.getbbox(); im = im.crop((0, bb[1], im.width, im.height))
        im.resize((1920, round(1920 * im.height / im.width)), Image.LANCZOS).save(A / 'crowd.png', optimize=True)
    log('scena gotowa')


def person(hid, log=print, force=False):
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    out = {'idle': P / f'{hid}_idle.png', 'sing': P / f'{hid}_sing.png'}
    meta_f = P / f'{hid}.json'
    if not force and meta_f.exists() and all(f.exists() for f in out.values()): return json.loads(meta_f.read_text())
    raw = T / f'{hid}_sheet_raw.png'
    if force or not raw.exists() or not sm.split_ok(raw, 2):
        master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
        prompt = ('Image 1 is our finished 3D character. ' + SHEET + mc.KEEP.replace('image 2', 'image 1') +
                  ' The face must look exactly like image 1. Modern Disney / Pixar 3D render style. ' + GAPS + mc.BG)
        sm.draw(prompt, [(master, 'image/png', 'Image 1: the finished character')], raw, 2, aspect='16:9', log=log)
    meta = sm.split(raw, out, H, log=log)
    meta_f.write_text(json.dumps(meta)); log(f'{hid}: pozy chóru gotowe')
    return meta


if __name__ == '__main__':
    for a in sys.argv[1:]:
        stage() if a == 'stage' else person(a)


# ---------------------------------------------------------------- piosenka: muzyka + osobne partie głosu (ElevenLabs Music)
# Każda partia to osobne nagranie z TYM SAMYM planem (te same sekcje i długości, 100 BPM, C-dur, C–G–Am–F) – wychodzą zgrane w czasie.
# Partie a cappella dodatkowo czyścimy rozdzieleniem na głos / instrumenty (model czasem dokłada podkład).
import re, unicodedata, urllib.request, uuid, zipfile, io, subprocess
from concurrent.futures import ThreadPoolExecutor

PARTS = ['lead', 'bass', 'back', 'harm', 'beat']           # kolejność wyboru: 3 osoby = pierwsze trzy partie, 4 = + drugi głos, 5 = + beatbox
GENRE = {'pop': ['modern Christmas pop', 'sleigh bells', 'piano', 'light drums', 'bass guitar'],
         'dance': ['Christmas dance pop', 'four-on-the-floor beat', 'funky bass', 'bright synth stabs', 'sleigh bells'],
         'funk': ['Christmas funk', 'groovy slap bass', 'warm Rhodes electric piano', 'wah guitar', 'sleigh bells'],
         'jazz': ['swing jazz Christmas', 'walking upright bass', 'brushed drums', 'brass section', 'sleigh bells'],
         'rock': ['Christmas rock', 'electric guitars', 'punchy drums', 'sleigh bells'],
         'klasyka': ['classic Christmas carol arrangement', 'strings and celesta', 'orchestral', 'sleigh bells']}
COMMON = ['100 BPM', 'key of C major', '4/4', 'chord progression C major, G major, A minor, F major, one chord per bar, repeated']
SECS = [('Intro', 4800), ('Verse', 9600), ('Chorus', 19200)]


def lyrics(firm):
    f = firm or 'cała rodzina'
    return (['Lampki lśnią i pada śnieg,', f'{f} śpiewa dziś dla was!'],
            ['Wesołych Świąt, klienci kochani!', 'I przyszłym też – czekamy na was!',
             'A byłym klientom… no dobra, też… choć mniej chętnie,', f'Wesołych Świąt – życzy {f}!'])


def _plan(part, genre, firm):
    v, c = lyrics(firm)
    P = {'inst': (GENRE[genre] + ['instrumental'], ['vocals', 'voice', 'choir'], [], []),
         'lead': (['a cappella', 'solo male lead vocal singing in Polish', 'dry studio recording', 'no instruments'],
                  ['instruments', 'drums', 'piano', 'backing vocals', 'choir', 'english lyrics'], v, c),
         'bass': (['a cappella', 'solo deep male bass voice singing "bam, bam, bam" rhythmically on the root note of each chord', 'doo-wop bass singer', 'dry studio recording', 'no instruments'],
                  ['instruments', 'drums', 'lead vocal', 'lyrics'], ['bam bam bam bam'] * 2, ['bam bam bam bam'] * 4),
         'back': (['a cappella', 'female backing vocals only', 'soft "uuu" and "aaa" harmonies holding the chords', 'dry studio recording', 'no instruments'],
                  ['instruments', 'drums', 'lead vocal', 'male voice'], ['uuu aaa'] * 2, ['uuu aaa'] * 4),
         'harm': (['a cappella', 'solo warm male baritone singing a second-voice harmony line "oooh, oooh" a third below the melody, long sustained notes following the chords', 'dry studio recording', 'no instruments'],
                  ['instruments', 'drums', 'lead vocal', 'female voice', 'lyrics'], ['oooh oooh'] * 2, ['oooh oooh'] * 4),
         'beat': (['a cappella', 'vocal percussion only', 'human beatbox mouth drums: "boom", "tss", "ka" on a steady groove', 'plus finger snaps on beats 2 and 4', 'dry studio recording'],
                  ['instruments', 'singing', 'melody', 'lyrics'], [], [])}
    pos, neg, lv, lc = P[part]
    lines = {'Intro': [], 'Verse': lv, 'Chorus': lc}
    return {'positive_global_styles': COMMON + pos + ([GENRE[genre][0] + ' feel'] if part != 'inst' else []), 'negative_global_styles': neg,
            'sections': [{'section_name': n, 'positive_local_styles': [], 'negative_local_styles': [], 'duration_ms': d, 'lines': lines[n]} for n, d in SECS]}


def _eleven(path, body=None, form=None):
    key = mc._key('ELEVENLABS_API_KEY', 'elevenlabs.key')
    if not key: raise RuntimeError('brak klucza ElevenLabs')
    if body is not None:
        req = urllib.request.Request('https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128', data=json.dumps(body).encode(),
                                     headers={'xi-api-key': key, 'Content-Type': 'application/json'})
    else:
        b = uuid.uuid4().hex
        data = (f'--{b}\r\nContent-Disposition: form-data; name="stem_variation_id"\r\n\r\ntwo_stems_v1\r\n--{b}\r\nContent-Disposition: form-data; '
                f'name="file"; filename="a.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n').encode() + form + f'\r\n--{b}--\r\n'.encode()
        req = urllib.request.Request('https://api.elevenlabs.io/v1/music/stem-separation?output_format=mp3_44100_128', data=data,
                                     headers={'xi-api-key': key, 'Content-Type': f'multipart/form-data; boundary={b}'})
    for t in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and t < 3: time.sleep(8 + t * 8); continue
            raise RuntimeError(f'ElevenLabs {e.code}: {e.read()[:200]}')


def song(firm, genre, n, log=print):
    """Zwraca ścieżkę (względem game/chor) z inst.mp3 + partiami dla n osób. Ta sama firma + gatunek = te same pliki."""
    genre = genre if genre in GENRE else 'pop'
    s = unicodedata.normalize('NFKD', (firm or 'rodzina').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    key = (re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:30] or 'rodzina') + '-' + genre
    d = A / 'song' / key; d.mkdir(parents=True, exist_ok=True)
    need = [p for p in ['inst'] + PARTS[:n] if not (d / f'{p}.mp3').exists()]

    def one(part):
        raw = d / f'_{part}_raw.mp3'
        if not raw.exists():
            log(f'   piosenka: nagrywamy {part}…'); raw.write_bytes(_eleven(None, body={'composition_plan': _plan(part, genre, firm)}))
        src = raw
        if part in ('lead', 'bass', 'back', 'harm'):            # czysty głos (bez podkładu, który model czasem dokłada)
            z = zipfile.ZipFile(io.BytesIO(_eleven(None, form=raw.read_bytes())))
            src = d / f'_{part}_voc.mp3'; src.write_bytes(z.read(next(x for x in z.namelist() if x.startswith('vocals'))))
        lufs = {'inst': -20, 'harm': -21, 'beat': -21}.get(part, -19)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(src), '-af', f'loudnorm=I={lufs}:TP=-2', '-ar', '44100', '-b:a', '128k', str(d / f'{part}.mp3')], check=True)
        return part
    with ThreadPoolExecutor(2) as ex: list(ex.map(one, need))      # ElevenLabs: maks. 2 naraz
    return f'assets/song/{key}/'


STAGE_ORDER = ['bass', 'beat', 'lead', 'back', 'harm']     # ustawienie na scenie od lewej (główny wokal w środku)


def make_chor(card_id, people, firm='', genre='pop', log=print, step=None, selftest=False):
    """people: [(imię, id osoby)] 3–5 osób w kolejności partii PARTS."""
    import time as _t
    step = step or (lambda *a: None); t0 = _t.time()
    people = people[:5]; n = len(people)
    step(5, 'Ustawiamy chór na scenie i nagrywamy piosenkę…', 95, 150)
    with ThreadPoolExecutor(3) as ex:
        fs = ex.submit(song, firm, genre, n, log)
        list(ex.map(lambda p: person(p[1], log), people))
        path = fs.result()
    singers = [{'name': nm, 'id': hid, 'part': PARTS[i]} for i, (nm, hid) in enumerate(people)]
    singers.sort(key=lambda s: STAGE_ORDER.index(s['part']))
    real = next((h for _, h in people if h not in ('mikolaj', 'mikolajka')), people[0][1])
    card = {'id': card_id, 'game': 'chor', 'name': people[0][0], 'people': [nm for nm, _ in people], 'chor2': singers,
            'firm': (firm or '').strip()[:40], 'genre': genre, 'song': path, 'ai': True,
            'life': f'cards/{real}/life_icon.png', 'meta': {'seconds': round(_t.time() - t0)}}
    dd = mc.GAME / 'cards' / card_id; dd.mkdir(parents=True, exist_ok=True)
    (dd / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'chor'}


# ---------------------------------------------------------------- piosenka v2: JEDNO nagranie, każdy śpiewa swoją linijkę (kobiety kobiecym, mężczyźni męskim głosem),
# na końcu refren wszyscy razem. Sekcje mają stałe długości – wiemy co do ułamka sekundy, kiedy śpiewa kto. Głos oddzielamy od muzyki
# (rozdzielenie na 2 ścieżki) i w grze wyciszamy linijkę osoby, która „nie śpiewa”.
LINES = ['Lampki lśnią, świąteczny czas,', '{f} śpiewa dziś dla was!',
         'Wesołych Świąt, klienci kochani,', 'i przyszłym też – na was czekamy!',
         'A byłym klientom? Też życzymy szczęścia!', 'Ale, nie ukrywajmy – trochę mniej chętnie!']
INTRO, LINE, CHORUS, OUTRO = 4800, 4800, 9600, 4800


def female(name):
    n = (name or '').strip().lower()
    return n.endswith('a') and n not in ('kuba', 'barnaba', 'bonawentura', 'kosma', 'jarema', 'żenia', 'zenia', 'sasza', 'misza', 'kola', 'kostia', 'wania', 'wowa', 'jura', 'saszka') or n in ('mikołajka',)


def plan2(firm, genre, voices):
    f = firm or 'cała rodzina'; lines = [l.replace('{f}', f) for l in LINES]
    sec = [{'section_name': 'Intro', 'positive_local_styles': ['instrumental intro'], 'negative_local_styles': ['vocals'], 'duration_ms': INTRO, 'lines': []}]
    for i, (v, l) in enumerate(zip(voices, lines)):
        who = {'F': ['solo female vocal, warm woman voice'], 'M': ['solo male vocal, warm man voice']}.get(v, ['solo lead vocal'])
        sec.append({'section_name': f'Solo {i + 1}', 'positive_local_styles': who + ['one singer only'],
                    'negative_local_styles': {'F': ['male voice'], 'M': ['female voice']}.get(v, []) + ['choir', 'duet'], 'duration_ms': LINE, 'lines': [l]})
    hook = ['Wesołych Świąt, Wesołych Świąt,', f'życzy {f} – Wesołych Świąt!']
    sec += [{'section_name': 'Chorus', 'positive_local_styles': ['all singers together', 'male and female voices in harmony', 'big festive chorus'],
             'negative_local_styles': [], 'duration_ms': CHORUS, 'lines': hook},
            {'section_name': 'Chorus 2', 'positive_local_styles': ['all singers together', 'male and female voices in harmony', 'bigger, final'],
             'negative_local_styles': [], 'duration_ms': CHORUS, 'lines': hook},
            {'section_name': 'Outro', 'positive_local_styles': ['final chord', 'sleigh bells'], 'negative_local_styles': ['vocals'], 'duration_ms': OUTRO, 'lines': []}]
    styles = GENRE.get(genre, GENRE['pop']) + ['Christmas song', 'sung in Polish', 'clear Polish diction', '100 BPM']
    return {'positive_global_styles': styles, 'negative_global_styles': ['english lyrics', 'children choir'], 'sections': sec}, lines


def song2(firm, genre, log=print):
    """Dwie wersje tej samej piosenki (ten sam seed i plan): śpiewa mężczyzna / śpiewa kobieta. Każdą rozdzielamy na głos i muzykę.
    W grze linijka osoby bierze głos jej płci; refren = oba głosy razem. Zwraca (ścieżka względem game/chor, linijki, okna linijek, okno refrenu)."""
    genre = genre if genre in GENRE else 'pop'
    s = unicodedata.normalize('NFKD', (firm or 'rodzina').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    key = (re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:30] or 'rodzina') + f'-{genre}-' + hashlib.md5('|'.join(LINES).encode()).hexdigest()[:6]   # nowy tekst = nowa piosenka
    d = A / 'song2' / key; d.mkdir(parents=True, exist_ok=True)
    plan0, lines = plan2(firm, genre, '?' * len(LINES))

    def one(v):
        if (d / f'voc_{v}.mp3').exists() and (v == 'F' or (d / 'inst.mp3').exists()): return
        plan = json.loads(json.dumps(plan0))
        plan['positive_global_styles'] += ['male lead vocals, warm baritone man voice' if v == 'M' else 'female lead vocals, warm woman voice']
        plan['negative_global_styles'] += ['female voice' if v == 'M' else 'male voice']
        raw = d / f'_{v}_raw.mp3'
        if not raw.exists():
            log(f'   piosenka: nagrywamy wersję {"męską" if v == "M" else "kobiecą"}…'); raw.write_bytes(_eleven(None, body={'composition_plan': plan, 'seed': 4242}))
        z = zipfile.ZipFile(io.BytesIO(_eleven(None, form=raw.read_bytes())))
        for nm in z.namelist():
            if nm.startswith('vocals'): (d / f'voc_{v}.mp3').write_bytes(z.read(nm))
            elif v == 'M': (d / 'inst.mp3').write_bytes(z.read(nm))
    with ThreadPoolExecutor(2) as ex: list(ex.map(one, 'MF'))
    t, times = INTRO, []
    for _ in lines: times.append([t / 1000, (t + LINE) / 1000]); t += LINE
    return f'assets/song2/{key}/', lines, times, [t / 1000, (t + 2 * CHORUS) / 1000]


def make_chor2(card_id, people, firm='', genre='pop', log=print, step=None, selftest=False):
    """people: [(imię, id osoby)] 3–5 osób. Jedna piosenka na firmę i skład głosów (solista = osoba 1, chórek = osoba 2), wszyscy śpiewają."""
    import time as _t
    step = step or (lambda *a: None); t0 = _t.time(); people = people[:5]
    combo = ''.join('F' if female(nm) else 'M' for nm, _ in people[:2])
    step(5, 'Ustawiamy chór na scenie i nagrywamy piosenkę…', 95, 120)
    def poses(p):
        person(p[1], log)
        if not (T / f'{p[1]}_mouth_raw.png').exists(): mouth_sing(p[1], log)     # „śpiewa” = ta sama póza, tylko otwarte usta
    with ThreadPoolExecutor(3) as ex:
        fs = ex.submit(song3b, firm, combo, log)
        list(ex.map(poses, people))
        path, win = fs.result()
    singers = [{'name': nm, 'id': hid} for nm, hid in people]
    real = next((h for _, h in people if h not in ('mikolaj', 'mikolajka')), people[0][1])
    card = {'id': card_id, 'game': 'chor', 'name': people[0][0], 'people': [nm for nm, _ in people], 'chor3': singers,
            'firm': (firm or '').strip()[:40], 'song': path, 'ai': True, 'life': f'cards/{real}/life_icon.png', 'meta': {'seconds': round(_t.time() - t0)}}
    dd = mc.GAME / 'cards' / card_id; dd.mkdir(parents=True, exist_ok=True)
    (dd / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'chor'}


# ---------------------------------------------------------------- piosenka v3 (stały skład, bez wyboru gatunku):
#  1 główny wokal, 2 chórek (odpowiada echem w przerwach – rozdzielamy czasem), 3 kontrabas, 4 klawisze, 5 gitara.
#  Dwie wersje (głos męski / kobiecy, ten sam seed). Wersję męską dzielimy na 6 ścieżek (bas, pianino, gitara, perkusja, reszta, głos),
#  z kobiecej bierzemy sam głos. W grze: linijka solisty = głos jego płci, echo chórku = głos płci osoby nr 2.
ROLES = ['lead', 'back', 'bass', 'keys', 'guitar']
V3 = [('Intro', 4800, None, []),
      ('Lead 1', 4800, 'lead', ['Lampki lśnią i pada śnieg – {f} śpiewa dla was!']),
      ('Echo 1', 4800, 'back', ['Śpiewa dla was!']),
      ('Lead 2', 4800, 'lead', ['Klientom kochanym i przyszłym też – czekamy na was!']),
      ('Echo 2', 4800, 'back', ['Czekamy na was!']),
      ('Lead 3', 4800, 'lead', ['A byłym… no dobra, też – choć mniej chętnie!']),
      ('Echo 3', 4800, 'back', ['Choć mniej chętnie!']),
      ('Chorus', 9600, 'all', ['Wesołych Świąt, Wesołych Świąt,', 'życzy {f} – Wesołych Świąt!']),
      ('Chorus 2', 9600, 'all', ['Wesołych Świąt, Wesołych Świąt,', 'życzy {f} – Wesołych Świąt!']),
      ('Outro', 4800, None, [])]
STYLE3 = ['joyful Christmas pop song', 'upright double bass', 'piano', 'acoustic guitar', 'sleigh bells', 'light brushed drums', '100 BPM', 'key of C major',
          'sung in Polish', 'clear Polish diction', 'call and response']


def plan3(firm, v):
    f = firm or 'cała rodzina'
    who = 'male' if v == 'M' else 'female'
    sec = []
    for name, ms, kind, lines in V3:
        pos, neg = {None: (['instrumental'], ['vocals']),
                    'lead': ([f'solo {who} lead vocal only'], ['backing vocals', 'choir']),
                    'back': ([f'{who} backing vocals group answering like an echo, harmonies'], ['lead vocal']),
                    'all': ([f'lead and {who} backing vocals together', 'big festive chorus'], [])}[kind]
        sec.append({'section_name': name, 'positive_local_styles': pos, 'negative_local_styles': neg, 'duration_ms': ms,
                    'lines': [l.replace('{f}', f) for l in lines]})
    return {'positive_global_styles': STYLE3 + [f'{who} vocals, warm {"man" if v == "M" else "woman"} voice'],
            'negative_global_styles': ['english lyrics', 'children choir', 'female voice' if v == 'M' else 'male voice'], 'sections': sec}


def _sep6(raw):
    key = mc._key('ELEVENLABS_API_KEY', 'elevenlabs.key'); b = uuid.uuid4().hex
    data = (f'--{b}\r\nContent-Disposition: form-data; name="stem_variation_id"\r\n\r\nsix_stems_v1\r\n--{b}\r\nContent-Disposition: form-data; '
            f'name="file"; filename="a.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n').encode() + raw + f'\r\n--{b}--\r\n'.encode()
    req = urllib.request.Request('https://api.elevenlabs.io/v1/music/stem-separation?output_format=mp3_44100_128', data=data,
                                 headers={'xi-api-key': key, 'Content-Type': f'multipart/form-data; boundary={b}'})
    for t in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r: return zipfile.ZipFile(io.BytesIO(r.read()))
        except urllib.error.HTTPError as e:
            if e.code == 429 and t < 3: time.sleep(8 + t * 8); continue
            raise RuntimeError(f'ElevenLabs {e.code}: {e.read()[:200]}')


def song3(firm, log=print):
    s = unicodedata.normalize('NFKD', (firm or 'rodzina').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    key = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:30] or 'rodzina'
    d = A / 'song3' / key; d.mkdir(parents=True, exist_ok=True)

    def one(v):
        raw = d / f'_{v}_raw.mp3'
        if not raw.exists():
            log(f'   piosenka: nagrywamy wersję {"męską" if v == "M" else "kobiecą"}…'); raw.write_bytes(_eleven(None, body={'composition_plan': plan3(firm, v), 'seed': 4242}))
        if v == 'F':
            if not (d / 'voc_F.mp3').exists():
                z = zipfile.ZipFile(io.BytesIO(_eleven(None, form=raw.read_bytes())))
                (d / 'voc_F.mp3').write_bytes(z.read(next(x for x in z.namelist() if x.startswith('vocals'))))
            return
        if all((d / f).exists() for f in ('voc_M.mp3', 'bass.mp3', 'keys.mp3', 'guitar.mp3', 'base.mp3')): return
        z = _sep6(raw.read_bytes()); names = {x.split('.')[0]: x for x in z.namelist()}
        for src, dst in [('vocals', 'voc_M'), ('bass', 'bass'), ('piano', 'keys'), ('guitar', 'guitar'), ('drums', '_drums'), ('other', '_other')]:
            (d / f'{dst}.mp3').write_bytes(z.read(names[src]))
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(d / '_drums.mp3'), '-i', str(d / '_other.mp3'), '-filter_complex', 'amix=inputs=2:normalize=0',
                        '-b:a', '160k', str(d / 'base.mp3')], check=True)
    with ThreadPoolExecutor(2) as ex: list(ex.map(one, 'MF'))
    t, win = 0, []
    for name, ms, kind, lines in V3:
        if kind: win.append({'kind': kind, 'a': t / 1000, 'b': (t + ms) / 1000, 'text': ' '.join(lines).replace('{f}', firm or 'cała rodzina')})
        t += ms
    return f'assets/song3/{key}/', win


INSTR = {
 'bass': ('playing a big wooden upright double bass (contrabass) standing on the floor beside them, left hand on the neck, right hand plucking the strings',
          'resting: both hands holding the double bass by the neck, smiling, not playing',
          'playing with groove: plucking the strings, body swaying, head nodding, big happy smile'),
 'keys': ('playing a red electric keyboard (stage piano) on a black stand in front of them at hip height, seen from the front and slightly above so the keys are visible',
          'resting: hands lifted just above the keys, smiling, not playing',
          'playing: both hands pressing the keys, leaning in with joy, eyes half closed'),
 'bells': ('playing Christmas percussion: a big ring of golden sleigh bells in one hand and a small hand drum (tambourine) in the other',
           'resting: holding the sleigh bells and the tambourine still, smiling, not playing',
           'playing: shaking the sleigh bells high and hitting the tambourine, dancing with joy'),
 'guitar': ('playing a warm brown acoustic guitar held across the body with a strap',
            'resting: holding the guitar, hands still, smiling, not playing',
            'playing: strumming the strings, body moving to the rhythm, big happy smile'),
}


def player(hid, role, log=print, force=False):
    """Pozy muzyka: <id>_<rola>_idle.png / _play.png (rola: bass | keys | guitar)."""
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    out = {'idle': P / f'{hid}_{role}_idle.png', 'play': P / f'{hid}_{role}_play.png'}
    if not force and all(f.exists() for f in out.values()): return
    raw = T / f'{hid}_{role}_sheet_raw.png'
    if force or not raw.exists() or not sm.split_ok(raw, 2):
        what, a, b = INSTR[role]
        sheet = ('Make a CHARACTER SHEET: the SAME character drawn TWO times side by side, both FULL BODY from head to shoes (the instrument fully '
                 f'visible too), standing on a Christmas concert stage, {what}. Both drawings the same size and scale, feet at the same height, the same '
                 f'instrument. LEFT: {a}. RIGHT: {b}. ')
        prompt = ('Image 1 is our finished 3D character. ' + sheet + mc.KEEP.replace('image 2', 'image 1') +
                  ' The face must look exactly like image 1. Modern Disney / Pixar 3D render style. ' + GAPS + mc.BG)
        master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
        sm.draw(prompt, [(master, 'image/png', 'Image 1: the finished character')], raw, 2, aspect='16:9', log=log)
    sm.split(raw, out, H, log=log); log(f'{hid}: pozy {role} gotowe')


# ---- v3b: JEDNO nagranie na skład głosów (np. „MF” = solista mężczyzna, chórek kobiety) – jedna tonacja, jedno wykonanie.
#      Gdzie kto śpiewa, czytamy z samej ścieżki głosu (frazy oddzielone ciszą) – model bywa przesunięty względem planu.
def plan3b(firm, combo):
    lv, bv = ('male' if combo[0] == 'M' else 'female'), ('male' if combo[1] == 'M' else 'female')
    f = firm or 'cała rodzina'; sec = []
    for name, ms, kind, lines in V3:
        pos, neg = {None: (['instrumental'], ['vocals']),
                    'lead': ([f'solo {lv} lead vocal only'], ['backing vocals', 'choir']),
                    'back': ([f'{bv} backing vocals group answering like an echo, harmonies'], ['lead vocal']),
                    'all': ([f'{lv} lead with {bv} backing vocals together', 'big festive chorus'], [])}[kind]
        sec.append({'section_name': name, 'positive_local_styles': pos, 'negative_local_styles': neg, 'duration_ms': ms,
                    'lines': [l.replace('{f}', f) for l in lines]})
    glob = STYLE3 + [f'{lv} lead vocalist', f'{bv} backing vocalists']
    return {'positive_global_styles': glob, 'negative_global_styles': ['english lyrics', 'children choir'], 'sections': sec}


def phrases(mp3, gap=.45, thr=.1):
    """Frazy śpiewu w ścieżce głosu: [(start, koniec)] w sekundach."""
    import numpy as np
    pcm = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(mp3), '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True, check=True).stdout
    y = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768; hop = 400                # 50 ms
    rms = np.sqrt(np.convolve(y ** 2, np.ones(hop) / hop, 'same')[::hop]); on = rms > rms.max() * thr
    seg, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and (on[j] or (j + int(gap / .05) < len(on) and on[j:j + int(gap / .05)].any())): j += 1
            if (j - i) * .05 > .5: seg.append([round(i * .05, 2), round(j * .05, 2)])
            i = j
        else: i += 1
    return seg


def windows(segs, firm):
    """Kolejne frazy: solista, chórek, solista, chórek, solista, chórek; reszta = refren wszyscy razem."""
    texts = [l for _, _, k, l in V3 if k]; kinds = [k for _, _, k, _ in V3 if k]
    f = firm or 'cała rodzina'; win = []
    for i, (a, b) in enumerate(segs):
        k = kinds[i] if i < 6 else 'all'; txt = ' '.join(texts[min(i, 6)]).replace('{f}', f)
        if k == 'all' and win and win[-1]['kind'] == 'all' and a - win[-1]['b'] < 3: win[-1]['b'] = b
        else: win.append({'kind': k, 'a': max(0, a - .15), 'b': b + .2, 'text': txt})
    return win


def song3b(firm, combo, log=print):
    s = unicodedata.normalize('NFKD', (firm or 'rodzina').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    key = (re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:30] or 'rodzina') + '-' + combo
    d = A / 'song3' / key; d.mkdir(parents=True, exist_ok=True)
    raw = d / '_raw.mp3'
    if not raw.exists():
        log('   piosenka: nagrywamy…'); raw.write_bytes(_eleven(None, body={'composition_plan': plan3b(firm, combo), 'seed': 4242}))
    if not all((d / f).exists() for f in ('voc.mp3', 'bass.mp3', 'keys.mp3', 'guitar.mp3', 'base.mp3')):
        z = _sep6(raw.read_bytes()); names = {x.split('.')[0]: x for x in z.namelist()}
        for src, dst in [('vocals', 'voc'), ('bass', 'bass'), ('piano', 'keys'), ('guitar', 'guitar'), ('drums', '_drums'), ('other', '_other')]:
            (d / f'{dst}.mp3').write_bytes(z.read(names[src]))
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(d / '_drums.mp3'), '-i', str(d / '_other.mp3'), '-filter_complex', 'amix=inputs=2:normalize=0',
                        '-b:a', '160k', str(d / 'base.mp3')], check=True)
    wf = d / 'windows.json'
    if not wf.exists(): wf.write_text(json.dumps(windows(phrases(d / 'voc.mp3'), firm), ensure_ascii=False, indent=1))
    return f'assets/song3/{key}/', json.loads(wf.read_text())


# ---- „śpiewa” = TA SAMA póza co „idle”, tylko otwarte usta: edycja rysunku idle, a do idle wklejamy wyłącznie głowę z wyniku
MOUTH = ('Image 1 is a finished 3D character on a green background. Return EXACTLY the same image – same pose, same body, same hands, same '
         'songbook, same head angle and direction of the gaze, same framing, same position and size, same green background – with ONE change only: '
         'the character is SINGING: mouth open in a round, joyful "O" shape as if singing a long note (teeth and tongue slightly visible), '
         'eyebrows slightly raised. Do not move or turn the head. Change nothing else.')


def mouth_sing(hid, log=print, force=False):
    import numpy as np
    idle_f, out = P / f'{hid}_idle.png', P / f'{hid}_sing.png'
    raw = T / f'{hid}_mouth_raw.png'
    idle = Image.open(idle_f).convert('RGBA')
    Wc, Hc = 864, 1536; s = 1300 / idle.height                                  # płótno 9:16, postać na środku
    fig = idle.resize((round(idle.width * s), 1300), Image.LANCZOS); ox, oy = (Wc - fig.width) // 2, 118
    canvas = Image.new('RGB', (Wc, Hc), (0, 255, 0)); canvas.paste(fig, (ox, oy), fig)
    if force or not raw.exists():
        mc.magnific_image(MOUTH, [(canvas, 'image/png', 'Image 1: the character')], aspect='9:16').save(raw)
    res = Image.open(raw).convert('RGB').resize((Wc, Hc), Image.LANCZOS)
    a = np.asarray(canvas).astype(np.float32); b = np.asarray(res).astype(np.float32)
    # głowa: górne ~20% postaci; dopasowanie przesunięcia (model czasem minimalnie przesuwa kadr)
    bb = fig.getbbox(); hx0, hy0, hx1 = ox + bb[0], oy + bb[1], ox + bb[2]; hy1 = oy + bb[1] + int((bb[3] - bb[1]) * .2)
    best, bo = 1e18, (0, 0)
    ref = a[hy0:hy1, hx0:hx1]
    for dy in range(-24, 25, 2):
        for dx in range(-24, 25, 2):
            seg = b[hy0 + dy:hy1 + dy, hx0 + dx:hx1 + dx]
            if seg.shape != ref.shape: continue
            e = ((seg - ref) ** 2).mean()
            if e < best: best, bo = e, (dx, dy)
    dx, dy = bo
    shifted = Image.fromarray(np.roll(np.roll(b, -dy, 0), -dx, 1).astype(np.uint8))
    cs = mc.chroma_key(shifted).convert('RGBA')
    # maska: tylko głowa (miękkie przejście), reszta z idle
    m = Image.new('L', (Wc, Hc), 0); from PIL import ImageDraw, ImageFilter
    cx, cy = (hx0 + hx1) / 2, (hy0 + hy1) / 2; rx, ry = (hx1 - hx0) * .42, (hy1 - hy0) * .62
    ImageDraw.Draw(m).ellipse((cx - rx, cy - ry + (hy1 - hy0) * .15, cx + rx, cy + ry + (hy1 - hy0) * .15), fill=255); m = m.filter(ImageFilter.GaussianBlur(10))
    base = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0)); base.paste(fig, (ox, oy), fig)
    comp = Image.composite(cs, base, m)
    comp = comp.crop((ox, oy, ox + fig.width, oy + fig.height)).resize(idle.size, Image.LANCZOS)
    comp.save(out, optimize=True); log(f'{hid}: usta śpiewają (przesunięcie {bo}, błąd {best:.0f})')


# ---- muzycy: jeden rysunek z instrumentem + drugi kadr (edycja: TYLKO dłonie inaczej) – w grze kadry na zmianę, gdy gra jego ścieżka
PLAY = {
 'keys': ('playing a SMALL red keytar (a compact portable synthesizer, about as long as an arm) worn on a strap across the body like a guitar, '
          'left hand on the short neck, right hand on the small keyboard, smiling, playing with joy – no stand, no big piano',
          'the right hand pressing different keys a bit further along the small keyboard and the left hand slightly moved on the neck, as in the next moment of playing'),
 'bells': ('standing firmly and steadily on BOTH feet, feet shoulder-width apart, both shoes flat on the ground, no leg raised; holding a ring of golden Christmas sleigh bells '
           '(jingle bells on a red leather strap) in EACH hand: the right hand raised up high above the shoulder with the BIG ring, the left hand down low by the hip with a SMALLER ring, '
           'smiling with joy',
           'the next moment of shaking: each hand keeps gripping its own ring of sleigh bells firmly in the palm, and each hand ROTATES at the wrist together with its ring – the raised hand turns so its ring swings clearly to the LEFT and the raised arm goes a little higher; the lowered hand also turns so its ring swings clearly to the RIGHT. The rings never leave the hands and never switch hands; legs, feet, body and face unchanged'),
 'bass': ('standing next to a big wooden upright double bass (contrabass) that stands on the floor, left hand on the neck, right hand plucking the strings, '
          'smiling, playing with groove',
          'the right (plucking) hand moved a bit lower on the strings and the left hand a bit higher on the neck, as in the next moment of playing'),
}


MORE = {'bells': [('c', 'the next moment of shaking: each hand keeps gripping its own ring of sleigh bells firmly in the palm, and each hand ROTATES at the wrist together with its ring – '
                         'the raised hand turns so its ring swings clearly to the RIGHT and the raised arm goes a little lower; the lowered hand also turns so its ring swings clearly to the LEFT. '
                         'The rings never leave the hands and never switch hands; legs, feet, body and face unchanged')]}


def player2(hid, role, log=print, force=False, name=''):
    import numpy as np
    P.mkdir(parents=True, exist_ok=True); T.mkdir(parents=True, exist_ok=True)
    o1, o2 = P / f'{hid}_{role}_a.png', P / f'{hid}_{role}_b.png'
    if not force and o1.exists() and o2.exists() and all((P / f'{hid}_{role}_{t}.png').exists() for t, _ in MORE.get(role, [])): return
    what, move = PLAY[role]
    r1, r2 = T / f'{hid}_{role}_a_raw.png', T / f'{hid}_{role}_b_raw.png'
    master = Image.open(mc.ROOT / 'studio' / 'work' / hid / 'master.png').convert('RGB')
    if force or not r1.exists():
        nm = (name or '').strip().upper()
        tag = (f' The sweater has the name "{nm}" knitted in big white letters across the chest, like the other singers.' if nm and hid not in ('mikolaj', 'mikolajka') else '')
        prompt = ('Image 1 is our finished 3D character. Draw this exact character FULL BODY from head to shoes, the whole instrument visible, ' + what + '.' + tag + ' '
                  + mc.KEEP.replace('image 2', 'image 1') + ' The face must look exactly like image 1. Modern Disney / Pixar 3D render style. '
                  'An empty green margin on all sides – nothing touching the image edges. No floor, no shadow, no text other than the name on the sweater. ' + mc.BG)
        mc.magnific_image(prompt, [(master, 'image/png', 'Image 1: the finished character')], aspect='3:4').save(r1)
    a = Image.open(r1).convert('RGB')
    if force or not r2.exists():
        edit = ('Image 1 is a finished 3D character playing an instrument on a green background. Return EXACTLY the same image – same body, same head, same face, '
                'same instrument in the same place, same framing, size and green background – with ONE change only: ' + move + '. Change nothing else.')
        mc.magnific_image(edit, [(a, 'image/png', 'Image 1: the character')], aspect='3:4').save(r2)
    A_ = np.asarray(a).astype(np.float32)
    def align(raw):
        B_ = np.asarray(Image.open(raw).convert('RGB').resize(a.size, Image.LANCZOS)).astype(np.float32)
        best, bo = 1e18, (0, 0)
        for dy in range(-20, 21, 2):
            for dx in range(-20, 21, 2):
                e = ((np.roll(np.roll(B_, -dy, 0), -dx, 1)[40:-40, 40:-40] - A_[40:-40, 40:-40]) ** 2).mean()
                if e < best: best, bo = e, (dx, dy)
        return Image.fromarray(np.roll(np.roll(B_, -bo[1], 0), -bo[0], 1).astype(np.uint8))
    frames = [(a, o1), (align(r2), o2)]
    for tag, mv in MORE.get(role, []):                   # dodatkowe kadry rąk (np. dzwonki wysoko / nisko)
        rr = T / f'{hid}_{role}_{tag}_raw.png'
        if force or not rr.exists():
            edit = ('Image 1 is a finished 3D character playing an instrument on a green background. Return EXACTLY the same image – same body, same legs and shoes in the same place, '
                    'same head, same face, same framing, size and green background – with ONE change only: ' + mv + '. Change nothing else.')
            mc.magnific_image(edit, [(a, 'image/png', 'Image 1: the character')], aspect='3:4').save(rr)
        frames.append((align(rr), P / f'{hid}_{role}_{tag}.png'))
    keyed = [(mc.chroma_key(im), o) for im, o in frames]
    bbs = [k.getbbox() for k, _ in keyed]
    box = (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))
    s = H / (box[3] - box[1])
    for k, o in keyed:
        k.crop(box).resize((round((box[2] - box[0]) * s), H), Image.LANCZOS).save(o, optimize=True)
    log(f'{hid}: muzyk {role} gotowy ({len(keyed)} kadry)')



# ---- skład v4 (obecny): 1–2 soliści na zmianę (głos swojej płci), 3 chórek w refrenie, 4 klawisze (keytar), 5 kontrabas
def _mix4(d):
    """Ścieżki zespołu: klawisze + bas (osoba 4), dzwonki i perkusja (osoba 5), reszta (gitara) – zawsze."""
    def mix(srcs, out):
        args = sum((['-i', str(d / f'stem_{x}.mp3')] for x in srcs), [])
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args, '-filter_complex', f'amix=inputs={len(srcs)}:normalize=0', '-b:a', '160k', str(d / out)], check=True)
    mix(['piano', 'bass'], 'keysbass.mp3'); mix(['drums', 'other'], 'bells.mp3'); mix(['guitar'], 'rest.mp3')


def song4(firm, log=print):
    path, lines, times, chorus = song2(firm, 'pop', log)
    d = mc.GAME / 'chor' / path
    if not (d / 'stem_drums.mp3').exists():
        z = _sep6((d / '_M_raw.mp3').read_bytes()); names = {x.split('.')[0]: x for x in z.namelist()}
        for k in names: (d / f'stem_{k}.mp3').write_bytes(z.read(names[k]))
    if not all((d / f).exists() for f in ('keysbass.mp3', 'bells.mp3', 'rest.mp3')): _mix4(d)
    times, chorus = real_times(d, times, chorus)
    return path, times, chorus


def real_times(d, times, chorus):
    """Granice linijek z prawdziwych pauz w wokalu (wersja M i F): w ±1.5 s wokół granicy z planu bierzemy środek najdłuższej ciszy.
    Dzięki temu koniec cudzej linijki nie trafia do następnego śpiewaka."""
    def env(f):
        raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(f), '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; n = len(a) // 80
        r = np.sqrt((a[:n * 80].reshape(n, 80) ** 2).mean(1)); return r / (r.max() or 1)
    import numpy as np
    M, F = env(d / 'voc_M.mp3'), env(d / 'voc_F.mp3'); n = min(len(M), len(F)); v = np.maximum(M[:n], F[:n])
    v = np.convolve(v, np.ones(8) / 8, 'same'); quiet = v < .08
    def cut(b):
        lo, hi = max(0, int((b - 1.5) * 100)), min(n, int((b + 1.5) * 100)); best, run, st = None, 0, None
        for i in range(lo, hi + 1):
            if i < hi and quiet[i]:
                if st is None: st = i
            elif st is not None:
                if i - st > run: run, best = i - st, (st + i) / 2
                st = None
        return round(best / 100, 2) if best is not None else b
    bounds = [cut(b) for b in [t[1] for t in times]]          # koniec każdej linijki = początek następnej / refrenu
    new = [[times[0][0], bounds[0]]] + [[bounds[i - 1], bounds[i]] for i in range(1, len(times))]
    last = np.nonzero(v > .08)[0]; end = round(last[-1] / 100 + .4, 2) if len(last) else chorus[1]
    return new, [bounds[-1], max(end, bounds[-1] + 3)]


def make_chor4(card_id, people, firm='', log=print, step=None, selftest=False):
    import time as _t
    step = step or (lambda *a: None); t0 = _t.time(); people = people[:5]
    if len(people) < 4: people.append(('Mikołaj', 'mikolaj'))          # brakujących muzyków grają nasi: Mikołaj (klawisze), Mikołajka (dzwonki)
    if len(people) < 5: people.append(('Mikołajka', 'mikolajka'))
    roles = ['lead', 'lead2', 'back', 'keys', 'bells'][:len(people)]
    step(5, 'Ustawiamy zespół na scenie i nagrywamy piosenkę…', 95, 150)
    def poses(pr):
        (nm, hid), role = pr
        if role in ('keys', 'bells'): player2(hid, role, log, name=nm); player_mouth(hid, role, log)   # muzyk też śpiewa w refrenie
        else:
            person(hid, log)
            if not (T / f'{hid}_mouth_raw.png').exists(): mouth_sing(hid, log)
    with ThreadPoolExecutor(3) as ex:
        fs = ex.submit(song4, firm, log)
        list(ex.map(poses, zip(people, roles)))
        path, times, chorus = fs.result()
    band = [{'name': nm, 'id': hid, 'voice': 'F' if female(nm) else 'M'} for nm, hid in people]
    real = next((h for _, h in people if h not in ('mikolaj', 'mikolajka')), people[0][1])
    card = {'id': card_id, 'game': 'chor', 'name': people[0][0], 'people': [nm for nm, _ in people], 'chor4': band,
            'firm': (firm or '').strip()[:40], 'song': path, 'times': times, 'chorus': chorus, 'ai': True,
            'lines': [l.replace('{f}', (firm or 'cała rodzina').strip()[:40]) for l in LINES],
            'life': f'cards/{real}/life_icon.png', 'meta': {'seconds': round(_t.time() - t0)}}
    dd = mc.GAME / 'cards' / card_id; dd.mkdir(parents=True, exist_ok=True)
    (dd / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'game': 'chor'}


def player_mouth(hid, role, log=print, force=False):
    """Muzyk śpiewa w refrenie: jedna edycja kadru _a (tylko otwarte usta) → łatka z samymi ustami (maska z różnicy obrazów),
    w grze kładziona na dowolny kadr z instrumentem (głowa jest w nich ta sama)."""
    import numpy as np
    from PIL import ImageDraw, ImageFilter
    src, out, raw = P / f'{hid}_{role}_a.png', P / f'{hid}_{role}_mouth.png', T / f'{hid}_{role}_mouth_raw.png'
    if out.exists() and not force: return
    fr = Image.open(src).convert('RGBA'); Wc, Hc = 864, 1536; s = 1300 / fr.height
    fig = fr.resize((round(fr.width * s), 1300), Image.LANCZOS)
    if fig.width > Wc - 40: s2 = (Wc - 40) / fig.width; fig = fig.resize((Wc - 40, round(1300 * s2)), Image.LANCZOS)
    ox, oy = (Wc - fig.width) // 2, (Hc - fig.height) // 2
    canvas = Image.new('RGB', (Wc, Hc), (0, 255, 0)); canvas.paste(fig, (ox, oy), fig)
    if force or not raw.exists():
        prompt = MOUTH.replace('same songbook', 'same instrument in the same place')
        mc.magnific_image(prompt, [(canvas, 'image/png', 'Image 1: the character')], aspect='9:16').save(raw)
    a = np.asarray(canvas).astype(np.float32); b = np.asarray(Image.open(raw).convert('RGB').resize((Wc, Hc), Image.LANCZOS)).astype(np.float32)
    best, bo = 1e18, (0, 0)
    for dy in range(-24, 25, 2):
        for dx in range(-24, 25, 2):
            e = ((np.roll(np.roll(b, -dy, 0), -dx, 1)[60:-60:2, 60:-60:2] - a[60:-60:2, 60:-60:2]) ** 2).mean()
            if e < best: best, bo = e, (dx, dy)
    bs = np.roll(np.roll(b, -bo[1], 0), -bo[0], 1)
    alpha = np.zeros((Hc, Wc), np.float32); alpha[oy:oy + fig.height, ox:ox + fig.width] = np.asarray(fig)[:, :, 3] / 255
    d = (np.abs(bs - a).sum(2) > 60) & (alpha > .5)
    d[:oy, :] = False; d[oy + int(fig.height * .4):, :] = False                    # tylko górna część postaci (twarz)
    dm = np.asarray(Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14))).astype(np.float32)
    cy, cx = np.unravel_index(dm.argmax(), dm.shape)                            # tam, gdzie zmian najwięcej = usta
    m = Image.new('L', (Wc, Hc), 0); rx, ry = fig.height * .05, fig.height * .045
    ImageDraw.Draw(m).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255); m = m.filter(ImageFilter.GaussianBlur(9))
    m = Image.fromarray((np.asarray(m) * alpha).astype(np.uint8))
    patch = Image.fromarray(bs.astype(np.uint8)).convert('RGBA'); patch.putalpha(m)
    patch.crop((ox, oy, ox + fig.width, oy + fig.height)).resize(fr.size, Image.LANCZOS).save(out, optimize=True)
    log(f'{hid}: {role} śpiewa w refrenie (usta w {cx - ox},{cy - oy}, przesunięcie {bo})')
