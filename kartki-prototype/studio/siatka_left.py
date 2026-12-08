"""Zestaw „w lewo”: lustrzane odbicie arkusza „w prawo” + poprawiony napis na swetrze (model zawsze rysuje profil w prawo).
  python3 studio/siatka_left.py tomek-1fdb:TOMEK franek-sanki:FRANEK ... [-2d]"""
import sys, threading
from pathlib import Path
from PIL import Image, ImageOps
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc, siatka_make as sm
two = '-2d' in sys.argv; st = '_2d' if two else ''; errs = []
def one(arg):
    hid, name = arg.split(':')
    try:
        src = Image.open(sm.T / f'{hid}{st}_sheet_raw.png').convert('RGB'); flip = ImageOps.mirror(src)
        p = ('Edit image 1. It is a mirrored picture, so the knitted letters on the red sweaters read backwards. Fix ONLY the knitted name on every sweater so it '
             f'reads correctly from left to right as "{name}" (same knitted white letters, same size and place). Keep EVERYTHING else exactly the same – the same '
             'figures, poses, facing direction, faces, clothes, framing, positions and the flat green background. ' + mc.BG)
        out = sm.T / f'{hid}_L{st}_sheet_raw.png'
        mc.magnific_image(p, [(flip, 'image/png', 'Image 1: the image to edit')], aspect='21:9').save(out)
        if not sm.sheet_ok(out): flip.save(out)                          # gdyby edycja coś popsuła – zostaje samo odbicie
        sm.person(hid, force=False if False else True, side='LEFT', style='2d' if two else '3d') if False else None
        # pocięcie istniejącego arkusza (bez ponownego rysowania)
        meta = sm.P / f'{hid}_L{st}.json'
        if meta.exists(): meta.unlink()
        sm.person(hid, side='LEFT', style='2d' if two else '3d', rev=True); print('ok', hid, st)
    except Exception as e: errs.append(f'{hid}: {e}')
args = [a for a in sys.argv[1:] if a != '-2d']
th = [threading.Thread(target=one, args=(a,)) for a in args]; [t.start() for t in th]; [t.join() for t in th]
print('błędy:', errs)
