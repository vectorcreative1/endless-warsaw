"""Portrety na ekran „VS” (jak plakat walki bokserskiej): zbliżenie górnej połowy ciała z pięściami.
  python3 studio/walka_vs.py tomek:RIGHT franek:LEFT
-> studio/templates/walka/<key>_vs_raw.png, potem wycięcie do game/walka/assets/<key>_vs.png"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
from popup_cut import cut
T = mc.ROOT / 'studio' / 'templates' / 'walka'; A = mc.ROOT / 'game' / 'walka' / 'assets'

def portrait(key, face, name=''):
    idle = Image.open(T / f'{key}_idle_raw.png').convert('RGB')
    P = ('Image 1 shows our character. Draw the SAME character (same face, hair, glasses or no glasses exactly as in image 1, same sweater '
         'with the same pattern' + (f', with the name "{name}" knitted on the front in big white knitted letters, spelled exactly "{name}"' if name else ' and the same name knitted on it if image 1 has one') + ') as a dramatic BOXING MATCH POSTER close-up: only the upper '
         f'body from the waist up, in three-quarter view turned to the {face} and looking to the {face} with an intense, determined but funny '
         'stare, both fists raised in front of the chest in a fighting guard, fists big and close to the camera. Strong cinematic rim light. '
         'The head near the top of the image, the body cut at the waist by the bottom edge. Same modern Disney / Pixar 3D render style. ' + mc.BG)
    mc.magnific_image(P, [(idle, 'image/png', 'Image 1: the character')], aspect='3:4').save(T / f'{key}_vs_raw.png')
    cut(T / f'{key}_vs_raw.png', A / f'{key}_vs.png', 900, 'green')
    return key

if __name__ == '__main__':
    jobs = [a.split(':') for a in sys.argv[1:]]
    with ThreadPoolExecutor(4) as ex:
        for k in ex.map(lambda j: portrait(j[0], j[1].upper(), j[2] if len(j) > 2 else ''), jobs): print('gotowe', k)
