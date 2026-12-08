"""Nowy „Świąteczny pojedynek” ze strony: dwie osoby z profilu -> zawodnicy -> gra.

Gracz 1 stoi z lewej i patrzy w prawo, gracz 2 z prawej i patrzy w lewo. Sprajtów nie odbijamy (światło padałoby z drugiej
strony), więc zawodnik jest rysowany osobno dla każdej strony. Gdy osoba ma już zawodnika patrzącego w tę stronę – bierzemy gotowego.

Lista zawodników: game/walka/assets/fighters.json (+ fighters.js dla gry).
"""
import json, re, secrets, subprocess, sys, threading, unicodedata
from pathlib import Path

import make_card as mc
import walka_gen
import walka_vs

A = mc.GAME / 'walka' / 'assets'
REG = A / 'fighters.json'
LOCK = threading.Lock()
# zawodnicy zrobieni wcześniej ręcznie: klucz -> imię, karta z ikoną, w którą stronę patrzy
BASE = {'tomek': ('Tomek', 'tomek-1fdb', 'RIGHT'), 'franek': ('Franek', 'franek-sanki', 'LEFT'), 'marta': ('Marta', 'marta-7572', 'RIGHT'),
        'kasia': ('Kasia', 'kasia-e1a5', 'LEFT'), 'zenia': ('Żenia', 'zenia-07bf', 'RIGHT'), 'wladimir': ('Władimir', 'wladimir-4531', 'LEFT')}


def registry():
    try: reg = json.loads(REG.read_text())
    except Exception: reg = {}
    for k, (name, card, face) in BASE.items(): reg.setdefault(k, {'name': name, 'card': card, 'face': face})
    return reg


def save_registry(reg):
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1))
    extra = {k: v for k, v in reg.items() if k not in BASE}
    (A / 'fighters.js').write_text('window.FIGHTERS_EXTRA = ' + json.dumps(extra, ensure_ascii=False) + ';\n')


def _norm(s):                                       # „Władimir” = „wladimir”, „Tomek” = „tomek”
    s = unicodedata.normalize('NFKD', (s or '').replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', s.strip().lower())


def _key(name, face):
    s = unicodedata.normalize('NFKD', name.replace('ł', 'l').replace('Ł', 'L')).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z0-9]+', '', s.lower())[:12] or 'gracz'
    return f'{s}{face[0].lower()}{secrets.token_hex(2)}'


DEFAULTS = {'mikolaj': 'Mikołaj', 'mikolajka': 'Mikołajka'}   # nasze postacie domyślne (gotowe sprajty, zawsze z prawej) – gdy ktoś ma tylko jedną postać


def find(reg, hero_id, name, face):
    """Gotowy zawodnik tej osoby patrzący w tę stronę: najpierw ta sama postać (id), potem to samo imię."""
    for k, v in reg.items():
        if v['face'] == face and v.get('hero') == hero_id: return k
    for k, v in reg.items():                         # po imieniu – ale nigdy nasz Mikołaj dla prawdziwego Mikołaja z rodziny
        if v['face'] == face and _norm(v['name']) == _norm(name) and v.get('hero') not in DEFAULTS: return k
    return None


def make_walka(job_id, people, log=print, step=None, selftest=False):
    """people: [(imię, id osoby), (imię, id osoby)] – gracz 1 (z lewej), gracz 2 (z prawej)."""
    step = step or (lambda *a: None)
    with LOCK: reg = registry()
    faces = ['RIGHT', 'LEFT']
    keys, todo = [], []
    for (name, hid), face in zip(people, faces):
        k = find(reg, hid, name, face)
        if selftest and not k: k = 'tomek' if face == 'RIGHT' else 'franek'
        if not k:
            k = _key(name, face); todo.append((k, name, hid, face))
        keys.append(k)
    if todo:
        step(5, 'Rysujemy zawodników…', 40, 150)
        errs = []
        def one(k, name, hid, face):
            try:
                walka_gen.make_fighter(k, hid, face, log=lambda t: log(f'{name}: {t.split(": ", 1)[-1]}'))
                walka_vs.portrait(k, face)
            except BaseException as e: errs.append(f'{name}: {e}')
        th = [threading.Thread(target=one, args=t) for t in todo]
        for t in th: t.start()
        for t in th: t.join()
        if errs: raise RuntimeError('; '.join(errs))
        step(80, 'Wycinamy i sprawdzamy wielkość każdej pozy…', 97, 90)
        with LOCK:                                   # sprites.json jest wspólny – wycinamy po kolei
            r = subprocess.run([sys.executable, 'studio/walka_cut.py'] + [t[0] for t in todo], cwd=mc.ROOT, capture_output=True, text=True)
            if r.returncode: raise RuntimeError('wycinanie: ' + (r.stderr.strip().splitlines() or ['?'])[-1])
            log(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else 'wycięte')
            reg = registry()
            for k, name, hid, face in todo: reg[k] = {'name': name, 'card': hid, 'face': face, 'hero': hid}
            save_registry(reg)
    step(98, 'Ustawiamy ring…', 100, 3)
    d = mc.GAME / 'cards' / job_id; d.mkdir(parents=True, exist_ok=True)
    card = {'id': job_id, 'game': 'walka', 'p1': keys[0], 'p2': keys[1], 'people': [p[0] for p in people], 'name': people[0][0]}
    (d / 'card.js').write_text('window.CARD = ' + json.dumps(card, ensure_ascii=False, indent=1) + ';\n')
    step(100, 'Gotowe!', 100, 0)
    return {'id': job_id, 'game': 'walka'}
