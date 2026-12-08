"""Tła rund bijatyki w stylu tła jarmarku (game/walka/assets/bg.jpg): python3 studio/walka_bg.py roof pole"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_card as mc
A = mc.ROOT / 'game' / 'walka' / 'assets'
SCENES = {
 'roof': 'a fight arena ON TOP OF A SNOWY ROOF at night: the lower part of the image is a wide FLAT snow-covered rooftop terrace (the floor where the fighters stand), '
         'seen from the front, its front edge running horizontally across the whole image; behind it a big brick chimney with smoke, TV antennas, '
         'fairy lights, and further back other snowy roofs of a cosy Christmas old town with lit windows, a church tower, a big full moon in a dark blue starry sky, falling snow',
 'pole': 'a fight arena at the NORTH POLE: the lower part of the image is a wide FLAT snowy ice ground (the floor where the fighters stand), its front edge running '
         'horizontally across the whole image; in the background Santa Claus\'s cosy red wooden house with a glowing window and a sign-post "North Pole", '
         'a friendly Santa Claus in a red suit waving and cheering, several cute polar bears watching and cheering, small elves, icebergs, '
         'colourful northern lights (aurora) in the night sky, falling snow',
}
def make(k):
    ref = Image.open(A / 'bg.jpg').convert('RGB')
    P = ('Image 1 is the background of our cartoon fighting game (a Christmas market). Draw a NEW background in EXACTLY the same style, colours, '
         'light and camera: modern Disney / Pixar 3D render, wide side view, eye level, symmetric composition. The scene: ' + SCENES[k] + '. '
         'Same layout as image 1: the flat floor where the fighters stand takes the bottom 20% of the image and is empty (no people, no objects on it); '
         'the middle of the image is free (fighters will stand there). No characters in the foreground, no text except the sign-post, no UI.')
    mc.magnific_image(P, [(ref, 'image/jpeg', 'Image 1: style and layout')], aspect='16:9').convert('RGB').save(A / f'bg_{k}_raw.png'); return k
with ThreadPoolExecutor(4) as ex:
    for k in ex.map(make, sys.argv[1:]): print('gotowe', k)
