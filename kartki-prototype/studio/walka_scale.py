"""Skala każdej pozy względem postawy (idle): dopasowanie cech SIFT (twarz, sweter) między surowymi obrazkami.
Zwraca k = ile razy postać w pozie jest większa niż w postawie (1.0 = ta sama skala)."""
import cv2, numpy as np

def _load(path):
    im = cv2.imread(path); b, g, r = [im[..., i].astype(int) for i in range(3)]
    mask = ((g - np.maximum(r, b)) < 40).astype(np.uint8) * 255          # postać (bez zielonego tła)
    mask = cv2.erode(mask, np.ones((5, 5), np.uint8))
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), mask

_sift = cv2.SIFT_create(4000)
_cache = {}
def _feat(path):
    if path not in _cache:
        g, m = _load(path); _cache[path] = _sift.detectAndCompute(g, m)
    return _cache[path]

def scale(idle_path, pose_path):
    """(k, liczba_zgodnych) albo (None, n) gdy za mało dopasowań."""
    k1, d1 = _feat(idle_path); k2, d2 = _feat(pose_path)
    if d1 is None or d2 is None: return None, 0
    m = cv2.BFMatcher().knnMatch(d1, d2, k=2)
    good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < .75 * b.distance]
    if len(good) < 12: return None, len(good)
    p1 = np.float32([k1[a.queryIdx].pt for a in good]); p2 = np.float32([k2[a.trainIdx].pt for a in good])
    M, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=6)
    n = int(inl.sum()) if inl is not None else 0
    if M is None or n < 12: return None, n
    return float(np.hypot(M[0, 0], M[1, 0])), n


def _head(path):
    """Cechy tylko z głowy postawy (górne ~22% sylwetki) – głowa się nie wygina, sweter tak."""
    key = ('head', path)
    if key not in _cache:
        g, m = _load(path); ys = np.nonzero(m.any(1))[0]; top, bot = ys.min(), ys.max()
        hm = np.zeros_like(m); cut = top + int((bot - top) * .22); hm[top:cut] = m[top:cut]
        _cache[key] = _sift.detectAndCompute(g, hm)
    return _cache[key]


def head_scale(idle_path, pose_path):
    """Skala po samej głowie: (k, punkty) albo (None, punkty)."""
    k1, d1 = _head(idle_path); k2, d2 = _feat(pose_path)
    if d1 is None or d2 is None: return None, 0
    m = cv2.BFMatcher().knnMatch(d1, d2, k=2)
    good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < .8 * b.distance]
    if len(good) < 7: return None, len(good)
    p1 = np.float32([k1[a.queryIdx].pt for a in good]); p2 = np.float32([k2[a.trainIdx].pt for a in good])
    M, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=4)
    n = int(inl.sum()) if inl is not None else 0
    if M is None or n < 7: return None, n
    return float(np.hypot(M[0, 0], M[1, 0])), n
