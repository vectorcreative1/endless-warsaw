#!/usr/bin/env python3
"""
Kartki – prototyp: zdjęcie osoby -> 4 pozy bohatera gry "Łap prezenty" z jej twarzą.

Kroki:
  1. Gemini (tekst) opisuje wygląd osoby ze zdjęcia i sprawdza, czy jest jedna wyraźna twarz.
  2. Nano Banana (Gemini Image) przerysowuje każdą z 4 póz oryginalnego bohatera:
     ta sama poza, ten sam worek w tym samym miejscu, ale postać = osoba ze zdjęcia.
     Pozy 2–4 dostają gotową pozę 1 jako wzór, żeby postać była wszędzie taka sama.
  3. Tło: model rysuje na czystym zielonym (#00FF00), skrypt wycina je kluczem.
  4. Wyrównanie: wynik jest skalowany i przesuwany tak, by jego sylwetka (głównie worek)
     pokryła się z oryginałem – wtedy działają zapisane w grze punkty worka (LIPS/BAGS).
  5. Zapis: game/cards/<id>/hero_*.png + card.js (pozycje rysowania, imię).

Użycie:
  export GEMINI_API_KEY=...            # klucz tylko w środowisku, nigdy w pliku
  python3 make_card.py --photo babcia.jpg --id babcia-ania --name "Babcia Ania"
  python3 make_card.py --selftest       # test bez API: wycinanie + wyrównanie na oryginalnych pozach

Klucze: ~/.config/kartki/magnific.key (Magnific, Nano Banana Pro) albo ~/.config/kartki/gemini.key (Google).
Zmienne: MAGNIFIC_MODEL (nano-banana-pro-flash = Nano Banana 2, domyślny | nano-banana-pro), GEMINI_IMAGE_MODEL (domyślnie gemini-2.5-flash-image), GEMINI_TEXT_MODEL (gemini-2.5-flash).
"""
import argparse, base64, io, json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / 'game'
ASSETS = GAME / 'assets'

# --- dane z game/index.html (tory: 0 lewy górny, 1 lewy dolny, 2 prawy górny, 3 prawy dolny) ---
POSES = ['hero_top_left', 'hero_bottom_left', 'hero_top_right', 'hero_bottom_right']
POSE_TXT = [
    'holding the open sack up high on the LEFT side, reaching up-left',
    'holding the open sack low on the LEFT side, leaning down-left',
    'holding the open sack up high on the RIGHT side, reaching up-right',
    'holding the open sack low on the RIGHT side, leaning down-right',
]
HERO_POS = [[690, 471], [645, 472], [742, 504], [847, 503]]
LIPS = [
    [[718,605],[742,599],[766,616],[790,614],[814,611],[838,625],[862,618],[886,572],[904,579]],
    [[657,800],[681,794],[705,808],[729,802],[753,800],[777,805],[801,798],[825,783],[849,748]],
    [[1034,618],[1058,631],[1082,630],[1106,628],[1130,624],[1154,614],[1178,607],[1202,585],[1226,590]],
    [[1106,755],[1130,782],[1154,806],[1178,816],[1202,806],[1226,813],[1250,816],[1274,806],[1292,806]],
]

GREEN = (0, 255, 0)
PAD = dict(top=150, side=110, bottom=60)    # miejsce na większą głowę / włosy / czapkę
RATIO = 4 / 5                              # obsługiwane przez Gemini: aspectRatio "4:5"

API = 'https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent'
IMAGE_MODEL = os.environ.get('GEMINI_IMAGE_MODEL', 'gemini-2.5-flash-image')
TEXT_MODEL = os.environ.get('GEMINI_TEXT_MODEL', 'gemini-2.5-flash')


# ---------------------------------------------------------------- szablony póz
# Wzorzec: ludzka postać (studio/templates, wymyślony „Adam”) zamiast żółtej maskotki – model nie przenosi już
# żółtych dłoni ani proporcji maskotki. Pozycje wzorca w grze są w template.json; liczymy przesunięcie
# względem oryginalnej maskotki (HERO_POS), żeby cała reszta (offsety, linia ziemi) działała jak dotąd.
TPL = ROOT / 'studio' / 'templates'
TPL_META = json.loads((TPL / 'template.json').read_text()) if (TPL / 'template.json').exists() else None

def tpl_hero(i):
    """(obrazek wzorca pozy, dx, dy względem ramki oryginału)"""
    if TPL_META and (TPL / f'{POSES[i]}.png').exists():
        x, y = TPL_META['hero'][i]
        return Image.open(TPL / f'{POSES[i]}.png').convert('RGBA'), x - HERO_POS[i][0], y - HERO_POS[i][1]
    return Image.open(ASSETS / f'{POSES[i]}.png').convert('RGBA'), 0, 0

def make_template(i):
    """Oryginalna poza na zielonym płótnie 4:5. Zwraca (płótno RGB, maska oryginału, offset ox,oy)."""
    hero, dx, dy = tpl_hero(i)
    w0, h0 = Image.open(ASSETS / f'{POSES[i]}.png').size            # ramka oryginału (do niej odnoszą się offsety)
    L, T = min(0, dx), min(0, dy); w, h = max(w0, dx + hero.width) - L, max(h0, dy + hero.height) - T
    cw, ch = w + 2 * PAD['side'], h + PAD['top'] + PAD['bottom']
    ox, oy = PAD['side'], PAD['top']
    if cw / ch > RATIO:                      # za szerokie -> dokładamy u góry
        extra = round(cw / RATIO) - ch; ch += extra; oy += extra
    else:                                    # za wąskie -> dokładamy po bokach
        extra = round(ch * RATIO) - cw; cw += extra; ox += extra // 2
    ox, oy = ox - L, oy - T                                           # początek ramki oryginału na płótnie
    canvas = Image.new('RGB', (cw, ch), GREEN)
    canvas.paste(hero, (ox + dx, oy + dy), hero)
    mask = np.zeros((ch, cw), np.float32)
    mask[oy + dy:oy + dy + hero.height, ox + dx:ox + dx + hero.width] = np.asarray(hero)[:, :, 3] / 255.0
    return canvas, mask, (ox, oy)


PAIR = (0, 1)        # na jednym obrazku: lewa góra + lewa dół
PAIR_GAP = 150       # odstęp między postaciami, żeby worki się nie zlepiły
PAIR_RATIO = 16 / 9

def make_pair_template():
    """Obie lewe pozy obok siebie na jednym zielonym płótnie 16:9, w skali gry i z nogami na jednej linii.
    Zwraca (płótno, [maska pozy 0, maska pozy 1], [offset 0, offset 1], baseline_y, (x_końca_lewej, x_początku_prawej))."""
    th = [tpl_hero(i) for i in PAIR]; heroes = [t[0] for t in th]
    POS = [(HERO_POS[i][0] + t[1], HERO_POS[i][1] + t[2]) for i, t in zip(PAIR, th)]   # gdzie wzorzec stoi w grze
    # w grze stopy wszystkich póz są na y = POS.y + bbox.bottom (~1012) – ustawiamy je na wspólnej linii
    feet = [POS[k][1] + h.getbbox()[3] for k, h in enumerate(heroes)]
    ground = max(feet)
    tops = [ground - f + POS[k][1] for k, f in enumerate(feet)]       # y lewego górnego rogu w układzie gry
    top0 = min(tops)
    w = PAD['side'] + heroes[0].width + PAIR_GAP + heroes[1].width + PAD['side']
    h = PAD['top'] + (ground - top0) + PAD['bottom']
    ox0, oy = PAD['side'], PAD['top']
    if w / h > PAIR_RATIO: extra = round(w / PAIR_RATIO) - h; h += extra; oy += extra
    else: extra = round(h * PAIR_RATIO) - w; w += extra; ox0 += extra // 2
    offs = [(ox0, oy + tops[0] - top0), (ox0 + heroes[0].width + PAIR_GAP, oy + tops[1] - top0)]
    canvas = Image.new('RGB', (w, h), GREEN); masks = []
    for hero, (ox, oyy) in zip(heroes, offs):
        canvas.paste(hero, (ox, oyy), hero)
        m = np.zeros((h, w), np.float32); m[oyy:oyy + hero.height, ox:ox + hero.width] = np.asarray(hero)[:, :, 3] / 255.0
        masks.append(m)
    baseline = oy + ground - top0
    gap = (offs[0][0] + heroes[0].width, offs[1][0])
    offs = [(x - t[1], y - t[2]) for (x, y), t in zip(offs, th)]      # offset ramki oryginału (nie wzorca)
    return canvas, masks, offs, baseline, gap


# ---------------------------------------------------------------- Gemini
def b64img(img, fmt='PNG'):
    buf = io.BytesIO(); img.save(buf, fmt); return base64.b64encode(buf.getvalue()).decode()

def gemini(model, parts, image_out=False, aspect=None, retries=3):
    key = os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')
    kf = Path.home() / '.config' / 'kartki' / 'gemini.key'      # poza repo, chmod 600
    if not key and kf.exists(): key = kf.read_text().strip()
    if not key: sys.exit(f'Brak klucza: ustaw GEMINI_API_KEY albo zapisz go w {kf}')
    cfg = {'responseModalities': ['IMAGE'] if image_out else ['TEXT']}
    if aspect: cfg['imageConfig'] = {'aspectRatio': aspect}
    body = json.dumps({'contents': [{'parts': parts}], 'generationConfig': cfg}).encode()
    for attempt in range(retries):
        req = urllib.request.Request(API.format(model), body,
                                     {'Content-Type': 'application/json', 'x-goog-api-key': key})
        try:
            with urllib.request.urlopen(req, timeout=180) as r: data = json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors='replace')[:400]
            if e.code in (429, 500, 503) and attempt < retries - 1:
                time.sleep(4 * (attempt + 1)); continue
            sys.exit(f'Gemini HTTP {e.code}: {msg}')
        out = [p for c in data.get('candidates', []) for p in c.get('content', {}).get('parts', [])]
        if image_out:
            for p in out:
                d = p.get('inlineData') or p.get('inline_data')
                if d: return Image.open(io.BytesIO(base64.b64decode(d['data']))).convert('RGB')
            reason = data.get('candidates', [{}])[0].get('finishReason') or data.get('promptFeedback')
            if attempt < retries - 1: time.sleep(2); continue
            sys.exit(f'Model nie zwrócił obrazu ({reason}). Tekst: ' +
                     ' '.join(p.get('text', '') for p in out)[:300])
        return ' '.join(p.get('text', '') for p in out).strip()

def img_part(img, fmt='PNG'):
    return {'inline_data': {'mime_type': f'image/{fmt.lower()}', 'data': b64img(img, fmt)}}

# ---------------------------------------------------------------- Magnific (Nano Banana Pro przez api.magnific.com)
# POST /v1/ai/text-to-image/<model> -> task_id; GET /v1/ai/text-to-image/<model>/<task_id> -> status + generated[] (URL-e)
MAGNIFIC = 'https://api.magnific.com/v1/ai/text-to-image/'
# nano-banana-pro-flash = Nano Banana 2 (Gemini 3.1 Flash Image): szybszy i lepiej trzyma zadanie niż Pro
MAGNIFIC_MODEL = os.environ.get('MAGNIFIC_MODEL', 'nano-banana-pro-flash')    # albo nano-banana-pro
_ref_fmt = None    # jaki format obrazka API przyjęło (dokumentacja mówi tylko o publicznych URL-ach)

def _key(env, fname):
    k = os.environ.get(env)
    kf = Path.home() / '.config' / 'kartki' / fname
    if not k and kf.exists(): k = kf.read_text().strip()
    return k

def _http(method, url, key, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None, method=method,
                                 headers={'Content-Type': 'application/json', 'x-magnific-api-key': key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors='replace')[:600]

def magnific_image(prompt, refs, aspect='4:5', tries=2, res='1K'):
    """Jak _magnific_once, ale zadanie, które padło po stronie Magnific (np. nie pobrał własnej kopii obrazka),
    zlecamy jeszcze raz."""
    for t in range(tries):
        try: return _magnific_once(prompt, refs, aspect, res)
        except SystemExit as e:
            if t == tries - 1 or 'nie powiodło się' not in str(e): raise
            print('   Magnific: zadanie padło – próbuję jeszcze raz')

def _magnific_once(prompt, refs, aspect='4:5', res='1K'):     # res: '1K' albo '2K' (arkusz kilku póz naraz)
    """refs = [(PIL, 'image/png'|'image/jpeg', opis)]. Zwraca PIL RGB."""
    global _ref_fmt
    key = _key('MAGNIFIC_API_KEY', 'magnific.key')
    if not key: sys.exit('Brak klucza Magnific: ~/.config/kartki/magnific.key albo MAGNIFIC_API_KEY')
    def ref(img, mime, fmt):
        b = b64img(img, 'JPEG' if mime == 'image/jpeg' else 'PNG')
        return b if fmt == 'raw' else f'data:{mime};base64,{b}'
    for fmt in ([_ref_fmt] if _ref_fmt else ['datauri', 'raw']):
        body = {'prompt': prompt, 'aspect_ratio': aspect, 'resolution': res,
                'reference_images': [{'image': ref(im, m, fmt), 'mime_type': m, 'text': t} for im, m, t in refs]}
        code, data = _http('POST', MAGNIFIC + MAGNIFIC_MODEL, key, body)
        if code == 200: _ref_fmt = fmt; break
        print(f'   Magnific {code} ({fmt}): {str(data)[:300]}')
        if code in (401, 403): sys.exit('Klucz Magnific odrzucony.')
        if code == 402: sys.exit('Brak kredytów w Magnific – doładuj konto i spróbuj ponownie.')
        if code == 429: sys.exit('Magnific: za dużo zapytań naraz – spróbuj za chwilę.')
        if code >= 500: sys.exit(f'Magnific ma chwilową awarię ({code}) – spróbuj za chwilę.')
        # 400 itp.: próbujemy następnego formatu obrazka
    else:
        sys.exit('Magnific nie przyjął obrazków jako base64 – trzeba je wystawić pod publicznym URL-em. '
                 f'Ostatnia odpowiedź: {str(data)[:200]}')
    task = data['data']['task_id']
    t0 = time.time()
    while time.time() - t0 < 300:
        time.sleep(4)
        code, d = _http('GET', f'{MAGNIFIC}{MAGNIFIC_MODEL}/{task}', key)
        if code != 200: print(f'   status {code}: {str(d)[:200]}'); continue
        st = d['data'].get('status')
        if st == 'COMPLETED' and d['data'].get('generated'):
            with urllib.request.urlopen(d['data']['generated'][0], timeout=120) as r:
                return Image.open(io.BytesIO(r.read())).convert('RGB')
        if st == 'FAILED': sys.exit(f'Magnific: zadanie {task} nie powiodło się: {d}')
    sys.exit(f'Magnific: przekroczony czas oczekiwania na {task}')


def describe_person(photo):
    """Promptu nie pisze użytkownik – system sam opisuje osobę i sprawdza zdjęcie."""
    txt = gemini(TEXT_MODEL, [img_part(photo, 'JPEG'), {'text':
        'You prepare a character brief for a friendly cartoon greeting card. '
        'If the photo does not show exactly one clearly visible human face, answer only: REJECT: <short reason in Polish>. '
        'Otherwise answer in one English paragraph (max 70 words) describing only visible appearance useful for '
        'drawing a recognizable cartoon: approximate age range, face shape, hairstyle and hair colour, facial hair, '
        'glasses, skin tone, eye colour, distinctive features, typical expression. No names, no guesses about identity.'}])
    if txt.upper().startswith('REJECT'):
        sys.exit('Zdjęcie odrzucone: ' + txt.split(':', 1)[-1].strip())
    return txt

LOGO = 'logo_lap_prezenty'
LOGO_PAD = dict(top=110, side=90, bottom=20)   # miejsce na głowę/włosy nad chmurą
LOGO_RATIO = 5 / 4                             # aspectRatio "5:4"

NAME_BOX = (110, 525, 700, 668)        # miejsce logo vectra na chmurze (w pikselach logo 857x746)
NAME_FONT = Path(__file__).resolve().parent / 'fonts' / 'Nunito-Black.ttf'   # ma wszystkie polskie znaki

def draw_name(logo, name):
    """Zamalowuje logo vectra chmurą i pisze imię (płaski czerwony napis z jasną obwódką, jak tytuł).
    Nano Banana robi z niego potem napis 3D – litery (z ogonkami) są już dokładnie te, co trzeba."""
    from PIL import ImageFilter, ImageFont
    x0, y0, x1, y1 = NAME_BOX
    a = np.asarray(logo).astype(np.float32)
    # kolor chmury: jasne, nie-niebieskie, nie-czerwone piksele w dolnej części chmury
    low = a[y0 - 20:, :, :]
    ok = (low[..., 3] > 250) & (low[..., :3].min(-1) > 200)
    cloud = np.percentile(low[ok][:, :3], 60, axis=0)
    # łagodne przejście na brzegach (prostokąt rozmyty), tylko tam, gdzie jest chmura
    feather = np.zeros(a.shape[:2], np.float32); feather[y0:y1 + 12, x0 - 25:x1 + 15] = 1
    feather = ndimage.gaussian_filter(feather, 10) * (a[..., 3] > 200)
    a[..., :3] = a[..., :3] * (1 - feather[..., None]) + cloud * feather[..., None]
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    name = re.sub(r'\s+', ' ', name).strip().upper()
    if not name: return out
    W, H = x1 - x0 - 30, y1 - y0 - 20
    size = 130
    while size > 30:
        f = ImageFont.truetype(str(NAME_FONT), size)
        l, t, r, bt = ImageDraw.Draw(out).textbbox((0, 0), name, font=f, stroke_width=size // 12)
        if r - l <= W and bt - t <= H: break
        size -= 4
    txt = Image.new('RGBA', out.size, (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    d.text((cx - (l + r) / 2, cy - (t + bt) / 2), name, font=f, fill=(222, 62, 48, 255),
           stroke_width=size // 12, stroke_fill=(250, 226, 180, 255))
    out.alpha_composite(txt)
    return out

def make_logo_template(name=''):
    """Logo (chmura + tytuł + imię zamiast vectra) na zielonym płótnie 5:4. Zwraca (płótno, maska, offset, waga chmury)."""
    logo = Image.open(ASSETS / f'{LOGO}.png').convert('RGBA')
    w, h = logo.size
    ex, (lx, ly) = None, (0, 0)
    if TPL_META and (TPL / f'{LOGO}.png').exists(): ex, (lx, ly) = Image.open(TPL / f'{LOGO}.png').convert('RGBA'), TPL_META['logo']
    cw, ch = w + 2 * LOGO_PAD['side'], h + LOGO_PAD['top'] + LOGO_PAD['bottom']
    ox, oy = LOGO_PAD['side'], LOGO_PAD['top']
    if cw / ch > LOGO_RATIO:
        extra = round(cw / LOGO_RATIO) - ch; ch += extra; oy += extra
    else:
        extra = round(ch * LOGO_RATIO) - cw; cw += extra; ox += extra // 2
    # imię pisze sam Nano Banana w stylu tytułu (ładniej niż nasz font); draw_name() zostaje jako zapas,
    # gdyby model mylił polskie znaki
    canvas = Image.new('RGB', (cw, ch), GREEN)
    a = np.asarray(logo).astype(np.int16)
    mask = np.zeros((ch, cw), np.float32)
    if ex is not None:                       # wzorzec: chmura + tytuł + imię + człowiek (bez maskotki Vectry)
        canvas.paste(ex, (ox + lx, oy + ly), ex)
        y0, x0 = max(0, oy + ly), max(0, ox + lx); ea = np.asarray(ex)[..., 3] / 255.0
        mask[y0:oy + ly + ex.height, x0:ox + lx + ex.width] = ea[y0 - (oy + ly):, x0 - (ox + lx):]
    else:
        canvas.paste(logo, (ox, oy), logo); mask[oy:oy + h, ox:ox + w] = a[..., 3] / 255.0
    # waga: biała chmura i tytuł (nie postać, nie imię) – to one muszą trafić w to samo miejsce
    cloud = (a[..., 3] > 128) & ~((a[..., 0] > 180) & (a[..., 1] > 140) & (a[..., 2] < 120))   # bez żółtej postaci
    x0, y0, x1, y1 = NAME_BOX; cloud[y0:y1, x0:x1] = False                                  # imię może wyjść inaczej
    weight = np.zeros((ch, cw), np.float32); weight[oy:oy + h, ox:ox + w] = cloud
    return canvas, mask, (ox, oy), weight

# Styl Pixara tylko w materiałach i świetle – twarz to wierny portret 3D (inaczej model daje „ładną” szablonową twarz)
# Model "uśrednia" twarz do ładnej, gładkiej buzi i gubi to, po czym człowieka się poznaje. Dlatego jak dobry
# karykaturzysta: cechy charakterystyczne lekko PODKREŚLAMY zamiast je wygładzać (bez groteski).
STYLE = ('a 3D animated character in the render style of a modern Disney / Pixar feature film (soft materials, warm '
         'lighting, high-quality 3D render). The face must NOT be simplified, smoothed, beautified or made generic: '
         'work like a skilled caricature artist – find what makes this face unique (nose shape, eye shape and eyelids, '
         'brow line, smile and lip shape, cheekbones, chin, face width, asymmetries, wrinkles, smile lines, dimples, '
         'moles) and keep it, even emphasise it slightly, so the character is MORE recognisable than a plain portrait '
         '– gently, never grotesque. Do not make the eyes bigger, the nose smaller, the skin smoother, the face younger, '
         'slimmer or more symmetric than in the photo')
LIKENESS = ('The character must be clearly recognisable as this exact person. FIRST look at the head: if the person wears '
            'a cap, hat, beanie, hood or any other headwear in the photo, the character wears exactly the same headwear '
            '(same type, colour, logo-free, same way of wearing it, e.g. backwards) – it is part of their look, never remove it. '
            'The same for glasses (same frame shape and colour), earrings and piercings. '
            'Copy the facial features precisely, they make the person recognisable: overall face shape and width, jawline and '
            'chin, cheekbones, forehead and hairline, nose shape, length and width, eye shape, size and spacing, eyelids, '
            'eyebrow shape and thickness, lip shape and fullness, smile and teeth, ears, skin tone, real age with its wrinkles '
            'and smile lines, moles, freckles, dimples, makeup, facial hair, and the hair visible in the photo with its exact '
            'colour, parting and length (if bald, stay bald). Someone who knows this person must instantly recognise them. Only things that are in the photo: do not invent '
            'glasses, headwear, jewellery or facial hair the person does not have. ')
BG = ('Background: one flat pure green colour #00FF00 filling the whole image, no shadows, no floor, no gradient, '
      'no text, no extra objects. Do not use green anywhere on the character.')

# Dół stroju losowany dla każdej kartki (sweter zostaje świąteczny – czerwony z białym pasem płatków śniegu).
# Bez zieleni (tło do wycięcia) i bez czerwieni na dole (myliłaby się z workiem).
# mniej „klasyki”: mniej więcej połowa to rzeczy sportowe (dresy, cargo, sneakersy, trampki)
TROUSERS = ['dark indigo jeans', 'light-blue faded jeans', 'black jeans', 'grey jeans', 'beige chinos',
            'charcoal cargo trousers with side pockets', 'khaki cargo trousers with side pockets', 'black cargo joggers',
            'grey sweatpants (joggers) with cuffs', 'navy-blue track pants with white side stripes', 'black track pants with white side stripes',
            'dark grey jogger pants', 'brown corduroy trousers']
SHOES = ['white sneakers', 'chunky white-and-grey running shoes', 'black-and-white high-top canvas sneakers (Converse-style, no logo)',
         'navy canvas sneakers with white soles', 'grey running shoes with an orange sole', 'black trainers with white soles',
         'retro white-and-navy trainers', 'brown leather lace-up boots', 'black chelsea boots',
         'tan suede winter boots with a light fur trim', 'grey-and-navy hiking boots']
SKIRTS = ['a knee-length dark navy wool skirt with dark tights', 'a knee-length grey wool skirt with black tights',
          'a knee-length camel corduroy skirt with dark brown tights']

def pick_outfit(card_id):
    """Ten sam id -> ten sam strój (powtórka generacji nie zmienia ubrania)."""
    import random, zlib
    r = random.Random(zlib.crc32(card_id.encode()))
    return dict(trousers=r.choice(TROUSERS), shoes=r.choice(SHOES), skirt=r.choice(SKIRTS) if r.random() < .5 else '')

NAME_MAX = 12                                  # dłuższe imię nie zmieści się czytelnie na swetrze ani w rankingu

def clean_name(name):
    return re.sub(r'\s+', ' ', name or '').strip()[:NAME_MAX]

def outfit_txt(o, name=''):
    t = (f'Outfit: a cosy knitted Christmas sweater – red with a simple white snowflake band across the chest '
         f'(for a woman a feminine fitted cut of the same sweater) – {o["trousers"]} and {o["shoes"]}.')
    name = clean_name(name).upper()
    if name: t += (f' Knitted into the front of the sweater, just above the snowflake band and centred on the chest, the name '
                   f'"{name}" in big chunky white knitted letters (intarsia knit, the letters are made of yarn stitches, part of the '
                   f'sweater, not printed), clearly readable. Spell it exactly "{name}" letter by letter, keep Polish and other '
                   f'accented letters exactly.')
    if o.get('skirt'): t += f' If the person is a woman, she wears {o["skirt"]} instead of the trousers, with the same shoes.'
    return t + ' Headwear, glasses and accessories from the photo stay on – the outfit does not replace them. '

PERSON = ('Keep the person\'s gender, body type and build exactly as in the photo (a woman stays a woman with her own '
          'hairstyle and hair length; long hair stays long). ')

def master_prompt(brief, outfit=None, side=False, name=''):
    """Krok 1: jedna wzorcowa postać z całą sylwetką. Potem pozy rysujemy już tylko z niej.
    side=True: jest drugie zdjęcie (z boku) – pomaga w profilu: nos, broda, uszy, włosy z tyłu."""
    o = outfit or dict(trousers='dark blue jeans', shoes='brown boots', skirt='')
    two = ('Image 2 is another photo of the SAME person from the side or at an angle – use it together with image 1 to get '
           'the 3D shape of the head right: nose profile, jaw and chin, ears, cheeks and the hair at the sides and back. ') if side else ''
    return ('Image 1 is a photo of a real person. ' + two + 'Turn this person into ' + STYLE + '. ' + LIKENESS + ' ' + PERSON
            + (('Appearance notes: ' + brief + ' ') if brief else '') +
            'Full body from head to shoes, standing in a relaxed three-quarter view, arms slightly away from the body, '
            'friendly smile, centred with some empty space around. ' + outfit_txt(o, name) + BG)

# co MUSI przejść z postaci wzorcowej do każdej pozy i do logo
KEEP = ('Copy EVERYTHING about the character from image 2 exactly: face, hairstyle and hair length, facial hair, skin, '
        'body type, and every accessory – if image 2 wears glasses, the character wears the SAME glasses (same frame shape '
        'and colour) in every drawing; same for earrings, headwear or other accessories; add nothing image 2 does not have. '
        'Same sweater (colours and pattern, and the knitted name on the chest with exactly the same letters if image 2 has one), '
        'same trousers or skirt, same shoes, same render style.')

# wzorzec w szablonach to obcy, wymyślony człowiek – bierzemy z niego tylko pozę, kadr i worek
EXAMPLE = ('The person in image 1 is only a placeholder: take ONLY the pose, size, framing and the sack from image 1 and '
           'NOTHING of his appearance – no face, hair, body shape, clothes, colours or the name knitted on his sweater; '
           'all of that comes only from image 2. ')

def pose_prompt(i):
    return ('Image 1 is a pose template from a Christmas game: an example person ' + POSE_TXT[i] + '. ' + EXAMPLE +
            'Image 2 is our finished 3D character. Redraw image 1 with the character from image 2: '
            + KEEP + ' Change ONLY the pose. Normal human proportions as in image 2. '
            'KEEP EXACTLY from image 1: the canvas size and framing, the pose, the position of the feet, and the red gift '
            'sack with white fur rim – same place, same size, same opening angle, hands holding it the same way. '
            'Whole character visible, nothing cropped. ' + BG)

def pair_prompt():
    return ('Image 1 is a pose sheet from a Christmas game: the SAME example person drawn twice side by side – '
            'on the left ' + POSE_TXT[0] + '; on the right ' + POSE_TXT[1] + '. '
            'In BOTH figures the sack is on the LEFT side of the figure as seen by the viewer, exactly as in image 1 – '
            'do not mirror the poses. '
            + EXAMPLE + 'Image 2 is our finished 3D character. Redraw image 1 with the character from image 2 in BOTH poses: '
            + KEEP + ' Change ONLY the pose. Both figures are the same person at EXACTLY the same size and body proportions '
            '(same head size, same height, same leg length), both standing with their feet on ONE common floor line, '
            'exactly where the feet are in image 1. '
            'KEEP EXACTLY from image 1: the canvas framing, both poses, the empty gap between the two figures (they must not '
            'touch or overlap), and the red gift sack with white fur rim in each pose – same place, same size, same opening '
            'angle, hands holding it the same way: the sack is wide OPEN, opening facing up, held with both hands by its '
            'white fur rim (never by a tied top). The character looks at the sack opening and the falling gifts – up-left in '
            'the left figure, down at the sack in the right figure – never at the viewer. '
            'Both figures fully visible, nothing cropped. ' + BG)

def logo_prompt(name=''):
    """Chmura z tytułem; zamiast logo vectra – imię bohatera jako napis 3D w tym samym stylu co tytuł."""
    name = re.sub(r'\s+', ' ', name).strip().upper()
    ex = (TPL_META or {}).get('name', '')
    if TPL_META:
        what = (f'a white fluffy cloud with the red 3D title "ŁAP PREZENTY" and under it the example name "{ex}" in the same '
                'lettering, and an example person peeking out from behind the cloud at the top right')
        old = f'the example name "{ex}"'
    else:
        what = ('a white fluffy cloud with the red 3D title "ŁAP PREZENTY" and the "vectra" brand logo, '
                'and a yellow cartoon mascot peeking out from behind the cloud at the top right')
        old = 'the yellow vectra symbol and the dark-blue "vectra" wordmark'
    if name:
        text = (f'REPLACE {old} under the title with the name "{name}" '
                f'written in exactly the same 3D lettering style as "ŁAP PREZENTY" (same font, same red colour, same '
                f'white outline, same depth and shine), centred on the cloud in the same place, a bit smaller '
                f'than the title. Spell it exactly "{name}" letter by letter, keep Polish and other accented letters exactly. ')
    else:
        text = (f'REMOVE {old} – leave plain white cloud there. ')
    return ('Image 1 is a game logo: ' + what + ', on a flat pure green background. ' + (EXAMPLE if TPL_META else '') +
            'Image 2 is our finished 3D character. Replace the ' + ('example person' if TPL_META else 'yellow mascot') +
            ' with this character, with normal human hands and skin. ' + KEEP + ' The character is '
            'cheerfully peeking out from behind the cloud '
            'at the top right, one hand resting on top of the cloud, pointing at the title. ' + text +
            'KEEP EVERYTHING ELSE EXACTLY AS IN IMAGE 1: the cloud shape, size and position and the letters "ŁAP PREZENTY" '
            '(with the Polish letter Ł) – do not redraw, restyle, translate or move the title. No other text, no brand logos. ' + BG)


# ---------------------------------------------------------------- wycinanie tła
def chroma_key(img):
    a = np.asarray(img).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    greenness = g - np.maximum(r, b)
    alpha = 1 - np.clip((greenness - 40) / 80, 0, 1)        # >120 nad R/B = tło, <40 = postać
    # despill: zielona poświata na krawędziach
    # (postać nie ma zieleni – prompt tego zabrania – więc nadmiar G nad R/B to zawsze poświata)
    a[..., 1] = np.minimum(g, np.maximum(r, b))
    # usuń drobne wyspy (szum, okruchy tła)
    solid = alpha > .5
    lab, n = ndimage.label(solid)
    if n > 1:
        sizes = ndimage.sum(solid, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.flatnonzero(sizes >= max(400, sizes.max() * .02)))
        keep = ndimage.binary_dilation(keep, iterations=3)
        alpha = alpha * keep
    alpha = ndimage.gaussian_filter(alpha, .6)
    alpha[alpha < .04] = 0
    rgba = np.dstack([a[..., :3], alpha * 255]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgba)


# ---------------------------------------------------------------- wyrównanie do oryginału
def _place(m, s, dx, dy, shape):
    """Skaluje maskę m o s względem środka płótna i przesuwa o dx,dy (wynik w rozmiarze shape)."""
    H, W = shape
    sm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(
        (max(1, round(m.shape[1] * s)), max(1, round(m.shape[0] * s))), Image.BILINEAR)) / 255.0
    x0 = round((W - sm.shape[1]) / 2 + dx); y0 = round((H - sm.shape[0]) / 2 + dy)
    out = np.zeros(shape, np.float32)
    xs, ys = max(0, x0), max(0, y0)
    xe, ye = min(W, x0 + sm.shape[1]), min(H, y0 + sm.shape[0])
    if xe > xs and ye > ys: out[ys:ye, xs:xe] = sm[ys - y0:ye - y0, xs - x0:xe - x0]
    return out

def _score(a, b, w):
    return (np.minimum(a, b) * w).sum() / ((np.maximum(a, b) * w).sum() + 1e-6)

def align(sprite, target_mask, sack_weight, scale=(.9, 1.1), lock_y=False):
    """lock_y=True: tylko w poziomie (nogi zostają na linii ziemi)."""
    """scale = (min, max) albo liczba – wtedy tylko przesunięcie (lustrzane pozy mają tę samą skalę co lewe)."""
    """Szuka skali i przesunięcia, przy których sylwetka pokrywa się z oryginałem (worek liczy się mocniej)."""
    H, W = target_mask.shape
    alpha = np.asarray(sprite)[:, :, 3] / 255.0
    best = (-1, 1, 0, 0)
    lo, hi = (scale, scale) if isinstance(scale, (int, float)) else scale
    for f, srange, drange, dstep in ((4, np.arange(lo, hi + .001, .02) if hi > lo else [lo], range(-60, 61, 4), 4),
                                     (2, None, None, 2), (1, None, None, 1)):
        tm = np.asarray(Image.fromarray((target_mask * 255).astype(np.uint8)).resize((W // f, H // f))) / 255.0
        wt = np.asarray(Image.fromarray((sack_weight * 255).astype(np.uint8)).resize((W // f, H // f))) / 255.0 + 1
        am = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize((W // f, H // f))) / 255.0
        if srange is None:   # dokładniej wokół najlepszego wyniku
            _, s0, dx0, dy0 = best
            srange = np.arange(max(lo, s0 - .02), min(hi, s0 + .02) + .001, .005) if hi > lo else [lo]
            drange = [(dx0 + d, dy0 + e) for d in range(-2 * dstep, 2 * dstep + 1, dstep)
                      for e in ([0] if lock_y else range(-2 * dstep, 2 * dstep + 1, dstep))]
        else:
            drange = [(d, e) for d in drange for e in ([0] if lock_y else drange)]
        for s in srange:
            for dx, dy in drange:
                sc = _score(_place(am, s, dx / f, dy / f, tm.shape), tm, wt)
                if sc > best[0]: best = (sc, s, dx, dy)
    sc, s, dx, dy = best
    big = sprite.resize((round(W * s), round(H * s)), Image.LANCZOS)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.paste(big, (round((W - big.width) / 2 + dx), round((H - big.height) / 2 + dy)))
    return out, dict(iou=round(float(sc), 3), scale=round(float(s), 3), dx=int(dx), dy=int(dy))

HERO_H = 1.0 if TPL_META else 1.04   # wzrost w pozie 0 względem wzorca (wzorzec-człowiek ma już dobry wzrost)

def fur_lips(sprite, near, n=9):
    """Górna krawędź PRZEDNIEGO futra worka (pod otworem) – tam prezent ma zniknąć.
    sprite RGBA, near = (x, y) w jego układzie, gdzie mniej więcej jest worek. Zwraca n punktów [x, y] albo None."""
    a = np.asarray(sprite).astype(np.int16)
    rgb = a[..., :3]; mx, mn = rgb.max(-1), rgb.min(-1)
    fur = (a[..., 3] > 200) & (mn > 165) & (mx - mn < 45)            # białe, mało nasycone
    fur = ndimage.binary_closing(fur, iterations=3)
    lab, k = ndimage.label(fur)
    if not k: return None
    idx = np.arange(1, k + 1)
    area = ndimage.sum(fur, lab, idx)
    cy, cx = np.array(ndimage.center_of_mass(fur, lab, idx)).T
    best = idx[np.argmax(area / (1 + (np.hypot(cx - near[0], cy - near[1]) / 150) ** 2))]   # duże i blisko worka
    m = lab == best
    xs = np.flatnonzero(m.any(0)); x0, x1 = xs.min(), xs.max()
    if x1 - x0 < 40 or m.sum() < 1500: return None
    pts = []
    for x in np.linspace(x0 + (x1 - x0) * .06, x1 - (x1 - x0) * .06, n):
        runs = ndimage.label(m[:, int(x) - 2:int(x) + 3].any(1))[0]
        tops = [(np.flatnonzero(runs == r).min(), np.flatnonzero(runs == r).max()) for r in range(1, runs.max() + 1)]
        y = tops[1][0] if len(tops) >= 2 else (tops[0][0] + tops[0][1]) // 2   # przednie futro / otwór z boku
        pts.append([int(x), int(y)])
    ys = ndimage.median_filter(np.array([p[1] for p in pts]), 3, mode='nearest')
    return [[p[0], int(y)] for p, y in zip(pts, ys)]

def fur_mask(sprite, near):
    a = np.asarray(sprite).astype(np.int16)
    rgb = a[..., :3]; mx, mn = rgb.max(-1), rgb.min(-1)
    fur = ndimage.binary_closing((a[..., 3] > 200) & (mn > 165) & (mx - mn < 45), iterations=3)
    lab, k = ndimage.label(fur)
    if not k: return None
    idx = np.arange(1, k + 1)
    area = ndimage.sum(fur, lab, idx)
    cy, cx = np.array(ndimage.center_of_mass(fur, lab, idx)).T
    return lab == idx[np.argmax(area / (1 + (np.hypot(cx - near[0], cy - near[1]) / 150) ** 2))]

def sack_side(part):
    """Gdzie worek względem stóp (px, ujemne = po lewej) albo None. Worek = białe futro, pod którym jest dużo czerwieni
    (pod futrem czapki jest twarz, pod futrem worka – czerwony worek)."""
    a = np.asarray(part).astype(np.int16); al = a[..., 3] > 128
    ys, xs = np.nonzero(al)
    if not len(xs): return None
    rgb = a[..., :3]; mx, mn = rgb.max(-1), rgb.min(-1)
    red = al & (rgb[..., 0] > 130) & (rgb[..., 0] - rgb[..., 1] > 70) & (rgb[..., 0] - rgb[..., 2] > 70)
    fur = ndimage.binary_closing(al & (mn > 165) & (mx - mn < 45), iterations=3)
    lab, k = ndimage.label(fur)
    best, bx = 0, None
    for sl, j in zip(ndimage.find_objects(lab), range(1, k + 1)):
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        if (lab[sl] == j).sum() < 1500: continue
        r = red[y1:y1 + (x1 - x0), x0:x1].sum()
        if r > best: best, bx = r, np.nonzero(lab == j)[1].mean()
    if bx is None: return None
    feet = xs[ys >= ys.max() - (ys.max() - ys.min()) * .06]
    return float(bx - feet.mean())

def game_lips(i, sprite, off):
    """Krawędź worka pozy i w układzie gry (sprite w układzie szablonu z offsetem off)."""
    L = LIPS[i]
    near = (np.mean([p[0] for p in L]) - HERO_POS[i][0] + off[0], np.mean([p[1] for p in L]) - HERO_POS[i][1] + off[1])
    r = fur_lips(sprite, near)
    return [[x + HERO_POS[i][0] - off[0], y + HERO_POS[i][1] - off[1]] for x, y in r] if r else None

def sack_weight(template_rgb, mask):
    """Waga 2x dla czerwonego worka (i futra) – to on musi trafić w punkty LIPS."""
    a = np.asarray(template_rgb).astype(np.int16)
    red = (a[..., 0] > 120) & (a[..., 1] < 90) & (a[..., 2] < 90) & (mask > .5)
    return ndimage.binary_dilation(red, iterations=6).astype(np.float32)


# ---------------------------------------------------------------- podgląd do kontroli
def debug_sheet(results, out_path, lips=None):
    tiles = []
    for i, (sprite, mask, (ox, oy)) in enumerate(results):
        W, H = sprite.size
        bg = Image.new('RGBA', (W, H), (255, 200, 0, 255))
        ghost = np.zeros((H, W, 4), np.uint8); ghost[..., 2] = 255; ghost[..., 3] = (mask * 70).astype(np.uint8)
        bg.alpha_composite(sprite); bg.alpha_composite(Image.fromarray(ghost))
        d = ImageDraw.Draw(bg)
        pts = [(x - HERO_POS[i][0] + ox, y - HERO_POS[i][1] + oy) for x, y in (lips or LIPS)[i]]
        d.line(pts, fill=(255, 0, 255), width=5)
        d.text((10, 10), POSES[i], fill=(0, 0, 0))
        tiles.append(bg)
    th = max(t.height for t in tiles)
    sheet = Image.new('RGB', (sum(t.width for t in tiles), th), 'white')
    x = 0
    for t in tiles: sheet.paste(t, (x, 0)); x += t.width
    sheet.thumbnail((2400, 2400)); sheet.save(out_path)


# ---------------------------------------------------------------- ikona życia
def life_icon(master, size=128, neck=None, ring=True):
    """Główka bohatera do licznika żyć: wycięta z postaci wzorcowej, z białą obwódką jak naklejka."""
    from PIL import ImageFilter
    sp = chroma_key(master.convert('RGB'))
    al = np.asarray(sp)[:, :, 3] > 128
    if al.mean() > .6:                                   # model narysował inne tło niż zielone (np. białe)
        rgb = np.asarray(master.convert('RGB')).astype(np.int16)
        corner = np.median(np.concatenate([rgb[:8].reshape(-1, 3), rgb[-8:].reshape(-1, 3)]), 0)
        bg = ndimage.label(np.abs(rgb - corner).max(-1) < 28)[0]
        edge = np.unique(np.concatenate([bg[0], bg[-1], bg[:, 0], bg[:, -1]])); edge = edge[edge > 0]
        al = ~ndimage.binary_dilation(np.isin(bg, edge), iterations=1)
        a = np.dstack([rgb, ndimage.gaussian_filter(al.astype(np.float32), .7) * 255]).clip(0, 255).astype(np.uint8)
        sp = Image.fromarray(a)
    ys, xs = np.nonzero(al); top, bot = ys.min(), ys.max(); H = bot - top
    w = ndimage.uniform_filter1d(al.sum(1).astype(float), 9)
    # Cięcie pod brodą: najpierw szukamy barków (sylwetka nagle dużo szersza niż najwęższe miejsce nad nią),
    # potem tniemy w 2/3 drogi od najwęższego miejsca (szyja) do barków – broda i zarost zawsze zostają całe.
    # (Dawniej cięliśmy w najwęższym wierszu – przy brodzie bywał nim koniec zarostu i ucinało podbródek.)
    neck0, (neck, r0) = neck, (None, top + int(H * .08))       # neck podany z ręki (np. Mikołaj: broda i futro kaptura mylą szukanie szyi)
    for r in ([] if neck0 else range(r0 + 4, top + int(H * .36))):
        nm = r0 + int(np.argmin(w[r0:r])); lo = w[nm]
        hm = w[r0:nm + 1].max()
        if lo < .62 * hm and w[r] > 1.6 * lo and w[r] > 1.03 * hm:   # prawdziwa wąska szyja, pod nią barki szersze niż głowa
            neck = int(nm + .66 * (r - nm)); break
    if neck0: neck = neck0
    if neck is None: neck = top + int(H * .19)           # długie włosy zasłaniają szyję
    hx = np.nonzero(al[top:neck])[1]; x0, x1 = np.percentile(hx, 3), np.percentile(hx, 97)
    side = int(max(neck - top, x1 - x0) * 1.08)
    bx, by = int((x0 + x1) / 2 - side / 2), int(top - side * .04)
    head = sp.crop((bx, by, bx + side, by + side))
    a = np.asarray(head).astype(np.float32)
    hy = neck - by; yy, xx = np.mgrid[:side, :side]
    cut = (((xx - side / 2) / (side * .55)) ** 2 + ((yy - hy * .55) / (hy * .5)) ** 2 <= 1) | (yy < hy * .6)  # okrągło pod brodą
    a[..., 3] *= ndimage.gaussian_filter(cut.astype(np.float32), side / 120)
    head = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    pad = side // 10
    big = Image.new('RGBA', (side + 2 * pad, side + 2 * pad), (0, 0, 0, 0)); big.paste(head, (pad, pad), head)
    if not ring:                                         # sama główka bez obwódki (np. nadruk na bombce)
        big = big.crop(big.getbbox()); big.thumbnail((size, size), Image.LANCZOS); return big
    ring = ndimage.binary_dilation(np.asarray(big)[:, :, 3] > 100, iterations=max(3, side // 28))
    out = Image.new('RGBA', big.size, (0, 0, 0, 0))
    sh = Image.fromarray((ndimage.binary_dilation(ring, iterations=2) * 90).astype(np.uint8)).filter(ImageFilter.GaussianBlur(side / 60))
    out.paste(Image.new('RGBA', big.size, (90, 30, 10, 255)), (0, side // 60), sh)
    out.paste(Image.new('RGBA', big.size, (255, 255, 255, 255)), (0, 0),
              Image.fromarray((ring * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)))
    out.alpha_composite(big)
    out = out.crop(out.getbbox()); out.thumbnail((size, size), Image.LANCZOS)
    return out


# ---------------------------------------------------------------- zapis karty
def write_card(card_id, sprites, offsets, name, meta, logo=None, lips=None, life=None):
    d = GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    hero = []
    for i, sp in enumerate(sprites):
        bbox = sp.getbbox()                                   # przycinamy puste brzegi
        sp = sp.crop(bbox); sp.save(d / f'{POSES[i]}.png', optimize=True)
        ox, oy = offsets[i]
        hero.append({'src': f'cards/{card_id}/{POSES[i]}.png',
                     'x': HERO_POS[i][0] - ox + bbox[0], 'y': HERO_POS[i][1] - oy + bbox[1]})
    card = {'id': card_id, 'name': name, 'hero': hero, 'ai': True, 'meta': meta}
    if life is not None:                     # licznik żyć: główka tej postaci zamiast maskotki
        life.save(d / 'life_icon.png', optimize=True); card['life'] = f'cards/{card_id}/life_icon.png'
    if lips: card['lips'] = lips            # krawędź futra worka w każdej pozie (gra łapie prezenty na niej)
    if logo is not None:   # logo z osobą: rysowane w miejscu oryginału, przesunięte o margines
        sp, (ox, oy) = logo
        bbox = sp.getbbox(); sp = sp.crop(bbox); sp.save(d / f'{LOGO}.png', optimize=True)
        card['logo'] = {'src': f'cards/{card_id}/{LOGO}.png', 'x': bbox[0] - ox, 'y': bbox[1] - oy,
                        'w': sp.width, 'h': sp.height, 'base': list(Image.open(ASSETS / f'{LOGO}.png').size)}
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    return d


MIN_IOU = .55      # logo: poniżej chmura się rozjechała
MIN_POSE = .2      # pozy: poniżej (albo zlepione postacie / brak futra) -> druga próba
RETRIES = 1        # ile razy maksymalnie powtarzamy jedną pozę
# Rysujemy tylko lewe pozy; prawe = lustrzane odbicie (połowa kosztu i czasu, ta sama skala po obu stronach)
MIRROR = {2: 0, 3: 1}      # prawa góra <- lewa góra, prawa dół <- lewa dół


def fit_pair(raw, tpl, masks, offs, baseline, gap):
    """Obrazek z dwiema pozami -> {i: (sprite, info, maska, offset)} w układzie szablonu pary.
    Jedna skala dla obu (ten sam rozmiar postaci), stopy każdej pozy dosunięte do wspólnej linii ziemi,
    potem już tylko przesunięcie w poziomie, żeby worek trafił w miejsce oryginału."""
    cut = chroma_key(raw.convert('RGB').resize(tpl.size, Image.LANCZOS))
    # zapas wokół płótna: przy dopasowaniu skala bywa >1 i stopy/głowa wyjeżdżały poza płótno (ucięte buty)
    P = 160
    def pad(im, fill):
        c = Image.new(im.mode, (im.width + 2 * P, im.height + 2 * P), fill); c.paste(im, (P, P)); return c
    tpl, cut = pad(tpl, GREEN), pad(cut, (0, 0, 0, 0))
    masks = [np.pad(m, P) for m in masks]; offs = [(x + P, y + P) for x, y in offs]
    baseline += P; gap = (gap[0] + P, gap[1] + P)
    both = np.clip(masks[0] + masks[1], 0, 1)
    aligned, g = align(cut, both, sack_weight(tpl, both), scale=(.85, 1.15))
    A = np.asarray(aligned)
    cols = (A[:, :, 3] > 128).sum(0)
    lo, hi = max(0, gap[0] - 80), min(A.shape[1], gap[1] + 80)
    seg = cols[lo:hi]; zero = np.flatnonzero(seg == seg.min())
    split = lo + int(zero[len(zero) // 2])            # środek najczystszej kolumny między postaciami
    parts = []
    for k in range(2):
        arr = A.copy()
        if k == 0: arr[:, split:, 3] = 0
        else: arr[:, :split, 3] = 0
        parts.append(Image.fromarray(arr))
    # wzrost: postać w pozie 0 ma mieć wzrost oryginału (worek dopasowuje się potem w poziomie, a linia
    # łapania prezentów jest liczona z prawdziwego futra – game_lips)
    def height(im):
        b = Image.fromarray((np.asarray(im)[:, :, 3] > 128).astype(np.uint8) * 255).getbbox()
        return (b[3] - b[1]) if b else 0
    m0 = np.flatnonzero((masks[0] > .5).any(1)); want = (m0.max() - m0.min() + 1) * HERO_H
    hs = min(1.0, want / max(1, height(parts[0])))
    out = {}
    for k, i in enumerate(PAIR):
        part = parts[k]; b = part.getbbox()
        if not b: b = (0, 0, 1, 1)
        piece = part.crop(b)
        if hs < .999: piece = piece.resize((max(1, round(piece.width * hs)), max(1, round(piece.height * hs))), Image.LANCZOS)
        fb = Image.fromarray((np.asarray(piece)[:, :, 3] > 128).astype(np.uint8) * 255).getbbox() or (0, 0, 1, piece.height)
        cx = (b[0] + b[2]) / 2
        # model czasem rysuje pozę w lustrze: w lewych pozach worek MUSI być po lewej od stóp
        sd = sack_side(piece); flipped = sd is not None and sd > 0
        if flipped: piece = piece.transpose(Image.FLIP_LEFT_RIGHT)
        sp = Image.new('RGBA', tpl.size, (0, 0, 0, 0))
        sp.paste(piece, (round(cx - piece.width / 2), int(baseline - fb[3])), piece)   # stopy na wspólnej linii
        sp, info = align(sp, masks[k], sack_weight(tpl, masks[k]), scale=1.0, lock_y=True)
        info.update(scale=round(g['scale'] * hs, 3), height_scale=round(hs, 3), flipped=flipped, split_clean=bool(seg.min() == 0))
        out[i] = (sp, info, masks[k], offs[k])
    return out


def fix_mirrored_name(sprite, name, draw, log=print):
    """Poza w lustrze ma wydziergane imię czytane od tyłu. Prosimy model o tę samą pozę z poprawnym napisem,
    a do sprajtu wklejamy TYLKO miejsce, gdzie zmienił się napis – reszta postaci zostaje co do piksela."""
    name = clean_name(name).upper()
    bb = sprite.getbbox()
    if not name or not bb: return sprite, 'brak'
    crop = sprite.crop(bb); W, H = crop.size
    ph = max(H, round(W * 4 / 3)); pw = round(ph * 3 / 4); ox, oy = (pw - W) // 2, (ph - H) // 2
    canvas = Image.new('RGB', (pw, ph), GREEN); canvas.paste(crop, (ox, oy), crop)
    P = ('Image 1 shows a cartoon character, but the picture was mirrored, so the name knitted on the front of the sweater '
         'reads backwards. Redraw Image 1 EXACTLY as it is – same pose, same position and size in the frame, same face, '
         'clothes, sack, colours and render style, facing the same direction – and change ONLY the knitted lettering on '
         f'the sweater so it reads "{name}" correctly from left to right, in the same knitted style, same place and size. '
         f'Spell it exactly "{name}". Do not mirror, move or redraw the character in any other way. ' + BG)
    out = draw(P, [(canvas, 'image/png', 'Image 1: the mirrored character')], '3:4').convert('RGB').resize((pw, ph), Image.LANCZOS)
    a = np.asarray(canvas).astype(int); b = np.asarray(out).astype(int)
    alpha = np.zeros((ph, pw), bool); alpha[oy:oy + H, ox:ox + W] = np.asarray(crop)[:, :, 3] > 128
    diff = (np.abs(a - b).sum(2) > 110) & alpha
    flip = (np.abs(a[:, ::-1] - b).sum(2) > 110) & alpha
    if diff.sum() > flip.sum() or diff.sum() > .35 * alpha.sum():
        return sprite, 'model przerysował całą postać – zostaje lustro'
    # zwarty obszar zmian (blokami 8 px), żeby szum renderu nie rozlał prostokąta po całej postaci
    from scipy import ndimage
    blk = ndimage.uniform_filter(diff.astype(float), 9) > .25
    # litery to osobne plamki – sklejamy sąsiednie, żeby wkleić CAŁY napis, a nie jego kawałek
    core = blk; blk = ndimage.binary_dilation(blk, iterations=max(6, round(pw / 40)))
    lab, n = ndimage.label(blk)
    if not n: return sprite, 'brak zmian napisu'
    sizes = ndimage.sum(blk, lab, range(1, n + 1)); k = int(np.argmax(sizes)) + 1
    ys, xs = np.nonzero((lab == k) & core)            # granice z prawdziwych zmian, nie z poszerzenia
    y0, y1, x0, x1 = max(0, ys.min() - 6), min(ph, ys.max() + 7), max(0, xs.min() - 6), min(pw, xs.max() + 7)
    if (y1 - y0) * (x1 - x0) > .3 * alpha.sum(): return sprite, 'za duży obszar zmian – zostaje lustro'
    # wklejamy poprawiony fragment z miękką krawędzią, tylko w obrysie postaci
    m = np.zeros((ph, pw)); m[y0:y1, x0:x1] = 1; m = ndimage.gaussian_filter(m, 2.5) * alpha
    fixed = (a * (1 - m[..., None]) + b * m[..., None]).astype(np.uint8)
    res = np.asarray(sprite).copy()
    res[bb[1]:bb[3], bb[0]:bb[2], :3] = fixed[oy:oy + H, ox:ox + W]
    return Image.fromarray(res), f'poprawiony napis {x1 - x0}×{y1 - y0} px'


def make_logo(master, name, draw, work, log=print, selftest=False):
    """Logo-chmura z postacią i imieniem. Zwraca (sprite, offset, info)."""
    tpl, mask, off, weight = make_logo_template(name)
    if selftest:
        raw = Image.new('RGB', tpl.size, GREEN)
        lg = Image.open(ASSETS / f'{LOGO}.png').convert('RGBA'); raw.paste(lg, (off[0] + 22, off[1] - 15), lg)
        raw = raw.resize((1120, 896))
    else:
        log('Rysuję logo z postacią' + (' i imieniem' if name.strip() else '') + '…')
        refs = [(tpl, 'image/png', 'Image 1: logo'), (master, 'image/png', 'Image 2: the finished character')]
        raw = draw(logo_prompt(name), refs, '5:4')
    raw.save(work / f'{LOGO}_raw.png')
    aligned, info = align(chroma_key(raw.resize(tpl.size, Image.LANCZOS)), mask, weight)
    log(f'   logo: chmura na miejscu {info["iou"]:.0%}')
    return (aligned, off, info)


def drawer(backend):
    def draw(prompt, refs, aspect):
        if backend == 'magnific': return magnific_image(prompt, refs, aspect=aspect)
        parts = [img_part(im, 'JPEG' if m == 'image/jpeg' else 'PNG') for im, m, _ in refs] + [{'text': prompt}]
        return gemini(IMAGE_MODEL, parts, image_out=True, aspect=aspect)
    return draw


def redo_logo(card_id, backend=None, log=print):
    """Tylko nowe logo dla istniejącej kartki (z jej postaci wzorcowej work/<id>/master.png)."""
    work = ROOT / 'studio' / 'work' / card_id; d = GAME / 'cards' / card_id
    backend = backend or ('magnific' if _key('MAGNIFIC_API_KEY', 'magnific.key') else 'gemini')
    p = d / 'card.js'; card = json.loads(p.read_text().split('=', 1)[1].rstrip().rstrip(';'))
    sp, (ox, oy), info = make_logo(Image.open(work / 'master.png').convert('RGB'), card.get('name', ''), drawer(backend), work, log)
    card.setdefault('meta', {})['logo'] = info
    if info['iou'] < MIN_IOU: log('   logo się rozjechało – zostaje poprzednie'); return info
    bbox = sp.getbbox(); sp = sp.crop(bbox); sp.save(d / f'{LOGO}.png', optimize=True)
    card['logo'] = {'src': f'cards/{card_id}/{LOGO}.png', 'x': bbox[0] - ox, 'y': bbox[1] - oy,
                    'w': sp.width, 'h': sp.height, 'base': list(Image.open(ASSETS / f'{LOGO}.png').size)}
    p.write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    return info


# ---------------------------------------------------------------- gra 2: „Zjazd na sankach”
# Wzorce: ta sama osoba (wymyślona) na sankach z prezentami – bok, pochylona, scena startowa. Nowy bohater
# jest wklejany w dokładnie ten sam kadr, więc cięcie szalika i ramka sprajtu są stałe (liczby z wzorca).
SANKI_TPL = TPL / 'sanki'
SANKI_CUT = dict(ax=565, ty=(222, 352), dx=650, dy=(225, 325), h=430)   # kończyk szalika: poza zwykła / pochylona; wysokość w grze

def sanki_prompt(kind):
    what = {'sled': 'sits on a wooden sled loaded with a few gifts, seen exactly from the side, facing and moving to the RIGHT, '
                    'his scarf flying straight back to the LEFT in the wind',
            'duck': 'sits on the same sled ducked into a low tuck (leaning far forward, head low), seen exactly from the side, '
                    'facing RIGHT, scarf flying straight back to the LEFT',
            'intro': 'stands on top of a snowy hill next to his sled with a few gifts, looking at his wristwatch'}[kind]
    keep = ('KEEP EXACTLY from image 1: the framing and size, the pose, the sled, the gifts, the rope and the scarf shape and position'
            + ('' if kind == 'intro' else ', and the flat pure green background') + '. ')
    scarf = ('IMPORTANT: add the red-and-cream knitted scarf from image 1 – wrapped around his neck' +
             (', its long loose end flying straight back to the LEFT in the wind, exactly in the same place and shape as in image 1'
              if kind != 'intro' else '') + ' – it is part of the game costume even though image 2 has no scarf. ')
    return ('Image 1 is a template from a Christmas game: an example person ' + what + '. ' + EXAMPLE + scarf +
            'Image 2 is our finished 3D character. Redraw image 1 with the character from image 2: ' + KEEP + ' ' + keep +
            ('Everything else in the scene (town, hill, sky, light) stays exactly as in image 1. No text except the name on the sweater.'
             if kind == 'intro' else 'Whole sled and character visible, nothing cropped. ' + BG))

def make_sanki(card_id, master, draw, log=print, step=None, selftest=False):
    """3 rysunki (bok, pochylony, scena startowa) -> game/cards/<id>/sanki/ ; zwraca opis sprajtów do card.js."""
    step = step or (lambda *a: None)
    from concurrent.futures import ThreadPoolExecutor
    work = ROOT / 'studio' / 'work' / card_id; work.mkdir(parents=True, exist_ok=True)
    d = GAME / 'cards' / card_id / 'sanki'; d.mkdir(parents=True, exist_ok=True)
    tpl = {k: Image.open(SANKI_TPL / f'{k}.png').convert('RGB') for k in ('sled', 'duck', 'intro')}
    def job(k):
        if selftest: return tpl[k]
        log(f'Rysuję: {k}…')
        out = draw(sanki_prompt(k), [(tpl[k], 'image/png', 'Image 1: template'), (master, 'image/png', 'Image 2: the finished character')],
                   '16:9' if k == 'intro' else '4:3')
        out = out.convert('RGB').resize(tpl[k].size, Image.LANCZOS); out.save(work / f'sanki_{k}_raw.png'); return out
    step(40, 'Postać gotowa! Teraz rysujemy zjazd na sankach…', 92, 45)
    with ThreadPoolExecutor(3) as ex: raw = dict(zip(('sled', 'duck', 'intro'), ex.map(job, ('sled', 'duck', 'intro'))))
    step(92, 'Wycinamy tło i składamy grę…', 99, 5)
    C = SANKI_CUT
    def split(img, ax, ty):
        a = np.array(chroma_key(img).convert('RGBA')); a[a[..., 3] <= 40] = 0   # resztki cienia ze śniegu – inaczej sanki wiszą nad ziemią
        tail = np.zeros_like(a)
        tail[ty[0]:ty[1], 0:ax] = a[ty[0]:ty[1], 0:ax]; a[ty[0]:ty[1], 0:ax, 3] = 0
        return Image.fromarray(a), Image.fromarray(tail)
    body, tail = split(raw['sled'], C['ax'], C['ty'])
    bb, tb = body.getbbox(), tail.getbbox() or body.getbbox()
    x0, y0, x1, y1 = min(bb[0], tb[0]), min(bb[1], tb[1]), bb[2], bb[3]; S = C['h'] / (y1 - y0)
    def save(im, name):
        c = im.crop((x0, y0, x1, y1)); c = c.resize((round(c.width * S), round(c.height * S)), Image.LANCZOS); c.save(d / name, optimize=True); return c.size
    w, h = save(body, 'hero.png'); save(tail, 'tail.png')
    dbody, dtail = split(raw['duck'], C['dx'], C['dy'])
    save(dbody, 'duck.png'); save(dtail, 'duck_tail.png')
    raw['intro'].resize((1920, 1072), Image.LANCZOS).save(d / 'intro.jpg', quality=86)
    # liczby dla gry: środek sanek, przód płóz, kończyk szalika (w pikselach sprajtu)
    al = np.asarray(Image.open(d / 'hero.png'))[..., 3] > 128; ys, xs = np.nonzero(al)
    front = int(xs.max()) if len(xs) else w - 4
    return {'base': f'cards/{card_id}/sanki/', 'hero': dict(w=w, h=h, cx=round(w * .5), front=front,
            tailW=round((C['ax'] - x0) * S), tailY=round((C['ty'][0] - y0) * S), tailH=round((C['ty'][1] - C['ty'][0]) * S)),
            'duck': dict(tailW=round((C['dx'] - x0) * S), tailY=round((C['dy'][0] - y0) * S), tailH=round((C['dy'][1] - C['dy'][0]) * S))}


# ---------------------------------------------------------------- kartka 3: „Kula śnieżna”
# Wzorzec: kula z wymyślonym „Adamem” przy choince i pustą tabliczką (życzenia pisze strona, żeby mogły się zmieniać).
KULA = dict(cx=.499, cy=.438, r=.405, ground=.705, plaque=(.285, .822, .715, .925))   # geometria wzorca (ułamki szer./wys.)

KULA_POSES = [('globe', 'standing to the right of the tree, holding a wrapped gift'),
              ('globe_dance', 'dancing joyfully next to the tree with both arms raised high, one knee lifted'),
              ('globe_sleigh', 'sitting inside the sleigh on the left, holding the reins and waving'),
              ('globe_tree', 'sitting high up on a branch of the Christmas tree, legs dangling, waving'),
              ('globe_deer', 'standing next to the reindeer and gently petting its head')]

def make_kula(card_id, master, draw, log=print, step=None, selftest=False):
    """5 scen w kuli (z prezentem, taniec, w saniach, na choince, z reniferem) – strona zmienia je przy każdym potrząśnięciu."""
    step = step or (lambda *a: None)
    from concurrent.futures import ThreadPoolExecutor
    d = GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
    step(40, 'Postać gotowa! Teraz wkładamy ją do śnieżnej kuli…', 95, 40)
    def job(i):
        name, pose = KULA_POSES[i]; tpl = Image.open(TPL / 'kula' / f'{name}.png').convert('RGB')
        if selftest: out = tpl
        else:
            log(f'Rysuję kulę: {name}…')
            P = ('Image 1 is a Christmas snow globe card. Redraw Image 1 EXACTLY – same snow globe, glass, wooden base, the EMPTY golden '
                 'plaque (no text at all), houses, tree, sleigh, reindeer, gifts, yellow background, composition, sizes and light – but '
                 'replace the example person inside the globe with the character from Image 2, in exactly the same place and pose ('
                 + pose + '), fully visible. ' + EXAMPLE + KEEP + ' No text anywhere except the name knitted on the sweater. NO falling snow, '
                 'snowflakes, sparkles or glitter in the air inside the globe – the air is clear (falling snow is animated separately).')
            out = draw(P, [(tpl, 'image/png', 'Image 1: the card'), (master, 'image/png', 'Image 2: the finished character')], '1:1')
        out.convert('RGB').resize((1080, 1080), Image.LANCZOS).save(d / f'kula_{i}.jpg', quality=88)
        return f'cards/{card_id}/kula_{i}.jpg'
    with ThreadPoolExecutor(len(KULA_POSES)) as ex: imgs = list(ex.map(job, range(len(KULA_POSES))))
    return {'imgs': imgs, **KULA}


def make_card(card_id, name='', photo=None, backend=None, selftest=False, log=print, step=None, master=None, refit=False, photo2=None, game='lap-prezenty'):
    """Cały przepływ: zdjęcie -> postać wzorcowa -> 2 pozy (+ 2 lustrzane) + logo -> game/cards/<id>/.
    photo: ścieżka albo PIL. log(tekst) – szczegóły dla zespołu.
    step(procent, tekst, następny_procent, sekundy) – etap prostymi słowami dla użytkownika (pasek postępu)."""
    step = step or (lambda *a: None)
    from concurrent.futures import ThreadPoolExecutor
    if not re.fullmatch(r'[a-z0-9-]{2,40}', card_id): raise ValueError('id: małe litery, cyfry, myślniki')
    t0 = time.time()
    work = ROOT / 'studio' / 'work' / card_id; work.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)

    def draw(prompt, refs, aspect):
        """refs = [(PIL, mime, opis)] -> PIL RGB, przez wybrany silnik."""
        if backend == 'magnific': return magnific_image(prompt, refs, aspect=aspect)
        parts = [img_part(im, 'JPEG' if m == 'image/jpeg' else 'PNG') for im, m, _ in refs] + [{'text': prompt}]
        return gemini(IMAGE_MODEL, parts, image_out=True, aspect=aspect)

    # ---- 1. postać wzorcowa
    outfit = None
    if master is not None:                      # gotowa postać wzorcowa (--redo-poses): tylko nowe pozy i logo
        backend = backend or ('magnific' if _key('MAGNIFIC_API_KEY', 'magnific.key') else 'gemini')
    elif selftest:
        master = Image.new('RGB', (896, 1120), GREEN); log('Postać (test)')
    else:
        if not isinstance(photo, Image.Image): photo = Image.open(photo)
        from PIL import ImageOps
        photo = ImageOps.exif_transpose(photo).convert('RGB'); photo.thumbnail((1280, 1280))
        if photo2 is not None:
            if not isinstance(photo2, Image.Image): photo2 = Image.open(photo2)
            photo2 = ImageOps.exif_transpose(photo2).convert('RGB'); photo2.thumbnail((1280, 1280))
        backend = backend or ('magnific' if _key('MAGNIFIC_API_KEY', 'magnific.key') else 'gemini')
        log(f'Silnik: {backend} ({MAGNIFIC_MODEL if backend == "magnific" else IMAGE_MODEL})')
        brief = ''
        if backend == 'gemini':
            log('Sprawdzam zdjęcie…'); brief = describe_person(photo)
        log('Rysuję postać…')
        step(5, 'Oglądamy zdjęcie i rysujemy Twoją postać…', 40, 35)
        outfit = pick_outfit(card_id); log(f'   strój: {outfit}')
        refs = [(photo, 'image/jpeg', 'Image 1: photo of the person')]
        if photo2 is not None: refs.append((photo2, 'image/jpeg', 'Image 2: the same person from the side'))
        master = draw(master_prompt(brief, outfit, photo2 is not None, name), refs, '4:5')
        master.save(work / 'master.png')
        photo = photo2 = None          # dalej zdjęcie nie jest potrzebne – pozy powstają tylko z postaci

    if game in ('sanki', 'kula'):       # gra 2 (sanki) / kartka 3 (kula śnieżna): bez póz z workiem i logo
        info = make_sanki(card_id, master, draw, log, step, selftest) if game == 'sanki' else make_kula(card_id, master, draw, log, step, selftest)
        life = None
        if not selftest:
            try: life = life_icon(master)
            except Exception as e: log(f'   ikona życia pominięta: {e}')
        d = GAME / 'cards' / card_id; d.mkdir(parents=True, exist_ok=True)
        card = {'id': card_id, 'name': name, 'game': game, 'ai': True, game: info,
                'meta': {'seconds': round(time.time() - t0), 'outfit': outfit}}
        if life is not None: life.save(d / 'life_icon.png', optimize=True); card['life'] = f'cards/{card_id}/life_icon.png'
        (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
        log(f'Gotowe! ({card["meta"]["seconds"]} s)'); step(100, 'Gotowe!', 100, 0)
        return {'id': card_id, 'dir': str(d), 'game': game}

    # ---- 2. obie lewe pozy na JEDNYM obrazku (ten sam rozmiar i proporcje) + logo, równolegle
    def pair_job():
        tpl, masks, offs, baseline, gap = make_pair_template()
        best = None
        for attempt in range(1 if selftest else RETRIES + 1):
            if selftest:
                s_, dx, dy = rng.uniform(.93, 1.07), int(rng.integers(-35, 36)), int(rng.integers(-35, 36))
                fake = tpl.resize((round(tpl.width * s_), round(tpl.height * s_)))
                raw = Image.new('RGB', tpl.size, GREEN); raw.paste(fake, ((tpl.width - fake.width) // 2 + dx, (tpl.height - fake.height) // 2 + dy))
                raw = raw.resize((1344, 768))
            elif refit:                         # bez API: ten sam obrazek, nowe cięcie/ustawienie
                f = work / f'poses_raw{attempt}.png'
                if not f.exists(): break
                raw = Image.open(f).convert('RGB')
            else:
                log('Rysuję obie pozy' + (' – drugie podejście' if attempt else '') + '…')
                if attempt: step(70, 'Poprawiamy szczegóły, jeszcze chwilka…', 90, 40)
                refs = [(tpl, 'image/png', 'Image 1: pose sheet'), (master, 'image/png', 'Image 2: the finished character')]
                raw = draw(pair_prompt(), refs, '16:9')      # bez zdjęcia: model mieszał je z postacią (twarz, spojrzenie)
            raw.save(work / f'poses_raw{attempt}.png')
            res = fit_pair(raw, tpl, masks, offs, baseline, gap)
            lips_ok = all(game_lips(i, res[i][0], res[i][3]) for i in PAIR)
            # druga próba tylko, gdy obrazek jest naprawdę zepsuty (postaci zlepione, brak worka) –
            # każda kolejna generacja to ryzyko, że postać zgubi okulary itp.
            score = min(r[1]['iou'] for r in res.values()) + (0 if res[0][1]['split_clean'] else -.3) + (0 if lips_ok else -.3)
            for i in PAIR:
                res[i][1]['attempt'] = attempt
                log(f'   {POSES[i]}: worek na miejscu {res[i][1]["iou"]:.0%}')
            if best is None or score > best[0]: best = (score, res)
            if score >= MIN_POSE: break
        return best[1]

    logo_job = (lambda: None) if refit else (lambda: make_logo(master, name, draw, work, log, selftest))
    old = {}
    if refit and (GAME / 'cards' / card_id / 'card.js').exists():
        old = json.loads((GAME / 'cards' / card_id / 'card.js').read_text().split('=', 1)[1].rstrip().rstrip(';'))

    step(40, 'Postać gotowa! Teraz rysujemy, jak łapie prezenty…', 88, 40)
    with ThreadPoolExecutor(3) as ex:
        fpair = ex.submit(pair_job)
        flogo = ex.submit(logo_job)
        left = fpair.result()          # błąd (np. brak kredytów) przerywa całość
        try: lg = flogo.result()
        except SystemExit as e: lg = None; log(f'   logo pominięte: {e}')

    step(88, 'Wycinamy tło i ustawiamy postać w grze…', 98, 6)
    # ---- 3. prawe pozy = lustro lewych, dopasowane do worka prawej strony
    sprites, offsets, debug, meta = [None] * 4, [None] * 4, [None] * 4, {'align': [None] * 4}
    for i in range(4):
        tpl, mask, off = make_template(i)
        if i in left:
            aligned, info, mask, off = left[i]
        else:
            src = left[MIRROR[i]][0].transpose(Image.FLIP_LEFT_RIGHT)      # już w skali gry
            sb = src.getbbox()
            ys, xs = np.nonzero(mask > .5)                                   # dół i środek prawego oryginału
            px = int((xs.min() + xs.max()) / 2 - (sb[0] + sb[2]) / 2); j = MIRROR[i]; feet = HERO_POS[j][1] - left[j][3][1] + sb[3]          # stopy lewej pozy w grze
            py = int(feet - HERO_POS[i][1] + off[1] - sb[3])                  # ta sama linia ziemi po prawej
            canvas = Image.new('RGBA', tpl.size, (0, 0, 0, 0)); canvas.paste(src, (px, py), src)
            aligned, info = align(canvas, mask, sack_weight(tpl, mask), scale=1.0, lock_y=True)
            info['mirror_of'] = MIRROR[i]
            log(f'   {POSES[i]} (lustro): worek na miejscu {info["iou"]:.0%}')
        if info['iou'] < MIN_POSE: log(f'   UWAGA: {POSES[i]} – worek nie pasuje dobrze')
        sprites[i], offsets[i], debug[i] = aligned, off, (aligned, mask, off)
        meta['align'][i] = info

    # ---- 3b. imię na swetrze w lustrzanych pozach czytałoby się od tyłu – poprawiamy sam napis
    if clean_name(name) and not selftest and not refit:
        flipped = [i for i in range(4) if 'mirror_of' in meta['align'][i]] + \
                  [i for i in range(4) if 'mirror_of' not in meta['align'][i] and meta['align'][i].get('flipped')]
        if flipped:
            step(92, 'Poprawiamy napis na swetrze…', 98, 25)
            with ThreadPoolExecutor(len(flipped)) as ex:
                futs = {i: ex.submit(fix_mirrored_name, sprites[i], name, draw, log) for i in flipped}
                for i, f in futs.items():
                    try: sprites[i], why = f.result()
                    except SystemExit as e: why = f'pominięte: {e}'
                    meta['align'][i]['name_fix'] = why; log(f'   {POSES[i]}: napis – {why}')
                    debug[i] = (sprites[i],) + debug[i][1:]

    logo = None
    if lg:
        meta['logo'] = lg[2]
        if lg[2]['iou'] >= MIN_IOU: logo = (lg[0], lg[1])
        else: log('   logo się rozjechało – zostaje oryginalne')

    lips = [game_lips(i, sprites[i], offsets[i]) for i in range(4)]
    meta['lips'] = [bool(l) for l in lips]
    lips = [l or LIPS[i] for i, l in enumerate(lips)]        # brak futra -> linia oryginału
    log('Składam grę…')
    meta['seconds'] = round(time.time() - t0)
    if outfit: meta['outfit'] = outfit
    if old.get('meta', {}).get('outfit'): meta['outfit'] = old['meta']['outfit']
    life = None
    if not selftest:
        try: life = life_icon(master)
        except Exception as e: log(f'   ikona życia pominięta: {e}')
    d = write_card(card_id, sprites, offsets, name or old.get('name', ''), meta, logo, lips, life)
    if refit and old.get('logo'):            # logo zostaje to, które było
        p = d / 'card.js'; card = json.loads(p.read_text().split('=', 1)[1].rstrip().rstrip(';'))
        card['logo'] = old['logo']; meta.setdefault('logo', old.get('meta', {}).get('logo'))
        p.write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    debug_sheet(debug, work / 'check.png', lips)
    log(f'Gotowe! ({meta["seconds"]} s)')
    step(100, 'Gotowe!', 100, 0)
    return {'id': card_id, 'dir': str(d), 'check': str(work / 'check.png'), 'align': meta['align']}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--photo'); ap.add_argument('--id'); ap.add_argument('--name', default='')
    ap.add_argument('--backend', choices=['magnific', 'gemini'], help='domyślnie: magnific, jeśli jest klucz')
    ap.add_argument('--selftest', action='store_true', help='bez API: sprawdza wycinanie i wyrównanie')
    ap.add_argument('--logo-only', action='store_true', help='tylko nowe logo dla istniejącej kartki --id')
    ap.add_argument('--redo-poses', action='store_true', help='nowe pozy i logo z postaci work/<id>/master.png (bez zdjęcia)')
    ap.add_argument('--refit', action='store_true', help='bez API: kartka --id od nowa z już narysowanych obrazków (work/<id>)')
    args = ap.parse_args()
    if args.refit:
        m = Image.open(ROOT / 'studio' / 'work' / args.id / 'master.png').convert('RGB')
        r = make_card(args.id, args.name, master=m, refit=True); print(r['check']); return
    if args.logo_only:
        print(redo_logo(args.id, args.backend)); return
    if args.redo_poses:
        m = Image.open(ROOT / 'studio' / 'work' / args.id / 'master.png').convert('RGB')
        r = make_card(args.id, args.name, backend=args.backend, master=m); print(r['check']); return
    if not args.selftest and (not args.photo or not args.id): ap.error('podaj --photo i --id (albo --selftest)')
    r = make_card(args.id or 'selftest', args.name, args.photo, args.backend, args.selftest)
    print(f'Kontrola (fioletowa linia = krawędź worka w grze): {r["check"]}')
    print(f'Gra: game/index.html?card={r["id"]}')


if __name__ == '__main__':
    main()
