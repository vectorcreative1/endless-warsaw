#!/usr/bin/env python3
"""
Kartki – lokalny serwer prototypu: strona do wgrania zdjęcia -> generacja 4 póz -> gra.

  python3 studio/server.py              # http://127.0.0.1:8765
  python3 studio/server.py --selftest   # bez API: zamiast Nano Banana oryginalne pozy (test przepływu)

Zdjęcie nie jest zapisywane na dysk: przychodzi z przeglądarki (zmniejszone do 1280 px),
żyje tylko w pamięci na czas generacji i jest odrzucane po stworzeniu postaci.
"""
import argparse, subprocess, base64, hashlib, io, json, struct, posixpath, re, secrets, sqlite3, sys, threading, time, unicodedata, urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
import popup_card
import walka_make, ai_mark, siatka_make, wrozba_make
import sniezki_make
import rodzina_make, chor_make, zestaw_make

STUDIO = Path(__file__).resolve().parent
JOBS = {}            # id -> {status, log[], error, result}
SELFTEST = False
PORT = 8765
BUSY = threading.Semaphore(2)    # najwyżej 2 generacje naraz
KEYDIR = Path.home() / '.config' / 'kartki'
# --public: serwis wystawiony do internetu (tunel). Strona do robienia kartek tylko z kodem dostępu
# (link ?k=..., potem ciasteczko), limit generacji na dzień, klucza API nie da się zmienić przez stronę.
# Gry (/game/...) są otwarte – to je się wysyła znajomym.
PUBLIC = False
ACCESS = ''
DAILY = 40
MADE = {}            # data -> ile generacji

def access_key():
    f = KEYDIR / 'access.key'
    if not f.exists():
        KEYDIR.mkdir(parents=True, exist_ok=True); f.touch(mode=0o600); f.write_text(secrets.token_urlsafe(9))
    return f.read_text().strip()

DENIED = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
          '<title>Kartki</title><body style="font:20px system-ui;text-align:center;padding:80px 20px;background:#ffd84a">'
          '<p>Ta strona jest na razie dostępna tylko z zaproszeniem.</p></body>').encode()


def engine():
    """Którym silnikiem rysujemy: magnific (preferowany), gemini albo None (brak klucza)."""
    if SELFTEST: return 'test'
    if mc._key('MAGNIFIC_API_KEY', 'magnific.key'): return 'magnific'
    if mc._key('GEMINI_API_KEY', 'gemini.key'): return 'gemini'
    return None


# ---- wspólny ranking wszystkich kartek: najlepszy wynik każdej kartki (imię + główka z kartki)
DB = STUDIO / 'work' / 'ranking.sqlite'
DB_LOCK = threading.Lock()
LAST_POST = {}          # card -> czas ostatniego wyniku (ochrona przed zasypywaniem)

def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute('CREATE TABLE IF NOT EXISTS best (card TEXT PRIMARY KEY, score INTEGER, level INTEGER, t REAL)')
    return c

def card_info(cid):
    """Imię i główka z card.js – nie z przeglądarki (nikt nie wpisze sobie cudzego imienia)."""
    f = mc.GAME / 'cards' / cid / 'card.js'
    if not re.fullmatch(r'[a-z0-9-]{2,40}', cid) or not f.exists(): return None
    try: c = json.loads(f.read_text().split('=', 1)[1].rstrip().rstrip(';'))
    except Exception: return None
    return {'name': (c.get('name') or 'Gracz')[:24], 'avatar': c.get('life') or 'assets/life_icon.png'}

GAME_URL = {'lap-prezenty': '/game/index.html', 'sanki': '/game/sanki/index.html', 'kula': '/game/kula/index.html',
            'popup': '/game/popup/index.html', 'walka': '/game/walka/index.html', 'sniezki': '/game/sniezki/index.html', 'siatka': '/game/siatka/index.html', 'wrozba': '/game/wrozba/index.html',
            'bombki': '/game/bombki/index.html', 'chor': '/game/chor/index.html', 'oplatek': '/game/oplatek/index.html', 'zestaw': '/game/zestaw/index.html'}

def all_cards():
    """Wszystkie gry i kartki zrobione na tym serwerze (także przez znajomych z linku) – do listy „Moje gry i kartki”."""
    out = []; hid = hidden_cards()
    for f in (mc.GAME / 'cards').glob('*/card.js'):
        if f.parent.name in hid: continue
        try: c = json.loads(f.read_text().split('=', 1)[1].rstrip().rstrip(';'))
        except Exception: continue
        g = c.get('game') or 'lap-prezenty'
        if g not in GAME_URL: continue
        st = f.stat(); cid = f.parent.name
        th = f.parent / 'thumb.jpg'
        out.append({'id': cid, 'game': g, 'names': c.get('people') or [c.get('name') or ''], 'firm': c.get('firm', ''),
                    't': int(getattr(st, 'st_birthtime', st.st_mtime) * 1000),
                    'thumb': f'cards/{cid}/thumb.jpg?v={int(th.stat().st_mtime)}' if th.exists() else None,
                    'av': c.get('life')})
    return sorted(out, key=lambda x: -x['t'])


def make_thumb(cid, game):
    """Miniatura gry do listy (w tle, po zrobieniu): otwiera grę w niewidocznym Chrome i robi zrzut."""
    if game not in GAME_URL or SELFTEST: return
    url = f'http://127.0.0.1:{PORT}{GAME_URL[game]}?card={cid}' + ('&preview=1' if game in ('walka', 'sniezki', 'siatka', 'wrozba', 'bombki', 'chor', 'oplatek', 'zestaw') else '')
    def run():
        try: subprocess.run(['node', str(STUDIO / 'thumbs.mjs'), url, str(mc.GAME / 'cards' / cid / 'thumb.jpg'), game], timeout=120, capture_output=True)
        except Exception: pass
    threading.Thread(target=run, daemon=True).start()


def top(card=None, n=10):
    with DB_LOCK, db() as c:
        rows = c.execute('SELECT card, score, level FROM best ORDER BY score DESC, t ASC').fetchall()
    out, me = [], None
    for i, (cid, sc, lv) in enumerate(rows):
        info = card_info(cid)
        if not info: continue
        row = dict(info, card=cid, score=sc, level=lv, rank=len(out) + 1 if len(out) < n else None)
        if len(out) < n: out.append(row)
        if cid == card: me = dict(row, rank=i + 1)
    return {'top': out, 'me': me, 'total': len(rows)}

def slug(name):
    s = unicodedata.normalize('NFKD', name.replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:24] or 'kartka'
    return f'{s}-{secrets.token_hex(2)}'


def hero_master(hid):
    """Postać wzorcowa z wcześniejszej kartki (zdjęcia nie ma – zostaje tylko narysowana postać)."""
    if not re.fullmatch(r'[a-z0-9-]{2,40}', hid or ''): return None
    f = STUDIO / 'work' / hid / 'master.png'
    return f if f.exists() else None


HIDDEN = STUDIO / 'work' / 'hidden.json'          # osoby usunięte z profilu (po imieniu)

HIDDEN_CARDS = STUDIO / 'work' / 'hidden_cards.json'   # gry i kartki usunięte z listy „Moje gry” (link nadal działa)

def hidden_cards():
    try: return set(json.loads(HIDDEN_CARDS.read_text()))
    except Exception: return set()


def hidden():
    try: return set(json.loads(HIDDEN.read_text()))
    except Exception: return set()


# ---- gra przez internet: pokoje WebSocket (serwer tylko przekazuje wiadomości między dwoma graczami)
CONSENT_LOCK = threading.Lock()
ROOMS = {}            # kod -> {'host': handler, 'guest': handler}
ROOMS_LOCK = threading.Lock()

def ws_send(h, text):
    data = text.encode()
    n = len(data)
    head = bytes([0x81]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack('>H', n) if n < 65536 else bytes([127]) + struct.pack('>Q', n))
    with h.ws_lock: h.wfile.write(head + data); h.wfile.flush()

def ws_recv(h):
    """Jedna wiadomość tekstowa od przeglądarki (None = rozłączenie)."""
    while True:
        b = h.rfile.read(2)
        if len(b) < 2: return None
        op, ln = b[0] & 15, b[1] & 127
        if ln == 126: ln = struct.unpack('>H', h.rfile.read(2))[0]
        elif ln == 127: ln = struct.unpack('>Q', h.rfile.read(8))[0]
        if ln > 1 << 16: return None
        mask = h.rfile.read(4) if b[1] & 128 else b'\0\0\0\0'
        data = bytes(c ^ mask[i % 4] for i, c in enumerate(h.rfile.read(ln)))
        if op == 8: return None
        if op == 9:
            with h.ws_lock: h.wfile.write(bytes([0x8A, len(data)]) + data); h.wfile.flush()
            continue
        if op in (1, 0): return data.decode(errors='replace')


def heroes():
    """Wszystkie osoby, które mają postać wzorcową (najnowsza kartka danej osoby) – do profilu i wyboru „kto gra”."""
    seen, out = set(), []
    masters = sorted((STUDIO / 'work').glob('*/master.png'), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in masters:
        hid = f.parent.name; info = card_info(hid)
        if not info or not info.get('name') or info['name'] == 'Gracz': continue
        key = info['name'].strip().lower()
        if key in seen or key in hidden(): continue
        seen.add(key); out.append(dict(info, id=hid))
    return out


def run_job(job_id, name, photo, photo2=None, game='lap-prezenty', master=None, people=None, extra=None):
    extra = extra or {}
    job = JOBS[job_id]
    log = lambda t: job['log'].append(t)
    try:
        with BUSY:
            job['status'] = 'running'
            def step(pct, text, nxt, secs):
                job['progress'] = {'pct': pct, 'text': text, 'next': nxt, 'secs': secs, 't': time.time()}
            if game == 'popup':
                job['result'] = popup_card.make_popup(job_id, people, firm=extra.get('firm', ''), genre=extra.get('genre', ''), log=log, step=step, selftest=SELFTEST)
            elif game == 'sniezki':
                job['result'] = sniezki_make.make_sniezki(job_id, people, log=log, step=step, selftest=SELFTEST)
            elif game == 'walka':
                job['result'] = walka_make.make_walka(job_id, people, log=log, step=step, selftest=SELFTEST)
            elif game == 'siatka':
                job['result'] = siatka_make.make_siatka(job_id, people, log=log, step=step, selftest=SELFTEST)
            elif game == 'chor':
                job['result'] = chor_make.make_chor4(job_id, people, extra.get('firm', ''), log=log, step=step, selftest=SELFTEST)
            elif game in rodzina_make.GAMES:
                job['result'] = rodzina_make.make(job_id, game, people, extra, log=log, step=step, selftest=SELFTEST)
            elif game == 'zestaw':
                job['result'] = zestaw_make.make_zestaw(job_id, people, log=log, step=step, selftest=SELFTEST)
            elif game == 'wrozba':
                job['result'] = wrozba_make.make_wrozba(job_id, people[0], extra or {}, log=log, step=step, selftest=SELFTEST)
            elif game == 'hero':
                job['result'] = popup_card.make_hero(job_id, name, photo, photo2, log=log, step=step, selftest=SELFTEST)
            else:
                job['result'] = mc.make_card(job_id, name, photo, selftest=SELFTEST, log=log, step=step, photo2=photo2, game=game, master=master)
            job['status'] = 'done'
            try: ai_mark.mark_tree(mc.GAME / 'cards' / job_id, mc.GAME / 'sniezki' / 'people', mc.GAME / 'walka' / 'assets', mc.GAME / 'siatka' / 'people', STUDIO / 'work' / job_id, mc.GAME / 'cards' / (people[0][1] if people else job_id) / 'wrozba')   # oznaczenie AI w plikach
            except Exception: pass
            if game != 'hero': make_thumb(job_id, game)
    except SystemExit as e:          # make_card kończy się sys.exit przy błędach API
        job['status'], job['error'] = 'error', str(e)
    except Exception as e:
        job['status'], job['error'] = 'error', f'{type(e).__name__}: {e}'
    finally:
        photo = None                 # zdjęcie znika razem z wątkiem


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(mc.ROOT), **k)

    _set_cookie = False

    def end_headers(self):
        if self._set_cookie:
            self.send_header('Set-Cookie', f'kk={ACCESS}; Max-Age=5184000; Path=/; HttpOnly; Secure; SameSite=Lax')
        # strona i gra zawsze świeże (inaczej przeglądarka pokazuje starą wersję z pamięci)
        p = self.path.split('?', 1)[0]
        if p.endswith(('.html', '.js', '/')) or p.startswith('/api/'):
            self.send_header('Cache-Control', 'no-store')
        elif p.startswith('/game/'):                     # obrazki i dźwięki: przeglądarka sprawdza, czy są nowsze (prototyp ciągle się zmienia)
            self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def log_message(self, fmt, *a):
        if not (a and '/api/job/' in str(a[0])): super().log_message(fmt, *a)

    def _allowed(self):
        if not PUBLIC: return True
        if secrets.compare_digest(self.headers.get('X-Kartki-K', ''), ACCESS): return True   # przeglądarka bez ciasteczek
        c = self.headers.get('Cookie', '')
        return any(secrets.compare_digest(p.strip(), 'kk=' + ACCESS) for p in c.split(';'))

    def _denied(self):
        self.send_response(403); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(DENIED))); self.end_headers(); self.wfile.write(DENIED)

    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def ws_room(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        room = re.sub(r'[^A-Z0-9]', '', q.get('room', [''])[0].upper())[:8]; role = q.get('role', [''])[0]
        key = self.headers.get('Sec-WebSocket-Key', '')
        if not room or role not in ('host', 'guest') or not key or 'websocket' not in self.headers.get('Upgrade', '').lower():
            return self.send_error(400)
        with ROOMS_LOCK:
            r = ROOMS.setdefault(room, {})
            if role in r or len(ROOMS) > 200: return self.send_error(409)
            if role == 'guest' and 'host' not in r: ROOMS.pop(room, None) if not r else None; return self.send_error(404)
            r[role] = self
        acc = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        self.ws_lock = threading.Lock()
        self.send_response(101); self.send_header('Upgrade', 'websocket'); self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', acc); SimpleHTTPRequestHandler.end_headers(self)
        self.wfile.flush(); self.close_connection = True
        other = 'guest' if role == 'host' else 'host'
        try:
            if role == 'guest':
                ws_send(self, '{"t":"hello"}'); ws_send(ROOMS[room]['host'], '{"t":"join"}')
            while True:
                msg = ws_recv(self)
                if msg is None: break
                peer = ROOMS.get(room, {}).get(other)
                if peer:
                    try: ws_send(peer, msg)
                    except Exception: pass
        except Exception: pass
        finally:
            with ROOMS_LOCK:
                r = ROOMS.get(room, {})
                if r.get(role) is self: r.pop(role, None)
                peer = r.get(other)
                if not r: ROOMS.pop(room, None)
            if peer:
                try: ws_send(peer, '{"t":"bye"}')
                except Exception: pass

    def do_GET(self):
        if self.path.startswith(('/ws/walka', '/ws/sniezki', '/ws/sanki', '/ws/siatka')):
            return self.ws_room()
        if self.path == '/favicon.ico':
            self.path = '/game/ui/favicon.ico'
        elif self.path.split('?', 1)[0].rstrip('/') in ('/prywatnosc', '/usun-dane'):   # publiczne: polityka i usuwanie danych (wymaga ich Facebook/Google)
            self.path = '/studio/legal/' + self.path.split('?', 1)[0].strip('/') + '.html'
        elif self.path.split('?', 1)[0] in ('/', '/index.html', '/studio/upload.html'):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            with_k = PUBLIC and secrets.compare_digest(q.get('k', [''])[0], ACCESS)
            if not with_k and not self._allowed(): return self._denied()
            # link z kodem: strona od razu (bez przekierowania – w komunikatorach ciasteczka bywają blokowane
            # i przekierowanie się zapętlało) + ciasteczko na 60 dni, jeśli przeglądarka je przyjmie
            self._set_cookie = with_k
            self.path = '/studio/upload.html'
        elif self.path == '/api/config':
            return self._json(200, {'engine': engine()})
        elif self.path.startswith('/api/top'):            # ranking widzą wszyscy gracze (bez kodu)
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            return self._json(200, top(q.get('card', [''])[0]))
        elif self.path.startswith(('/api/', '/check/')) and not self._allowed():
            return self._json(403, {'error': 'Brak dostępu'})
        elif self.path.split('?')[0] == '/api/cards':
            if not self._allowed(): return self._json(403, {'error': 'Brak dostępu'})
            return self._json(200, {'cards': all_cards()})
        elif self.path.split('?')[0] == '/api/heroes':
            if not self._allowed(): return self._json(403, {'error': 'Brak dostępu'})
            return self._json(200, {'heroes': heroes()})
        elif self.path.startswith('/api/master/'):         # podgląd świeżo narysowanej postaci (krok „Podoba się?”)
            if not self._allowed(): return self._json(403, {'error': 'Brak dostępu'})
            f = hero_master(self.path.rsplit('/', 1)[-1].split('?')[0])
            if not f: return self._json(404, {'error': 'brak postaci'})
            fc = f.with_name('master_cut.png')                  # bez zielonego tła (wycinane raz)
            if not fc.exists():
                from popup_cut import cut
                cut(f, fc, 900, 'green')
            b = fc.read_bytes(); self.send_response(200); self.send_header('Content-Type', 'image/png'); self.send_header('Content-Length', str(len(b)))
            self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b); return
        elif self.path.startswith('/api/hero/'):           # „zalogowany” bohater: czy jego postać jest jeszcze na serwerze
            hid = self.path.rsplit('/', 1)[-1].split('?')[0]
            info = card_info(hid) if hero_master(hid) else None
            if not info: return self._json(404, {'error': 'brak postaci'})
            return self._json(200, dict(info, id=hid))
        elif self.path.startswith('/api/job/'):
            j = JOBS.get(self.path.rsplit('/', 1)[-1])
            if not j: return self._json(404, {'error': 'brak zadania'})
            out = {k: j[k] for k in ('status', 'log', 'error', 'result')}
            pr = j.get('progress')
            if pr: out['progress'] = dict(pr, elapsed=round(time.time() - pr['t'], 1))
            return self._json(200, out)
        elif self.path.startswith('/check/'):
            cid = re.sub(r'[^a-z0-9-]', '', self.path.split('/')[2].split('?')[0])
            self.path = f'/studio/work/{cid}/check.png'
        else:   # tylko gra i strona; nie wystawiamy reszty dysku (work/, skrypty). normpath łapie /game/../
            clean = posixpath.normpath(urllib.parse.unquote(self.path.split('?', 1)[0].split('#', 1)[0]))
            if not (clean.startswith(('/game/', '/studio/legal/')) or clean == '/studio/upload.html'):
                return self.send_error(404)
        return super().do_GET()

    def do_POST(self):
        # tylko z naszej własnej strony (inna strona w przeglądarce nie może tu nic wysłać)
        origin = self.headers.get('Origin')
        if origin and urllib.parse.urlparse(origin).netloc != self.headers.get('Host'):
            return self._json(403, {'error': 'Niedozwolone źródło'})
        n = int(self.headers.get('Content-Length', 0))
        if self.path == '/api/objection':                 # „To ja i nie zgadzam się” – zgłoszenie z kartki/gry (bez kodu, krótkie)
            try:
                d = json.loads(self.rfile.read(min(n, 4096)))
                rec = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'page': str(d.get('page', ''))[:300], 'card': str(d.get('card', ''))[:80],
                       'contact': str(d.get('contact', ''))[:200], 'text': str(d.get('text', ''))[:1000]}
                with CONSENT_LOCK, open(STUDIO / 'objections.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                print('ZGŁOSZENIE „to ja i nie zgadzam się”:', rec['card'] or rec['page'], flush=True)
                return self._json(200, {'ok': True})
            except Exception: return self._json(400, {'error': 'Błędne zgłoszenie'})
        if self.path == '/api/feedback':                  # „Zostaw swój feedback” ze stopki – komentarz / pytanie (bez kodu, krótkie)
            try:
                d = json.loads(self.rfile.read(min(n, 8192)))
                text = str(d.get('text', '')).strip()[:2000]
                if len(text) < 3: return self._json(400, {'error': 'Napisz kilka słów'})
                rec = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'kind': str(d.get('kind', ''))[:20], 'contact': str(d.get('contact', ''))[:200],
                       'page': str(d.get('page', ''))[:300], 'text': text}
                with CONSENT_LOCK, open(STUDIO / 'feedback.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                print('FEEDBACK:', rec['kind'], text[:80], flush=True)
                return self._json(200, {'ok': True})
            except Exception: return self._json(400, {'error': 'Błędne zgłoszenie'})
        if self.path == '/api/score':                     # wynik z gry – bez kodu, ale tylko dla istniejącej kartki
            try:
                d = json.loads(self.rfile.read(min(n, 2048)))
                cid, sc, lv = str(d.get('card', '')), int(d.get('score', 0)), int(d.get('level', 1))
            except Exception: return self._json(400, {'error': 'zły wynik'})
            if not card_info(cid) or not (0 <= sc <= 100000) or not (1 <= lv <= 500): return self._json(400, {'error': 'zły wynik'})
            now = time.time()
            if now - LAST_POST.get(cid, 0) < 5: return self._json(429, {'error': 'za często'})
            LAST_POST[cid] = now
            with DB_LOCK, db() as c:
                c.execute('INSERT INTO best VALUES (?,?,?,?) ON CONFLICT(card) DO UPDATE SET '
                          'score=excluded.score, level=excluded.level, t=excluded.t WHERE excluded.score > best.score',
                          (cid, sc, lv, now))
            return self._json(200, top(cid))
        if not self._allowed(): return self._json(403, {'error': 'Brak dostępu'})
        if self.path == '/api/hero/delete':                # „Usuń” / „Spróbuj jeszcze raz” zaraz po narysowaniu: usuwa postać i wszystko z niej naprawdę
            try: hid = str(json.loads(self.rfile.read(min(n, 2048))).get('id', ''))
            except Exception: hid = ''
            j = JOBS.get(hid)
            if not re.fullmatch(r'[a-z0-9-]{2,40}', hid) or not j or time.time() - j.get('t', 0) > 86400:
                return self._json(404, {'error': 'Tę postać można usunąć tylko zaraz po zrobieniu – napisz do nas'})
            import shutil
            for d in (mc.GAME / 'cards' / hid, STUDIO / 'work' / hid): shutil.rmtree(d, ignore_errors=True)
            JOBS.pop(hid, None); return self._json(200, {'ok': True})
        if self.path == '/api/cards/hide':                 # „usuń” w Moje gry – znika z listy (link u znajomych dalej działa)
            try: cid = str(json.loads(self.rfile.read(min(n, 2048))).get('id', ''))
            except Exception: cid = ''
            if not re.fullmatch(r'[a-z0-9-]{2,60}', cid) or not (mc.GAME / 'cards' / cid / 'card.js').exists(): return self._json(404, {'error': 'brak gry'})
            h = hidden_cards(); h.add(cid); HIDDEN_CARDS.write_text(json.dumps(sorted(h)))
            return self._json(200, {'ok': True})
        if self.path == '/api/heroes/hide':                # „usuń z profilu” – ukrywa osobę (wszystkie jej postacie) po imieniu
            try: hid = str(json.loads(self.rfile.read(min(n, 2048))).get('id', ''))
            except Exception: hid = ''
            info = card_info(hid)
            if not info: return self._json(404, {'error': 'brak osoby'})
            h = hidden(); h.add(info['name'].strip().lower()); HIDDEN.write_text(json.dumps(sorted(h), ensure_ascii=False))
            return self._json(200, {'ok': True})
        if self.path == '/api/wishes':                    # życzenia do kuli śnieżnej (wpisane w czasie robienia kartki)
            try:
                d = json.loads(self.rfile.read(min(n, 8192))); cid = str(d.get('id', ''))
                wishes = [re.sub(r'\s+', ' ', str(w)).strip()[:90] for w in (d.get('wishes') or [])][:6]
                wishes = [w for w in wishes if w]
            except Exception: return self._json(400, {'error': 'złe dane'})
            job = JOBS.get(cid)
            p = mc.GAME / 'cards' / cid / 'card.js'
            if not job or job['status'] != 'done' or not p.exists(): return self._json(409, {'error': 'kartka jeszcze niegotowa'})
            card = json.loads(p.read_text().split('=', 1)[1].rstrip().rstrip(';'))
            if card.get('game') != 'kula': return self._json(400, {'error': 'to nie kula'})
            card['wishes'] = wishes
            p.write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
            return self._json(200, {'ok': True, 'wishes': len(wishes)})
        if self.path == '/api/key':
            if PUBLIC: return self._json(403, {'error': 'Niedostępne'})
            try: key = str(json.loads(self.rfile.read(min(n, 4096))).get('key', '')).strip()
            except Exception: key = ''
            if not re.fullmatch(r'[A-Za-z0-9_\-.]{16,200}', key): return self._json(400, {'error': 'To nie wygląda na klucz API'})
            KEYDIR.mkdir(parents=True, exist_ok=True)
            f = KEYDIR / 'magnific.key'
            f.touch(mode=0o600); f.chmod(0o600); f.write_text(key)
            return self._json(200, {'engine': engine()})
        if self.path != '/api/make': return self.send_error(404)
        if not SELFTEST and not engine(): return self._json(400, {'error': 'Najpierw wklej klucz Magnific (u góry strony)'})
        if n > 14_000_000: return self._json(413, {'error': 'Zdjęcie jest za duże'})
        try:
            data = json.loads(self.rfile.read(n))
            name = mc.clean_name(str(data.get('name', '')))     # maks. mc.NAME_MAX znaków
            if data.get('game') == 'popup':                 # kartka pop-up: do 5 osób z profilu, bez zdjęć
                people = []
                for hid in (data.get('heroes') or [])[:5]:
                    src = hero_master(str(hid)) if hid else None
                    info = card_info(str(hid)) if src else None
                    people.append((info['name'], Image.open(src).convert('RGB')) if info else None)
                if not any(people): return self._json(400, {'error': 'Wybierz przynajmniej jedną osobę'})
                if not all(people): return self._json(400, {'error': 'Wybierz osobę na każde miejsce'})
                extra = {'firm': re.sub(r'\s+', ' ', str(data.get('firm', ''))).strip()[:40],
                         'genre': str(data.get('genre', '')) if str(data.get('genre', '')) in popup_card.GENRES else ''}
                return self._start(people[0][0], None, None, 'popup', people=people, extra=extra)
            if data.get('game') == 'sniezki':               # bitwa na śnieżki: 1–6 różnych osób z profilu
                ids = list(dict.fromkeys(str(h) for h in (data.get('heroes') or []) if h))[:6]
                people = [(card_info(h)['name'], h) for h in ids if hero_master(h) and card_info(h)]
                if not people or len(people) != len(ids): return self._json(400, {'error': 'Wybierz osoby z profilu'})
                return self._start(people[0][0], None, None, 'sniezki', people=people)
            if data.get('game') == 'chor':                  # rodzinny chór: 3–5 osób (też nasz Mikołaj / Mikołajka), firma i gatunek piosenki
                ids = list(dict.fromkeys(str(h) for h in (data.get('heroes') or []) if h))[:5]
                people = [(walka_make.DEFAULTS[h], h) if h in walka_make.DEFAULTS else (card_info(h)['name'], h) for h in ids
                          if h in walka_make.DEFAULTS or (hero_master(h) and card_info(h))]
                if len(people) < 3 or len(people) != len(ids): return self._json(400, {'error': 'Wybierz od 3 do 5 osób'})
                extra = {'firm': re.sub(r'\s+', ' ', str(data.get('firm', ''))).strip()[:40],
                         'genre': str(data.get('genre', '')) if str(data.get('genre', '')) in chor_make.GENRE else 'pop'}
                return self._start(people[0][0], None, None, 'chor', people=people, extra=extra)
            if data.get('game') == 'bombki':                # bombki z twarzami: 1–6 różnych osób z profilu (bez rysowania)
                ids = list(dict.fromkeys(str(h) for h in (data.get('heroes') or []) if h))[:6]
                people = [(card_info(h)['name'], h) for h in ids if hero_master(h) and card_info(h)]
                if not people or len(people) != len(ids): return self._json(400, {'error': 'Wybierz osoby z profilu'})
                return self._start(people[0][0], None, None, data['game'], people=people)
            if data.get('game') == 'oplatek':               # opłatek: nadawca z profilu, odbiorca i życzenia z pola
                hid = str(data.get('from') or '')
                if not hero_master(hid) or not card_info(hid): return self._json(400, {'error': 'Wybierz, kto dzieli się opłatkiem'})
                rec = re.sub(r'\s+', ' ', str(data.get('recipient', ''))).strip()[:24]
                if not rec: return self._json(400, {'error': 'Wpisz, z kim dzielisz się opłatkiem'})
                extra = {'recipient': rec, 'message': re.sub(r'\s+', ' ', str(data.get('message', ''))).strip()[:160]}
                return self._start(card_info(hid)['name'], None, None, 'oplatek', people=[(card_info(hid)['name'], hid)], extra=extra)
            if data.get('game') == 'zestaw':               # zestaw 5 kartek: jedna osoba z profilu
                hid = str(data.get('from') or '')
                if not hero_master(hid) or not card_info(hid): return self._json(400, {'error': 'Wybierz osobę z profilu'})
                return self._start(card_info(hid)['name'], None, None, 'zestaw', people=[(card_info(hid)['name'], hid)])
            if data.get('game') == 'wrozba':                # „Wróżba od…”: nadawca = osoba z profilu (wróżka), odbiorca z imienia
                hid = str(data.get('from') or '')
                if not hero_master(hid) or not card_info(hid): return self._json(400, {'error': 'Wybierz, kto będzie wróżką'})
                rec = re.sub(r'\s+', ' ', str(data.get('recipient', ''))).strip()[:24]
                if not rec: return self._json(400, {'error': 'Wpisz, komu wróżysz'})
                extra = {'recipient': rec, 'message': re.sub(r'\s+', ' ', str(data.get('message', ''))).strip()[:120],
                         'version': 'nowy-rok' if data.get('version') == 'nowy-rok' else 'ogolna', 'year': data.get('year')}
                return self._start(card_info(hid)['name'], None, None, 'wrozba', people=[(card_info(hid)['name'], hid)], extra=extra)
            if data.get('game') in ('walka', 'siatka'):     # pojedynek / siatkówka: dwie różne osoby z profilu (z lewej, z prawej)
                ids = [str(h) for h in (data.get('heroes') or [])[:2]]
                def who(h):                                 # w pojedynku można też grać z naszym Mikołajem / Mikołajką (gotowe sprajty, bez rysowania)
                    if h in walka_make.DEFAULTS: return (walka_make.DEFAULTS[h], h)
                    return (card_info(h)['name'], h) if hero_master(h) and card_info(h) else None
                people = [p for p in map(who, ids) if p]
                if len(people) != 2 or ids[0] == ids[1]: return self._json(400, {'error': 'Wybierz dwie różne osoby'})
                if all(p[1] in walka_make.DEFAULTS for p in people): return self._json(400, {'error': 'Wybierz też swoją postać'})
                if people[0][1] in walka_make.DEFAULTS: people.reverse()   # Mikołaj jest narysowany tylko jako zawodnik z prawej
                return self._start(people[0][0], None, None, data['game'], people=people)
            if data.get('from'):                            # ta sama postać, inna gra: bez zdjęcia, z gotowej postaci
                src = hero_master(str(data['from']))
                if not src or not card_info(str(data['from'])): return self._json(404, {'error': 'Nie ma już tej postaci – wgraj zdjęcie jeszcze raz'})
                return self._start(card_info(str(data['from']))['name'] if not name else name, None, None, data.get('game'),
                                   Image.open(src).convert('RGB'))
            c = data.get('consent')
            ok = c is True or (isinstance(c, dict) and ((c.get('who') == 'self' and c.get('self')) or (c.get('who') == 'other' and c.get('agrees') and c.get('age16'))))
            if not ok: return self._json(400, {'error': 'Potrzebna zgoda osoby ze zdjęcia'})
            b64 = data['photo'].split(',', 1)[-1]
            photo = Image.open(io.BytesIO(base64.b64decode(b64))); photo.load()
            photo2 = None                                   # nieobowiązkowe zdjęcie z boku
            if data.get('photo2'):
                photo2 = Image.open(io.BytesIO(base64.b64decode(data['photo2'].split(',', 1)[-1]))); photo2.load()
        except Exception:
            return self._json(400, {'error': 'Nie udało się odczytać zdjęcia'})
        return self._start(name, photo, photo2, data.get('game'), consent=c if isinstance(c, dict) else {'who': 'legacy'})

    def _start(self, name, photo, photo2, game, master=None, people=None, extra=None, consent=None):
        today = time.strftime('%Y-%m-%d')
        if PUBLIC and MADE.get(today, 0) >= DAILY:
            return self._json(429, {'error': 'Na dziś to już wszystko – zapraszamy jutro!'})
        MADE[today] = MADE.get(today, 0) + 1
        job_id = slug(name)
        JOBS[job_id] = {'status': 'queued', 'log': ['Zaczynamy…'], 'error': None, 'result': None, 't': time.time(),
                        'progress': {'pct': 1, 'text': 'Zaczynamy…', 'next': 5, 'secs': 3, 't': time.time()}}
        game = game if game in ('sanki', 'kula', 'popup', 'hero', 'walka', 'sniezki', 'siatka', 'wrozba', 'bombki', 'chor', 'oplatek', 'zestaw') else 'lap-prezenty'
        if master is not None:                              # postać zostaje też przy nowej kartce (kolejna gra z niej)
            (STUDIO / 'work' / job_id).mkdir(parents=True, exist_ok=True); master.save(STUDIO / 'work' / job_id / 'master.png')
        if consent is not None:                             # zapis zgody: kto (siebie / bliska osoba), co zaznaczył, kiedy i dla jakiej postaci – dowód na wypadek sporu
            rec = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'hero': job_id, 'name': name, 'who': consent.get('who'),
                   'checks': {k: bool(consent.get(k)) for k in ('self', 'agrees', 'age16')}, 'client_time': str(consent.get('at', ''))[:40]}
            with CONSENT_LOCK, open(STUDIO / 'consents.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        threading.Thread(target=run_job, args=(job_id, name, photo, photo2, game, master, people, extra), daemon=True).start()
        self._json(200, {'id': job_id})


def main():
    global SELFTEST, PUBLIC, ACCESS
    ap = argparse.ArgumentParser(); ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--public', action='store_true', help='do internetu: kod dostępu, limit dzienny'); a = ap.parse_args()
    SELFTEST, PUBLIC = a.selftest, a.public
    global PORT; PORT = a.port
    if PUBLIC: ACCESS = access_key(); print(f'Tryb publiczny: link do robienia kartek = <adres>/?k={ACCESS}')
    srv = ThreadingHTTPServer(('127.0.0.1', a.port), H)
    print(f'Kartki: http://127.0.0.1:{a.port}' + ('  (TRYB TESTOWY – bez Nano Banana)' if SELFTEST else ''))
    try: srv.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__':
    main()
