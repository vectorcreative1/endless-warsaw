"""Oznaczenie AI w plikach (AI Act, art. 50 – oznaczenie czytelne dla maszyn): metadane IPTC/XMP
DigitalSourceType = trainedAlgorithmicMedia (ten sam standard czytają Google, Meta, Adobe, LinkedIn).
PNG i JPG – dopisane bez ponownej kompresji; WebP – zapis jeszcze raz (wysoka jakość). Pliki już oznaczone są pomijane.
  python3 studio/ai_mark.py game/cards game/sniezki game/siatka ...   (foldery albo pliki)"""
import struct, sys, zlib
from pathlib import Path

TAG = b'trainedAlgorithmicMedia'
XMP = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
       '<rdf:Description rdf:about="" xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
       'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
       'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia" '
       'xmp:CreatorTool="Kartki - Ty w roli glownej (generator AI)">'
       '<dc:description><rdf:Alt><rdf:li xml:lang="x-default">Obraz wygenerowany z pomoca sztucznej inteligencji (AI)</rdf:li></rdf:Alt></dc:description>'
       '</rdf:Description></rdf:RDF></x:xmpmeta>').encode()


def mark(p):
    p = Path(p); b = p.read_bytes()
    if TAG in b: return False
    ext = p.suffix.lower()
    if ext == '.png' and b[:8] == b'\x89PNG\r\n\x1a\n':
        data = b'XML:com.adobe.xmp\x00' + b'\x00\x00' + b'\x00' + b'\x00' + XMP     # iTXt: bez kompresji, bez języka
        chunk = struct.pack('>I', len(data)) + b'iTXt' + data + struct.pack('>I', zlib.crc32(b'iTXt' + data) & 0xffffffff)
        i = b.rfind(b'IEND') - 4; p.write_bytes(b[:i] + chunk + b[i:]); return True
    if ext in ('.jpg', '.jpeg') and b[:2] == b'\xff\xd8':
        payload = b'http://ns.adobe.com/xap/1.0/\x00' + XMP
        seg = b'\xff\xe1' + struct.pack('>H', len(payload) + 2) + payload
        p.write_bytes(b[:2] + seg + b[2:]); return True
    if ext == '.webp':
        from PIL import Image
        im = Image.open(p); im.load(); lossless = b[12:16] == b'VP8L'
        im.save(p, 'WEBP', xmp=XMP, quality=92, method=6, lossless=lossless, exact=True); return True
    return False


def mark_tree(*paths):
    n = 0
    for root in paths:
        root = Path(root)
        files = [root] if root.is_file() else [f for f in root.rglob('*') if f.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')]
        for f in files:
            try: n += mark(f)
            except Exception as e: print('pominięto', f, e)
    return n


if __name__ == '__main__':
    print('oznaczono plików:', mark_tree(*sys.argv[1:]))
