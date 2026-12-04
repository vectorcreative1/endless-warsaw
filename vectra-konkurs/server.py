#!/usr/bin/env python3
"""
Konkurs Vectra „Łap prezenty” – lokalny serwer prototypu.

  python3 server.py                     # http://127.0.0.1:8770
  python3 server.py --selftest          # bez Nano Banana (postać testowa) – sprawdzenie przepływu
  python3 server.py --dzisiek-postcard  # jednorazowo: pocztówka z Dziśkiem (1 wywołanie Nano Banana)

Postać z twarzą gracza robi ten sam kod co kartki (kartki-prototype/studio/make_card.py),
tylko pliki trafiają tutaj: site/cards/<id>/ (gra) i studio/work/<id>/ (postać wzorcowa).
Zdjęcie żyje tylko w pamięci na czas generacji. E-mail nigdy nie wychodzi z serwera (ranking pokazuje imię i główkę).
"""
import argparse, base64, io, json, posixpath, re, secrets, sqlite3, sys, threading, time, urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from PIL import Image, ImageOps

KONKURS = Path(__file__).resolve().parent
SITE = KONKURS / 'site'
DATA = KONKURS / 'data'
KARTKI = KONKURS.parent / 'kartki-prototype' / 'studio'
sys.path.insert(0, str(KARTKI))
import make_card as mc                     # noqa: E402

# make_card pisze do GAME/cards i ROOT/studio/work – przekierowujemy do folderu konkursu
mc.GAME = SITE
mc.ROOT = KONKURS

PORT = 8770
SELFTEST = False
JOBS = {}
BUSY = threading.Semaphore(2)              # najwyżej 2 generacje naraz
DB_LOCK = threading.Lock()
RUNS = {}                                  # run -> {pid, t, used}
LAST_RUN = {}                              # pid -> czas ostatniego biletu
EMAIL_RE = re.compile(r'^[^@\s]{1,64}@[^@\s]{1,190}\.[a-z]{2,24}$', re.I)

# te same liczby co CFG w site/game.html – serwer liczy, ile maksymalnie da się zdobyć w danym czasie
CFG = dict(startTick=650, minTick=220, levelBase=10, levelGrow=2, levelSpeed=.88, pointsPer=10)


def db():
    DATA.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DATA / 'konkurs.sqlite')
    c.execute('CREATE TABLE IF NOT EXISTS participants (pid TEXT PRIMARY KEY, token TEXT, name TEXT, email TEXT UNIQUE, '
              'card TEXT, consent TEXT, created REAL)')
    c.execute('CREATE TABLE IF NOT EXISTS best (pid TEXT PRIMARY KEY, score INTEGER, level INTEGER, t REAL)')
    return c


def card_ok(cid):
    return bool(cid) and re.fullmatch(r'[a-z0-9-]{2,40}', cid) and (SITE / 'cards' / cid / 'card.js').exists()


def avatar(cid):
    if card_ok(cid) and (SITE / 'cards' / cid / 'life_icon.png').exists(): return f'cards/{cid}/life_icon.png'
    return 'assets/life_icon.png'          # Dzisiek


def clean_name(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip()[:24]


def max_score(seconds):
    """Najwięcej punktów możliwe w tym czasie: każdy krok gry = złapany prezent (w praktyce dużo mniej)."""
    t, level, got, score = 0.0, 1, 0, 0
    while True:
        tick = max(CFG['minTick'], round(CFG['startTick'] * CFG['levelSpeed'] ** (level - 1))) / 1000
        if t + tick > seconds: break
        t += tick; score += CFG['pointsPer'] * level; got += 1
        if got >= CFG['levelBase'] + (level - 1) * CFG['levelGrow']: level += 1; got = 0
    return score, level


def top(pid=None, n=10):
    with DB_LOCK, db() as c:
        rows = c.execute('SELECT b.pid, b.score, b.level, p.name, p.card FROM best b JOIN participants p ON p.pid = b.pid '
                         'ORDER BY b.score DESC, b.t ASC').fetchall()
    out, me = [], None
    for i, (p, sc, lv, name, card) in enumerate(rows):
        row = {'pid': p, 'name': name, 'avatar': avatar(card), 'score': sc, 'level': lv, 'rank': i + 1}
        if i < n: out.append(row)
        if p == pid: me = row
    return {'top': out, 'me': me, 'total': len(rows)}


def participant(pid, token):
    with DB_LOCK, db() as c:
        r = c.execute('SELECT pid, token FROM participants WHERE pid = ?', (str(pid),)).fetchone()
    return bool(r) and secrets.compare_digest(r[1], str(token))


# ---------------------------------------------------------------- pocztówka (Pixar, ciekawsza perspektywa)
POSTCARD_SCENE = (
    "CAMERA: dramatic worm's-eye view — the camera is low near the snowy ground, tilted up, slightly to the side, "
    "wide-angle lens with strong perspective, so the character towers above the viewer against the sky.\n"
    "SCENE: a dynamic, exciting hero shot. The character leaps joyfully "
    "into the air on a snowy Christmas town square, holding a big open red Santa sack with both hands and catching "
    "colourful wrapped gifts that tumble down from above — a few gifts very close to the camera with soft depth of field, "
    "small sparkles and snow puffs. Warm golden evening light, glowing shop windows, string lights, a tall decorated "
    "Christmas tree in the background, gently falling snow. Colour palette dominated by warm Vectra yellow (#FFC800) "
    "and golden light, with red, white and deep navy blue accents.\n"
    "COMPOSITION: vertical 4:5, ONE continuous seamless scene filling the whole frame edge to edge — no borders, no "
    "frames, no panels, no flat colour bands. Because of the low camera, the upper part of the picture is naturally "
    "open glowing evening sky with falling snow (a title will be placed there later); the character is in the middle. "
    "The face is clearly visible, joyful, turned towards the viewer.\n"
    "No text, no letters, no numbers, no logos, no watermark.")


def postcard_prompt(mascot=False):
    if mascot:
        who = ("Image 1 is the mascot 'Dzisiek': a blue character with a rounded square head made of glossy, slightly "
               "translucent blue gel, big friendly eyes, wide smile, long thin arms and legs. Keep his design, colours "
               "and proportions exactly as in Image 1. He wears a red Santa hat.")
    else:
        who = ("Image 1 is the finished character. Keep the face, hairstyle, skin tone, body shape, clothes and every "
               "accessory EXACTLY as in Image 1. Do not add any hat, glasses, beard, jewellery or accessory that is not "
               "in Image 1, and do not remove any that is there.")
    return ("Create a festive Christmas illustration as a high-quality 3D animated film still in the style of a modern "
            "Pixar / Disney movie. Soft global illumination, rich materials, cinematic lighting.\n" + who + "\n" + POSTCARD_SCENE)


def draw_image(prompt, refs, aspect):
    if mc._key('MAGNIFIC_API_KEY', 'magnific.key'): return mc.magnific_image(prompt, refs, aspect=aspect)
    parts = [mc.img_part(im, 'PNG') for im, _, _ in refs] + [{'text': prompt}]
    return mc.gemini(mc.IMAGE_MODEL, parts, image_out=True, aspect=aspect)


def save_postcard(img, out):
    img = img.convert('RGB')
    img = ImageOps.fit(img, (1080, 1350), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True); img.save(out, quality=90)


def make_postcard(card_id, log=print):
    master = Image.open(KONKURS / 'studio' / 'work' / card_id / 'master.png').convert('RGB')
    log('Rysuję pocztówkę…')
    img = draw_image(postcard_prompt(), [(master, 'image/png', 'Image 1: the finished character')], '4:5')
    out = SITE / 'cards' / card_id / 'postcard.jpg'; save_postcard(img, out)
    p = SITE / 'cards' / card_id / 'card.js'
    card = json.loads(p.read_text().split('=', 1)[1].rstrip().rstrip(';'))
    card['postcard'] = f'cards/{card_id}/postcard.jpg'
    p.write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')


def dzisiek_postcard():
    hero = Image.open(SITE / 'assets' / 'hero_top_left.png').convert('RGBA')
    ref = Image.new('RGB', (hero.width + 120, hero.height + 120), (255, 255, 255)); ref.paste(hero, (60, 60), hero)
    img = draw_image(postcard_prompt(mascot=True), [(ref, 'image/png', 'Image 1: the mascot Dzisiek')], '4:5')
    out = SITE / 'assets' / 'postcard_dzisiek.jpg'; save_postcard(img, out)
    print('Zapisano', out)


# ---------------------------------------------------------------- generacja postaci (zadanie w tle)
def run_job(job_id, name, photo, photo2=None):
    job = JOBS[job_id]
    log = lambda t: job['log'].append(t)
    def step(pct, text, nxt, secs):
        job['progress'] = {'pct': pct, 'text': text, 'next': nxt, 'secs': secs, 't': time.time()}
    try:
        with BUSY:
            job['status'] = 'running'
            mc.make_card(job_id, name, photo, selftest=SELFTEST, log=log, photo2=photo2,
                         step=lambda p, t, n, s: step(min(p, 85), t, min(n, 88), s))
            photo = photo2 = None
            if not SELFTEST:
                step(88, 'Rysujemy Twoją świąteczną pocztówkę…', 99, 35)
                try: make_postcard(job_id, log)
                except BaseException as e: log(f'   pocztówka pominięta: {e}')     # gra działa i bez niej (pocztówka Dziśka)
            try:
                import ai_mark
                ai_mark.mark_tree(SITE / 'cards' / job_id, KONKURS / 'studio' / 'work' / job_id)
            except Exception: pass
            step(100, 'Gotowe!', 100, 0)
            job['status'] = 'done'; job['result'] = {'card': job_id}
    except SystemExit as e:
        job['status'], job['error'] = 'error', str(e)
    except Exception as e:
        job['status'], job['error'] = 'error', f'{type(e).__name__}: {e}'
    finally:
        photo = photo2 = None


def slug(name):
    import unicodedata
    s = unicodedata.normalize('NFKD', name.replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:20] or 'gracz'
    return f'{s}-{secrets.token_hex(3)}'


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(SITE), **k)

    def end_headers(self):
        p = self.path.split('?', 1)[0]
        if p.endswith(('.html', '.js', '/')) or p.startswith('/api/'): self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, fmt, *a):
        if not (a and '/api/job/' in str(a[0])): super().log_message(fmt, *a)

    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def _body(self, limit):
        n = int(self.headers.get('Content-Length', 0))
        if n > limit: raise ValueError('za duże')
        return json.loads(self.rfile.read(n) or b'{}')

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if path == '/api/top':
            return self._json(200, top(q.get('pid', [''])[0]))
        if path == '/api/config':
            eng = 'test' if SELFTEST else ('magnific' if mc._key('MAGNIFIC_API_KEY', 'magnific.key') else
                                          'gemini' if mc._key('GEMINI_API_KEY', 'gemini.key') else None)
            return self._json(200, {'engine': eng, 'dzisiekPostcard': (SITE / 'assets' / 'postcard_dzisiek.jpg').exists()})
        if path.startswith('/api/job/'):
            j = JOBS.get(path.rsplit('/', 1)[-1])
            if not j: return self._json(404, {'error': 'brak zadania'})
            out = {k: j[k] for k in ('status', 'error', 'result')}
            if j.get('progress'): out['progress'] = dict(j['progress'], elapsed=round(time.time() - j['progress']['t'], 1))
            return self._json(200, out)
        if path.startswith('/api/master/'):              # podgląd narysowanej postaci (krok „Podoba się?”)
            cid = path.rsplit('/', 1)[-1]
            f = KONKURS / 'studio' / 'work' / cid / 'master.png'
            if not re.fullmatch(r'[a-z0-9-]{2,40}', cid): return self._json(404, {'error': 'brak postaci'})
            if not f.exists() and card_ok(cid): f = SITE / 'cards' / cid / 'hero_top_left.png'   # tryb testowy: bez postaci wzorcowej
            if not f.exists(): return self._json(404, {'error': 'brak postaci'})
            fc = f.with_name('master_cut.png') if f.name == 'master.png' else f
            if not fc.exists():
                try:
                    from popup_cut import cut
                    cut(f, fc, 900, 'green')
                except Exception: fc = f
            b = fc.read_bytes(); self.send_response(200); self.send_header('Content-Type', 'image/png')
            self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        clean = posixpath.normpath(urllib.parse.unquote(path))
        if clean in ('/', '/.'): self.path = '/index.html'
        elif clean.startswith('/api/') or '..' in clean: return self.send_error(404)
        return super().do_GET()

    def do_POST(self):
        origin = self.headers.get('Origin')
        if origin and urllib.parse.urlparse(origin).netloc != self.headers.get('Host'):
            return self._json(403, {'error': 'Niedozwolone źródło'})
        try:
            if self.path == '/api/make': return self.make()
            d = self._body(8192)
        except Exception:
            return self._json(400, {'error': 'Błędne dane'})
        if self.path == '/api/objection':                # „To ja i nie zgadzam się” z gry z postacią
            rec = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'page': str(d.get('page', ''))[:300], 'card': str(d.get('card', ''))[:80],
                   'contact': str(d.get('contact', ''))[:200], 'text': str(d.get('text', ''))[:1000]}
            DATA.mkdir(parents=True, exist_ok=True)
            with open(DATA / 'objections.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print('ZGŁOSZENIE „to ja i nie zgadzam się”:', rec['card'] or rec['page'], flush=True)
            return self._json(200, {'ok': True})
        if self.path == '/api/entry': return self.entry(d)
        if self.path == '/api/run': return self.run(d)
        if self.path == '/api/score': return self.score(d)
        return self.send_error(404)

    # zdjęcie -> postać (w tle)
    def make(self):
        if not SELFTEST and not (mc._key('MAGNIFIC_API_KEY', 'magnific.key') or mc._key('GEMINI_API_KEY', 'gemini.key')):
            return self._json(400, {'error': 'Serwer nie ma klucza do rysowania postaci'})
        d = self._body(14_000_000)
        c = d.get('consent') or {}
        # w konkursie tylko własne zdjęcie (bez opcji „ktoś bliski”)
        if not (c.get('who') == 'self' and c.get('self') is True): return self._json(400, {'error': 'Potrzebna Twoja zgoda'})
        name = mc.clean_name(str(d.get('name', '')))          # do 12 znaków – imię jest na swetrze
        if not name: return self._json(400, {'error': 'Wpisz imię'})
        try:
            photo = Image.open(io.BytesIO(base64.b64decode(str(d['photo']).split(',', 1)[-1]))); photo.load()
            photo2 = None                                     # nieobowiązkowe zdjęcie z boku
            if d.get('photo2'):
                photo2 = Image.open(io.BytesIO(base64.b64decode(str(d['photo2']).split(',', 1)[-1]))); photo2.load()
        except Exception:
            return self._json(400, {'error': 'Nie udało się odczytać zdjęcia'})
        job_id = slug(name)
        JOBS[job_id] = {'status': 'queued', 'log': [], 'error': None, 'result': None, 't': time.time(),
                        'progress': {'pct': 1, 'text': 'Zaczynamy…', 'next': 5, 'secs': 3, 't': time.time()}}
        rec = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'card': job_id, 'name': name, 'who': 'self',
               'checks': {'self': True}, 'side_photo': photo2 is not None, 'client_time': str(c.get('at', ''))[:40]}
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / 'photo_consents.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        threading.Thread(target=run_job, args=(job_id, name, photo, photo2), daemon=True).start()
        return self._json(200, {'id': job_id})

    # zapis do konkursu: imię + e-mail (+ postać)
    def entry(self, d):
        name, email, card = mc.clean_name(str(d.get('name', ''))), str(d.get('email', '')).strip().lower()[:254], str(d.get('card') or '')
        c = d.get('consent') or {}
        if not name: return self._json(400, {'error': 'Wpisz imię'})
        if not EMAIL_RE.match(email): return self._json(400, {'error': 'Sprawdź adres e-mail'})
        if not c.get('rules'): return self._json(400, {'error': 'Zaakceptuj regulamin konkursu'})
        if card and not card_ok(card): card = ''
        consent = json.dumps({'rules': True, 'marketing': bool(c.get('marketing')), 'at': time.strftime('%Y-%m-%dT%H:%M:%S')})
        with DB_LOCK, db() as con:
            r = con.execute('SELECT pid, token, card FROM participants WHERE email = ?', (email,)).fetchone()
            if r:          # PROTOTYP: ten sam e-mail = ten sam uczestnik (bez potwierdzania kodem – to dojdzie z serwerem)
                pid, token = r[0], r[1]
                con.execute('UPDATE participants SET name = ?, card = ?, consent = ? WHERE pid = ?', (name, card or r[2], consent, pid))
            else:
                pid, token = secrets.token_hex(6), secrets.token_urlsafe(18)
                con.execute('INSERT INTO participants VALUES (?,?,?,?,?,?,?)', (pid, token, name, email, card, consent, time.time()))
        return self._json(200, {'pid': pid, 'token': token, 'name': name, 'card': card})

    # bilet na jedną rozgrywkę – wynik sprawdzamy względem czasu, który minął od biletu
    def run(self, d):
        pid = str(d.get('pid', ''))
        if not participant(pid, d.get('token', '')): return self._json(403, {'error': 'Nieznany uczestnik'})
        now = time.time()
        if now - LAST_RUN.get(pid, 0) < 2: return self._json(429, {'error': 'za często'})
        LAST_RUN[pid] = now
        for k in [k for k, v in RUNS.items() if now - v['t'] > 4 * 3600]: RUNS.pop(k, None)
        run = secrets.token_urlsafe(12); RUNS[run] = {'pid': pid, 't': now}
        return self._json(200, {'run': run})

    def score(self, d):
        pid = str(d.get('pid', ''))
        if not participant(pid, d.get('token', '')): return self._json(403, {'error': 'Nieznany uczestnik'})
        r = RUNS.pop(str(d.get('run', '')), None)
        try: sc, lv = int(d.get('score', 0)), int(d.get('level', 1))
        except Exception: return self._json(400, {'error': 'zły wynik'})
        if not r or r['pid'] != pid: return self._json(400, {'error': 'Brak rozgrywki'})
        cap, cap_lv = max_score(time.time() - r['t'] + 2)
        if not (0 <= sc <= cap) or not (1 <= lv <= cap_lv + 1):
            print(f'ODRZUCONY WYNIK: {pid} {sc} pkt / poziom {lv} (maks. {cap} w tym czasie)', flush=True)
            return self._json(400, {'error': 'Wynik się nie zgadza z czasem gry'})
        with DB_LOCK, db() as c:
            c.execute('INSERT INTO best VALUES (?,?,?,?) ON CONFLICT(pid) DO UPDATE SET '
                      'score=excluded.score, level=excluded.level, t=excluded.t WHERE excluded.score > best.score',
                      (pid, sc, lv, time.time()))
        return self._json(200, top(pid))


def make_santa():
    """Gotowa postać do wyboru: modny Mikołaj z kartek (puchowa kurtka SANTA). Pozy z workiem + pocztówka – raz, z jego postaci wzorcowej."""
    src = KARTKI / 'work' / 'mikolaj' / 'master.png'
    work = KONKURS / 'studio' / 'work' / 'santa'; work.mkdir(parents=True, exist_ok=True)
    master = Image.open(src).convert('RGB'); master.save(work / 'master.png')
    mc.make_card('santa', 'SANTA', master=master, log=print)     # napis z kurtki – w lustrzanych pozach poprawiany, nie odwrócony
    p = SITE / 'cards' / 'santa' / 'card.js'
    card = json.loads(p.read_text().split('=', 1)[1].rstrip().rstrip(';'))
    card['name'] = 'Santa'; card['ai'] = False if card.get('ai') is None else card['ai']
    p.write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    make_postcard('santa')
    print('Gotowe: site/cards/santa/')


def main():
    global SELFTEST, PORT
    ap = argparse.ArgumentParser(); ap.add_argument('--port', type=int, default=PORT)
    ap.add_argument('--selftest', action='store_true'); ap.add_argument('--dzisiek-postcard', action='store_true')
    ap.add_argument('--make-santa', action='store_true')
    a = ap.parse_args()
    if a.dzisiek_postcard: return dzisiek_postcard()
    if a.make_santa: return make_santa()
    SELFTEST, PORT = a.selftest, a.port
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    print(f'Konkurs Vectra: http://127.0.0.1:{PORT}' + ('  (TRYB TESTOWY – bez Nano Banana)' if SELFTEST else ''))
    try: srv.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__':
    main()
