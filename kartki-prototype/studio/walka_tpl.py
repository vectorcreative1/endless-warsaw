"""Szablon póz do bijatyki: 12 wąskich póz w 2 rzędach po 6 na jednym arkuszu 2K (16:9).

Układ = gotowe sprajty Tomka z gry (te same pozy i proporcje), stałe miejsca i linia stóp -> potem
każda nowa osoba to jedno „podmień człowieka, nie ruszaj póz” na tym arkuszu, a krojenie jest po stałych komórkach.

  python3 studio/walka_tpl.py layout      # tylko układ (bez kosztów)
  python3 studio/walka_tpl.py gen         # szablon z przeciętnym mężczyzną (1 obrazek 2K)
"""
import json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc

A = mc.ROOT / 'game' / 'walka' / 'assets'; T = mc.ROOT / 'studio' / 'templates' / 'walka'
NARROW = ['idle', 'block', 'win', 'uppercut', 'jump', 'hit', 'walk0', 'walk1', 'walk2', 'walk3', 'scoop', 'crouch']
W, H, COLS, ROWS = 2752, 1536, 6, 2
S = 1.85                                   # sprajt gry (postawa 330 px) -> ok. 610 px na arkuszu
FOOT = 0.93                                # linia stóp w komórce (ułamek wysokości rzędu)

WIDE = ['punch', 'throw', 'kick', 'flykick', 'sweep', 'ko', 'kosit']    # szerokie pozy: 4 w rzędzie, ostatnia komórka pusta
def hard(im):
    """Twarda krawędź sprajta: bez półprzezroczystej szarej obwódki (model rysował ją potem jako brudny cień)."""
    import numpy as np
    from scipy import ndimage
    a = np.asarray(im).copy(); m = ndimage.binary_erosion(a[..., 3] > 140, iterations=1); a[..., 3] = m * 255
    return Image.fromarray(a)

def layout_wide(src='tomek', cols=4):
    out = Image.new('RGB', (W, H), (0, 255, 0)); cw, ch = W // cols, H // ROWS; cells = {}
    for i, p in enumerate(WIDE):
        im = Image.open(A / f'{src}_{p}.png').convert('RGBA'); s = min(S, cw * .92 / im.width)       # leżący nie może wyjść z komórki
        im = hard(im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS))
        cx, cy = i % cols, i // cols; base = cy * ch + int(ch * FOOT)
        lift = int(ch * .12) if p == 'flykick' else 0                       # kopnięcie w locie: nad ziemią
        x, y = cx * cw + (cw - im.width) // 2, base - im.height - lift
        out.paste(im, (x, y), im); cells[p] = {'cell': [cx * cw, cy * ch, cw, ch], 'foot': base, 'scale': round(s / S, 3)}
    return out, cells

SRC = {'walk3': ('franek', True)}      # u Tomka walk3 = walk1 (ta sama noga z przodu) – bierzemy klatkę Franka, odbitą w prawo
def layout(src='tomek'):
    out = Image.new('RGB', (W, H), (0, 255, 0)); cw, ch = W // COLS, H // ROWS; cells = {}
    for i, p in enumerate(NARROW):
        k, flip = SRC.get(p, (src, False)); im = Image.open(A / f'{k}_{p}.png').convert('RGBA')
        if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
        s = S * Image.open(A / f'{src}_idle.png').height / Image.open(A / f'{k}_idle.png').height    # ten sam wzrost co postawa Tomka
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        cx, cy = i % COLS, i // COLS; base = cy * ch + int(ch * FOOT)
        lift = int(ch * .06) if p == 'jump' else 0                          # skok: stopy nad ziemią
        x, y = cx * cw + (cw - im.width) // 2, base - im.height - lift
        out.paste(im, (x, y), im); cells[p] = {'cell': [cx * cw, cy * ch, cw, ch], 'foot': base}
    return out, cells

def swap(card_id, key, sheet='narrow', face='RIGHT'):
    """Nowa osoba na szablonie: tylko głowa (twarz, włosy, zarost, okulary, czapka), dół (spodnie albo spódnica) i buty.
    sheet='narrow' – 12 wąskich póz; 'wide' – szerokie pozy + 3 portrety (wygrana, przegrana, VS). Pozy i miejsca bez zmian."""
    master = Image.open(mc.ROOT / 'studio' / 'work' / card_id / 'master.png').convert('RGB')
    tpl = Image.open(T / ('tpl_narrow_m_raw.png' if sheet == 'narrow' else 'tpl_wide_work.png')).convert('RGB')
    if face == 'LEFT': tpl = tpl.transpose(Image.FLIP_LEFT_RIGHT)   # zawodnik z prawej: cały arkusz odbity od razu -> napis na swetrze się nie odwraca
    what = ('12 figures of one man in a fighting game, in 2 rows of 6' if sheet == 'narrow' else
            '7 full-body figures of one man in a fighting game and 3 big close-up portraits of the same man (a happy winner with a raised '
            'fist, a sad tired loser with a plaster, and a determined fighter with fists up)')
    P = ('Image 1 is a sheet with ' + what + '. Image 2 is our character. Redraw image 1 keeping EVERYTHING the same – every pose, '
         'position, size, feet line, facing direction, arms, hands and expressions – and change ONLY these things on ALL figures so that '
         'they all become the character from image 2: '
         '1) the HEAD: face, skin, hairstyle and hair colour, facial hair, and accessories – glasses only if image 2 wears glasses (the same '
         'frames), a cap or hat only if image 2 wears one (the same one); add nothing image 2 does not have; '
         '2) the clothes BELOW the sweater: the same trousers, or skirt and tights, as image 2; 3) the SHOES: the same shoes as image 2; '
         '4) the SWEATER: the sweater of image 2, and it must look EXACTLY THE SAME on every figure – the same pattern in the same place; '
         'never add snowflakes, bands or any pattern on one figure that the others do not have. '
         'Keep the arms and fists exactly as in image 1 in every figure' + (' – in the 4 walking figures (bottom row, left) both fists stay '
         'raised in the guard in front of the face, never lowered' if sheet == 'narrow' else '') + '. Keep every full-body figure in the SIDE '
         'view exactly as in image 1, never turn the chest towards the viewer. The head is the same size as in image 1. Do not move, resize '
         'or re-pose anything. No labels, no numbers, no lines. Same modern Disney / Pixar 3D render style. ' + mc.BG)
    out = mc.magnific_image(P, [(tpl, 'image/png', 'Image 1: the sheet'), (master, 'image/png', 'Image 2: our character')],
                            aspect='16:9', res='2K')
    out.save(T / f'{key}_{sheet}_raw.png'); print(key, sheet, out.size); return out

def gen_wide():
    lay, cells = layout_wide(); lay.save(T / 'tpl_wide_layout.png'); json.dump(cells, open(T / 'tpl_wide.json', 'w'))
    P = ('Image 1 is a pose sheet: 7 figures of the same man in a cartoon fighting video game, in 2 rows of 4 (the last place is empty). '
         'Redraw this sheet keeping EXACTLY the same 7 poses, positions, sizes and feet line of every figure – do not move, resize or re-pose '
         'anything, keep the last place empty. Only replace the man with the man from image 2 (same face, short brown hair, no glasses, '
         'same red sweater with the white snowflake band, same dark grey cargo trousers and white sneakers) – identical on all 7 figures, '
         'the same sweater on every figure. Keep the facing direction, arms, hands and facial expressions as in image 1, keep every body in '
         'the side view. The sitting figure sits directly on the green background – remove the snow under it, no snow, no ground anywhere. No labels, no numbers, no grid lines. '
         'Modern Disney / Pixar 3D render style. ' + mc.BG)
    ref = Image.open(T / 'tpl_narrow_m_raw.png').convert('RGB').crop((0, 0, W // 6, H // 2))
    out = mc.magnific_image(P, [(lay, 'image/png', 'Image 1: the pose sheet'), (ref, 'image/png', 'Image 2: the man')], aspect='16:9', res='2K')
    out.save(T / 'tpl_wide_m_raw.png'); print('szablon szeroki', out.size)

if __name__ == '__main__':
    if sys.argv[1:2] == ['wide']:
        if sys.argv[2:3] == ['gen']: gen_wide()
        else: lay, cells = layout_wide(); lay.save(T / 'tpl_wide_layout.png'); json.dump(cells, open(T / 'tpl_wide.json', 'w')); print(cells)
        sys.exit()
    if sys.argv[1:2] == ['swap']: swap(sys.argv[2], sys.argv[3], *sys.argv[4:6]); sys.exit()
    lay, cells = layout(); lay.save(T / 'tpl_narrow_layout.png'); json.dump(cells, open(T / 'tpl_narrow.json', 'w'))
    if sys.argv[1:] == ['gen']:
        P = ('Image 1 is a pose sheet: 12 figures of the same man in a cartoon fighting video game, in 2 rows of 6. Redraw this sheet keeping '
             'EXACTLY the same 12 poses, the same positions, the same sizes and the same feet line of every figure – do not move, resize or '
             're-pose anything, every figure stays in its place. Only replace the man with a different, ordinary man: about 35 years old, '
             'average build (not fat, not thin, normal shoulders), short neat brown hair, NO glasses, clean-shaven, friendly face, neutral '
             'everyday look. Clothes: a red Christmas knitted sweater with a white snowflake band and NO text, NO letters on it, dark grey '
             'trousers, plain white sneakers. All 12 figures are the SAME man with the same face and clothes, seen from the side exactly like '
             'in image 1, keep the same facing direction and the same facial expressions as in image 1. The 4 figures in the bottom row on the left are a '
             'WALK CYCLE and the legs matter: keep exactly which leg is in front and which knee is lifted as in image 1 – in the 1st walk figure the '
             'FAR leg (further from the viewer) steps forward, in the 2nd the far knee is lifted, in the 3rd the NEAR leg (closest to the viewer, drawn '
             'on top) steps forward, in the 4th the NEAR knee is lifted. The near leg is always drawn over the far leg. No labels, no numbers, no grid lines. '
             'Modern Disney / Pixar 3D render style. ' + mc.BG)
        out = mc.magnific_image(P, [(lay, 'image/png', 'Image 1: the pose sheet')], aspect='16:9', res='2K')
        out.save(T / 'tpl_narrow_m_raw.png'); print('szablon', out.size)
