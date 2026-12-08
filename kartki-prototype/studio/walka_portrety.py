"""Portrety na koniec meczu (obok portretu „VS”): zwycięzca z ręką w górze i pokonany, smutny. 1K 3:4, ten sam kadr co VS.

  python3 studio/walka_portrety.py win|lose
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from walka_walk import idle_from_tpl, T

FRAME = ('only the upper body from the waist up, in three-quarter view turned to the RIGHT, the head near the top of the image, the body cut '
         'at the waist by the bottom edge, BOTH SHOULDERS AND ARMS FULLY INSIDE the image with some green space on the left and right – '
         'nothing cut at the sides. ')
MOOD = {'win': 'as the CHAMPION after winning the fight: one fist punched HIGH up in the air above the head, the other fist clenched at the '
               'chest, huge proud happy shout, eyes shining, joyful. Warm golden victory light. ',
        'lose': 'as the LOSER after the fight, funny and family-friendly: tired and sad, shoulders dropped, head a little down, messy hair, a '
                'small plaster on the cheek, a little red bump on the forehead, dizzy half-closed eyes, a pouting disappointed face, arms hanging '
                'down. Cool blue soft light. No blood, no serious injuries. '}

def gen(mode):
    P = ('Image 1 shows our character. Draw the SAME character (same face, short brown hair, no glasses, the same red sweater with the white '
         'snowflake band and no text) in a close-up portrait for a fighting game, ' + FRAME + MOOD[mode] +
         'Same modern Disney / Pixar 3D render style. ' + mc.BG)
    im = mc.magnific_image(P, [(idle_from_tpl(), 'image/png', 'Image 1: the character')], aspect='3:4')
    im.save(T / 'sredni_m' / f'portret_{mode}.png'); print(mode, im.size)

if __name__ == '__main__':
    gen(sys.argv[1])
