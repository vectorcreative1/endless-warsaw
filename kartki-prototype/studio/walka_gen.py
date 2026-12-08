"""Generator zawodników do „Świątecznego pojedynku”: z postaci wzorcowej (master.png) -> wszystkie pozy na zielonym tle.

  python3 studio/walka_gen.py marta marta-7572 RIGHT
  python3 studio/walka_gen.py kasia kasia-e1a5 LEFT

Każda poza od razu w dobrą stronę (bez odbijania – inaczej światło pada z drugiej strony).
Potem: python3 studio/walka_cut.py marta kasia
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc

T = mc.ROOT / 'studio' / 'templates' / 'walka'

POSES = {   # nazwa: (proporcje, opis; {F} = strona, w którą patrzy)
 'punch':    ('3:4', 'throwing a powerful straight punch to the {F}: the front arm fully extended forward at face height with a clenched fist, the other fist guarding the chin, body leaning into the punch'),
 'kick':     ('4:3', 'doing a high side kick to the {F}: one leg fully extended forward to the {F} at chest height, standing on the other leg, arms up for balance'),
 'crouch':   ('4:3', 'in a VERY DEEP, LOW CROUCH: squatting all the way down, hips almost at the heels, knees fully bent, upper body low, fists raised in front of the face guarding – the whole figure only about half as tall as when standing'),
 'uppercut': ('3:4', 'doing a jumping uppercut: face, chest and knees point to the {F}, the punching fist goes straight up IN FRONT of the face on the {F} side, body stretched upwards, rising on the toes'),
 'sweep':    ('4:3', 'doing a low leg sweep to the {F}: crouched very low on one bent leg, the other leg extended straight out to the {F} along the ground, one hand touching the ground behind'),
 'scoop':    ('3:4', 'quickly SCOOPING UP SNOW to make a snowball: bending down low with knees bent, one hand reaching down and touching the ground in front of the feet grabbing a handful of snow, the other arm back for balance, mischievous grin'),
 'throw':    ('3:4', 'just threw a snowball to the {F}: the throwing arm extended forward and slightly up with an open hand after the release, stepping forward, the other arm back'),
 'hit':      ('3:4', 'getting hit: recoiling backwards away from the {F}, head thrown back, arms flailing, funny shocked expression'),
 'ko':       ('4:3', 'knocked down: lying flat on the back on the ground with the HEAD towards the {B} and the FEET towards the {F}, eyes closed, dizzy funny face, arms spread out, seen from the side'),
 'kosit':    ('4:3', 'knocked out but SITTING on the ground: sitting directly on the flat green background (NO snow, NO ground, NO floor, nothing under her) with the legs stretched out to the {F}, arms hanging loosely, dizzy funny face with half-closed eyes and a goofy smile, head tilted. Nothing above the head'),
 'jump':     ('3:4', 'JUMPING high in the air: knees pulled up towards the chest, fists up, body compact, feet off the ground'),
 'flykick':  ('4:3', 'doing a FLYING JUMP KICK in mid-air to the {F}: the whole body flying forward, the front leg fully extended straight forward to the {F}, the other leg bent under, arms back, both feet high off the ground'),
 'block':    ('3:4', 'BLOCKING an attack: standing firmly, knees slightly bent, both forearms raised crossed in front of the face and chest like a shield, elbows forward to the {F}, head tucked behind the arms'),
 'win':      ('3:4', 'CELEBRATING VICTORY like a champion: one fist raised high above the head, the other fist pumped at the chest, standing tall and proud, big happy shout'),
 'walk0':    ('3:4', 'WALKING to the {F} with the fists up in a fighting guard: the front leg stepping forward to the {F} with the heel on the ground, the back leg behind on the toes'),
 'walk1':    ('3:4', 'WALKING to the {F} with the fists up in a fighting guard: passing pose, legs close together under the body, the back knee lifted a little'),
 'walk2':    ('3:4', 'WALKING to the {F} with the fists up in a fighting guard: the OTHER leg now in front stepping forward to the {F} with the heel on the ground, the first leg behind on the toes'),
 'walk3':    ('3:4', 'WALKING to the {F} with the fists up in a fighting guard: passing pose, legs close together under the body, the other knee lifted a little'),
}


def stance(key, master, face):
    P = ('Image 1 is our finished 3D character. Draw this exact character as a fighter in a cartoon fighting video game, full body, seen exactly '
         f'from the SIDE (profile view), FACING {face} (nose, chest and toes pointing to the {face.lower()} edge of the image), in a classic '
         'fighting stance: knees slightly bent, feet apart, both fists raised in front of the face, determined but funny expression. ' + mc.KEEP +
         ' Same modern Disney / Pixar 3D render style. The whole figure fully visible, feet at the bottom, centred, the figure fills about 80% of '
         'the image height. ' + mc.BG)
    out = mc.magnific_image(P, [(master, 'image/png', 'Image 1: the finished character')], aspect='3:4')
    out.save(T / f'{key}_idle_raw.png'); return out


def pose(key, name, face, idle):
    asp, desc = POSES[name]; back = 'LEFT' if face == 'RIGHT' else 'RIGHT'
    P = (f'Image 1 shows our character in a fighting stance, facing {face}. Draw the SAME character (same face, hair, glasses or no glasses '
         'exactly as in image 1, same clothes – identical, same lighting as image 1) seen exactly from the SIDE, FACING ' + face +
         ' exactly like in image 1, ' + desc.replace('{F}', face).replace('{B}', back) + '. Same camera distance and the SAME SIZE of the '
         'character (same head size) as in image 1, whole figure visible, nothing cropped. No text on the clothes except the name knitted on '
         'the sweater if image 1 has one. Same modern Disney / Pixar 3D render style. ' + mc.BG)
    mc.magnific_image(P, [(idle, 'image/png', 'Image 1: the character')], aspect=asp).save(T / f'{key}_{name}_raw.png')
    return name


def make_fighter(key, card_id, face, log=print):
    master = Image.open(mc.ROOT / 'studio' / 'work' / card_id / 'master.png').convert('RGB')
    idle = stance(key, master, face); log(f'{key}: postawa gotowa')
    with ThreadPoolExecutor(8) as ex:
        for n in ex.map(lambda n: pose(key, n, face, idle), POSES): log(f'{key}: {n}')


if __name__ == '__main__':
    key, card_id, face = sys.argv[1], sys.argv[2], sys.argv[3].upper()
    make_fighter(key, card_id, face)
