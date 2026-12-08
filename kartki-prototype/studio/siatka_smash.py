"""Poza „smash” (ręka po uderzeniu – w przód i w dół, w powietrzu) dla zestawów siatkówki; wzorzec stylu i skali = poza „spike” z tego samego zestawu.
  python3 studio/siatka_smash.py  -> people/<id>{_L}{_2d}_smash.png + wpis w <id>{...}.json"""
import json, sys, tempfile, threading
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc, siatka_make as sm
from popup_cut import cut
NAMES = {'tomek-1fdb': 'TOMEK', 'franek-sanki': 'FRANEK', 'marta-sanki': 'MARTA', 'kasia-e1a5': 'KASIA'}
errs = []
def on_green(p):
    im = Image.open(p).convert('RGBA'); bg = Image.new('RGB', (im.width + 160, im.height + 160), (0, 255, 0)); bg.paste(im, (80, 80), im); return bg
def save_pose(raw, out_png, ref_h, mirror=False):
    with tempfile.TemporaryDirectory() as d:
        cut(raw, d + '/c.png', 99999, 'green'); im = Image.open(d + '/c.png').convert('RGBA')
    im = im.crop(im.getbbox())
    if mirror: im = ImageOps.mirror(im)
    s = ref_h / im.height; im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS); im.save(out_png, optimize=True)
    al = np.asarray(im)[..., 3] > 100; band = al[int(im.height * .3):int(im.height * .7)]; xs = np.nonzero(band)[1]
    return {'w': im.width, 'h': im.height, 'ax': int(np.median(xs)) if len(xs) else im.width // 2}
def one(hid, st):
    try:
        sx = '_2d' if st == '2d' else ''
        spike = sm.P / f'{hid}{sx}_spike.png'; meta = json.loads((sm.P / f'{hid}{sx}.json').read_text())
        style = ('the SAME flat 2D cartoon illustration style with clean outlines as image 1' if st == '2d' else 'the SAME 3D CGI render style (Disney / Pixar) as image 1, NOT a 2D drawing')
        p = ('Image 1 shows our character in the air about to hit a volleyball. Draw the SAME character (same face, hair, glasses, clothes, same size) in '
             f'{style}, seen exactly from the SIDE facing RIGHT, a moment LATER: the volleyball SPIKE FOLLOW-THROUGH in mid-air – the hitting arm has just '
             'swung forward and DOWN and is now in front of the body pointing down-forward with an open palm, the body bent forward over it, knees bent, '
             'feet off the ground, the other arm back. Whole figure visible, nothing cropped, empty green margin around. No ball. ' + mc.BG)
        raw = sm.T / f'{hid}{sx}_smash_raw.png'
        mc.magnific_image(p, [(on_green(spike), 'image/png', 'Image 1: the character')], aspect='1:1').save(raw)
        h = round(meta['spike']['h'] * .95)
        meta['smash'] = save_pose(raw, sm.P / f'{hid}{sx}_smash.png', h); (sm.P / f'{hid}{sx}.json').write_text(json.dumps(meta))
        # zestaw „w lewo”: odbicie + poprawiony napis na swetrze
        flip = ImageOps.mirror(Image.open(raw).convert('RGB'))
        pl = ('Edit image 1. It is a mirrored picture, so the knitted letters on the red sweater read backwards. Fix ONLY the knitted name so it reads correctly '
              f'as "{NAMES[hid]}" (or keep it hidden if it is not visible). Keep EVERYTHING else exactly the same – pose, facing direction, face, clothes, framing, '
              'the flat green background. ' + mc.BG)
        rawL = sm.T / f'{hid}_L{sx}_smash_raw.png'
        mc.magnific_image(pl, [(flip, 'image/png', 'Image 1: the image to edit')], aspect='1:1').save(rawL)
        mL = json.loads((sm.P / f'{hid}_L{sx}.json').read_text())
        mL['smash'] = save_pose(rawL, sm.P / f'{hid}_L{sx}_smash.png', round(mL['spike']['h'] * .95)); (sm.P / f'{hid}_L{sx}.json').write_text(json.dumps(mL))
        print('ok', hid, st)
    except Exception as e: errs.append(f'{hid} {st}: {e}')
th = [threading.Thread(target=one, args=(h, st)) for h in NAMES for st in ('3d', '2d')]
[t.start() for t in th]; [t.join() for t in th]; print('błędy:', errs)
