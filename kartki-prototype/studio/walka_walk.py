"""Sam chód: jeden mały arkusz (1K, 16:9) z 8 klatkami cyklu chodu w 2 rzędach po 4 – na wzór postaci z szablonu.

  python3 studio/walka_walk.py [nazwa]     # wynik: templates/walka/walk8_<nazwa>_raw.png
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
T = mc.ROOT / 'studio' / 'templates' / 'walka'

def idle_from_tpl():
    """Postawa (komórka 1) z szablonu jako wzór postaci."""
    tpl = Image.open(T / 'tpl_narrow_m_raw.png').convert('RGB'); c = tpl.crop((0, 0, tpl.width // 6, tpl.height // 2))
    a = np.asarray(c).astype(int); m = (a[..., 1] - np.maximum(a[..., 0], a[..., 2])) < 40; ys, xs = np.nonzero(m)
    return c.crop((max(xs.min() - 40, 0), max(ys.min() - 40, 0), xs.max() + 40, ys.max() + 40))

P_DOWN = ('Image 1 shows our character. Draw a sprite sheet of this exact character (same face, hair, clothes, same Disney / Pixar 3D render '
    'style): 8 frames in 2 rows of 4. The character is seen exactly from the SIDE, facing RIGHT, walking calmly to the right, the ARMS '
    'RELAXED and HANGING DOWN at the sides, swinging naturally opposite to the legs (no boxing guard, no fists up). Every frame is a '
    'PASSING pose of a walk: standing on one straight leg while the OTHER knee is lifted forward and bent, foot off the ground. '
    'Alternate the lifted leg: in frames 1, 3, 5, 7 the NEAR leg (closest to the viewer, drawn ON TOP of the other leg, its whole thigh '
    'and knee fully visible in front of the standing leg) is lifted; in frames 2, 4, 6, 8 the FAR leg (further from the viewer, partly '
    'hidden BEHIND the standing near leg) is lifted. Vary the knee height a little between frames. All 8 figures the same size, feet on '
    'one ground line in each row, each figure clearly separated, whole figures visible. No labels, no numbers, no lines. ')

if __name__ == '__main__':
    if sys.argv[1:2] == ['down']:
        out = mc.magnific_image(P_DOWN + mc.BG, [(idle_from_tpl(), 'image/png', 'Image 1: the character')], aspect='16:9', res='1K')
        out.save(T / 'walk12_down_raw.png'); print('chód, ręce w dół', out.size)
        cw, ch = out.width // 4, out.height // 2; (T / 'walk8_down').mkdir(exist_ok=True)
        for i in range(8): out.crop((i % 4 * cw, i // 4 * ch, (i % 4 + 1) * cw, (i // 4 + 1) * ch)).save(T / 'walk8_down' / f'walk_{i + 1}.png')
        sys.exit()
    name = (sys.argv[1:] or ['v1'])[0]; ref = idle_from_tpl()
    P = ('Image 1 shows our character. Draw a classic animation WALK CYCLE sprite sheet of this exact character (same face, hair, clothes, '
         'same Disney / Pixar 3D render style): 8 frames in 2 rows of 4, read left to right, top row then bottom row. The character is seen '
         'exactly from the SIDE, facing RIGHT, walking to the right with both fists raised in a boxing guard in front of the face, the upper '
         'body the same in every frame. The 8 frames are one full step cycle where the legs ALTERNATE: '
         '1) contact – the RIGHT leg (the far leg, further from the viewer, partly hidden behind) in front, heel on the ground; '
         '2) down; 3) passing – the far leg lifted, knee forward; 4) up; '
         '5) contact – now the LEFT leg (the near leg, closest to the viewer, drawn on top of the other leg) in front, heel on the ground; '
         '6) down; 7) passing – the near leg lifted, knee forward; 8) up. '
         'In frames 1–4 the far leg is the one moving forward, in frames 5–8 the near leg. All 8 figures the same size, feet on one ground '
         'line in each row, each figure clearly separated from the others, whole figures visible. No labels, no numbers, no lines. ' + mc.BG)
    out = mc.magnific_image(P, [(ref, 'image/png', 'Image 1: the character')], aspect='16:9', res='1K')
    out.save(T / f'walk8_{name}_raw.png'); print('chód', out.size)
