"""Chód „z kolanem w górę” na zmianę jedną i drugą nogą – arkusz 1K, 2 rzędy po 4 (ręce w dół albo garda).

  python3 studio/walka_knee.py down|guard
"""
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from walka_walk import idle_from_tpl, T

ARMS = {'down': 'the ARMS STRAIGHT, relaxed and hanging down along the body',
        'guard': 'in a FIGHTING GUARD: both fists raised in front of the face, elbows bent'}

def gen(mode):
    P = ('Image 1 shows our character. Draw a sprite sheet of this exact character (same face, hair, clothes, same Disney / Pixar 3D render '
         'style): exactly 8 frames in 2 rows of 4. The character is seen exactly from the SIDE, facing RIGHT, ' + ARMS[mode] + ' in every frame. '
         'Every frame is a HIGH-KNEE marching step: standing on one straight leg, the other leg lifted with the knee bent high in front, the '
         'thigh almost horizontal, the foot off the ground under the knee. TOP ROW (frames 1–4): the NEAR leg is lifted – the leg closest to the '
         'viewer, with the side cargo pocket, drawn ON TOP: its bent knee and thigh are fully visible IN FRONT of the standing leg, the standing '
         'far leg is behind it. BOTTOM ROW (frames 5–8): the FAR leg is lifted – the leg further from the viewer: its bent knee is partly HIDDEN '
         'BEHIND the straight standing near leg, the near leg with the cargo pocket stands straight in front of it. Vary the knee height a '
         'little within each row. All 8 figures the same size, feet on one ground line in each row, each figure clearly separated, whole '
         'figures visible. No labels, no numbers, no lines. ' + mc.BG)
    out = mc.magnific_image(P, [(idle_from_tpl(), 'image/png', 'Image 1: the character')], aspect='16:9', res='1K')
    D = T / 'sredni_m'; out.save(D / f'kolano_{mode}.png'); print(mode, out.size)

def gen_natural(mode):
    """Zwykły chód (nie marsz): wzór pozy mijania z dalszą nogą (klatka 3 z chodu w gardzie) -> ta sama poza drugą nogą."""
    ex = Image.open(T / 'sredni_m' / 'chod_garda' / 'walk_3.png').convert('RGB')
    P = ('Image 1 shows our character. Image 2 shows the same character in a natural walking PASSING pose: standing on the near leg (with the '
         'side cargo pocket) while the FAR leg passes forward with the knee only slightly bent and the foot just a little off the ground. '
         'Draw a sprite sheet of this exact character – the SAME man as in image 1: same face, NO beard, NO stubble, same short brown hair, '
         'the same red sweater with the white snowflake band, same dark grey cargo trousers and white sneakers, same Disney / Pixar 3D render '
         'style – exactly 8 frames in 2 rows of 4, seen exactly from the SIDE, facing RIGHT, ' + ARMS[mode] + ' in every frame. '
         'This is a NORMAL, relaxed everyday WALK, NOT marching, NOT high knees: the lifted knee is only gently bent, the foot only a few '
         'centimetres above the ground, exactly as natural as in image 2. TOP ROW: the same passing pose as image 2 – the FAR leg passing '
         'forward behind the straight near leg. BOTTOM ROW: the MIRROR situation – now standing on the straight FAR leg while the NEAR leg '
         '(the one with the cargo pocket, drawn ON TOP, fully visible in front) passes forward with the knee gently bent and the foot a little '
         'off the ground. Vary the step phase slightly between frames. All figures the same size, feet on one ground line in each row, each '
         'figure clearly separated, whole figures visible. No ground line, no labels, no numbers, no lines. ' + mc.BG)
    out = mc.magnific_image(P, [(idle_from_tpl(), 'image/png', 'Image 1: the character'), (ex, 'image/png', 'Image 2: natural passing pose')],
                            aspect='16:9', res='1K')
    out.save(T / 'sredni_m' / f'mijanie_{mode}.png'); print(mode, out.size)

if __name__ == '__main__':
    if sys.argv[1:2] == ['natural']: gen_natural(sys.argv[2]); sys.exit()
    gen(sys.argv[1])
