"""Napis na kartce „Zestaw kartek”: rysowany przez nas (dokładne polskie litery), styl: złote litery 3D z czerwoną obwódką, poświata i czapki śniegu.
   python3 studio/zestaw_napis.py <kartka.png> <wyjście.png> "Wesołych|Świąt" [top_frac]"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

FONT = '/System/Library/Fonts/Supplemental/SnellRoundhand.ttc'


def text_mask(lines, W, H, top, width_frac=.84, max_fs=None):
    d = ImageDraw.Draw(Image.new('L', (W, H)))
    fs = int(H * .2)
    while True:
        f = ImageFont.truetype(FONT, fs, index=2)
        if max(d.textlength(l, font=f) for l in lines) <= W * width_frac: break
        fs -= 2
    if max_fs: fs = min(fs, max_fs); f = ImageFont.truetype(FONT, fs, index=2)
    m = Image.new('L', (W, H), 0); dm = ImageDraw.Draw(m); y = top
    for l in lines:
        w = dm.textlength(l, font=f); dm.text(((W - w) / 2, y), l, font=f, fill=255); y += fs * .92
    return m, fs


def render(card, lines, top_frac=.03, occl=None):
    card = card.convert('RGB'); W, H = card.size
    m, fs = text_mask(lines, W, H, int(H * top_frac))
    s = max(2, fs // 60)                                     # skala efektów
    A = np.asarray(m).astype(np.float32) / 255
    # pogrubienie (czcionka jest cienka w kreskach włoskowych)
    mb = m.filter(ImageFilter.MaxFilter(2 * (s // 2) + 1)); B = np.asarray(mb).astype(np.float32) / 255
    out = card.convert('RGBA')
    def layer(alpha, rgb):
        L = Image.new('RGBA', (W, H), rgb + (0,)); L.putalpha(Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8))); return L
    # poświata
    glow = np.asarray(mb.filter(ImageFilter.GaussianBlur(fs * .12))).astype(np.float32) / 255
    out.alpha_composite(layer(glow * .75, (255, 196, 90)))
    # cień + wytłoczenie (głębia 3D w dół-prawo)
    sh = np.asarray(mb.filter(ImageFilter.GaussianBlur(s * 3))).astype(np.float32) / 255
    out.alpha_composite(layer(np.roll(np.roll(sh, s * 4, 0), s * 2, 1) * .55, (40, 10, 10)))
    for i in range(s * 3, 0, -1):
        out.alpha_composite(layer(np.roll(np.roll(B, i, 0), i // 2, 1), (120, 18, 18)))
    # czerwona obwódka
    ring = np.asarray(mb.filter(ImageFilter.MaxFilter(2 * s + 1))).astype(np.float32) / 255
    out.alpha_composite(layer(ring, (196, 30, 36)))
    # złoto: pionowy gradient + odblask u góry liter
    yy = np.linspace(0, 1, H)[:, None]
    ys, xs = np.nonzero(B > .5); y0, y1 = ys.min(), ys.max()
    t = np.clip((np.arange(H) - y0) / max(1, (y1 - y0)), 0, 1)[:, None]
    # dla każdej linii osobny gradient: powtarzalny co wysokość linii
    t = ((np.arange(H) - y0) % (fs * .92)) / (fs * .92); t = t[:, None]
    gold = np.dstack([255 - 30 * t, 214 - 90 * t, 120 - 90 * t]) * np.ones((1, W, 1))
    G = Image.fromarray(np.clip(gold, 0, 255).astype(np.uint8)).convert('RGBA'); G.putalpha(mb)
    out.alpha_composite(G)
    # połysk: jasny pasek na górnej krawędzi liter
    inner = np.asarray(mb.filter(ImageFilter.MinFilter(2 * s + 1))).astype(np.float32) / 255
    top_edge = np.clip(B - np.roll(B, s * 2, 0), 0, 1) * inner
    out.alpha_composite(layer(np.asarray(Image.fromarray((top_edge * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s))) / 255 * .8, (255, 250, 225)))
    # czapki śniegu: na górnych krawędziach (tam, gdzie nad literą jest pusto)
    up = np.clip(B - np.roll(B, s * 3, 0), 0, 1)
    rng = np.random.default_rng(3)
    snow = Image.new('L', (W, H), 0); ds = ImageDraw.Draw(snow)
    ys, xs = np.nonzero(up > .5)
    for i in rng.choice(len(xs), size=min(len(xs), 260), replace=False):
        r = s * rng.uniform(1.6, 3.2); x, y = xs[i], ys[i]
        ds.ellipse((x - r * 1.6, y - r, x + r * 1.6, y + r * .6), fill=255)
    snow = snow.filter(ImageFilter.GaussianBlur(s * .6)); S = np.asarray(snow).astype(np.float32) / 255
    out.alpha_composite(layer(np.roll(S, s, 0) * .35, (90, 110, 150)))           # cień śniegu
    out.alpha_composite(layer(S, (252, 253, 255)))
    if occl is not None: out.alpha_composite(occl)                              # głowa przed napisem
    return out.convert('RGB')


if __name__ == '__main__':
    src, dst, txt = sys.argv[1:4]; top = float(sys.argv[4]) if len(sys.argv) > 4 else .03
    render(Image.open(src), txt.split('|'), top).save(dst)
