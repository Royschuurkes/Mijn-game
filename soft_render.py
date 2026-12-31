# soft_render.py - The player in the new art style (trial).  Run:  python soft_render.py [animation ...]
#
# Same poses as character.py, but the shapes melt together, with light, shadow and small details,
# and with 3 pixels per unit instead of 2. The scarf tails and the cape are not in these pictures:
# cloth.py moves those live in the game.  Result: sprites/soft_<outfit>_<animation>.png
import math, os, sys
from multiprocessing import Pool
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # one core per process
import numpy as np
from PIL import Image

import character
from art_render import DIRS, OUT, rotate

DENSITY = 3                       # pixels per unit
CELL    = 192                     # size of one picture
GROUND  = 122                     # height of the ground line in it
PITCH   = math.radians(36)        # lower camera than the old art: you can see his face
SP, CP  = math.sin(PITCH), math.cos(PITCH)
OUTFITS = ("stranger", "knight")

# Colours: from deep shadow to light
MAT = {
    "steel":    [(27, 26, 37), (54, 56, 65), (92, 97, 101), (158, 163, 158)],
    "iron":     [(22, 21, 31), (41, 42, 52), (70, 73, 80), (122, 127, 126)],
    "blade":    [(52, 52, 64), (104, 108, 114), (164, 170, 166), (226, 228, 214)],
    "red":      [(48, 20, 32), (88, 30, 38), (128, 44, 46), (168, 72, 62)],
    "scarf":    [(70, 20, 32), (122, 32, 40), (170, 50, 48), (208, 86, 68)],
    "skin":     [(104, 58, 58), (168, 104, 86), (218, 154, 122), (244, 196, 160)],
    "hair":     [(34, 22, 28), (62, 40, 38), (98, 66, 50), (140, 100, 70)],
    "leather":  [(34, 24, 30), (62, 42, 40), (96, 66, 52), (136, 98, 70)],
    "belt":     [(44, 30, 34), (78, 54, 48), (112, 80, 64), (148, 112, 84)],
    "boots":    [(24, 22, 34), (42, 38, 50), (66, 60, 70), (98, 92, 98)],
    "gold":     [(84, 50, 38), (142, 94, 50), (196, 148, 78), (238, 208, 134)],
    "shirt":    [(72, 62, 70), (118, 104, 98), (166, 150, 130), (206, 192, 164)],
    "trousers": [(34, 32, 48), (54, 54, 70), (80, 82, 96), (112, 116, 122)],
    "mail":     [(26, 24, 36), (46, 44, 56), (74, 72, 82), (112, 110, 114)],
    "white":    [(200, 196, 196)] * 4, "iris": [(48, 62, 82)] * 4, "ink": [(32, 20, 26)] * 4,
}
FLAT  = {"white", "iris", "ink"}  # no light or shadow
SHINE = {"blade": .7, "steel": .8, "iron": .55, "gold": .7, "boots": .18, "leather": .12, "belt": .12, "hair": .12}

def _grain(f, k): return lambda p: k * np.sin(p[:, 0] * f + np.sin(p[:, 1] * f * .7) * 2) * np.sin(p[:, 1] * f * 1.3 + p[:, 2] * f * .8)
def _hammered(k): return lambda p: (k * np.sin(p[:, 0] * 1.9 + 1.3 * np.sin(p[:, 2] * 1.6)) * np.sin(p[:, 1] * 2.1 + 1.2 * np.sin(p[:, 0] * 1.4 + p[:, 2]))
                                    + k * .5 * np.sin(p[:, 0] * 4.3 + p[:, 2] * 3) * np.sin(p[:, 1] * 4.7 - p[:, 2] * 2))
def _rings(p): return .1 * np.sign(np.sin(p[:, 1] * 6.5 + np.floor(p[:, 2] * 1.9) * math.pi) * np.sin(p[:, 2] * 1.9 * math.tau))
def _strands(p): return .13 * np.sin(p[:, 1] * 5 + np.sin(p[:, 0] * 1.1) * 1.6 + p[:, 2] * 1.2)
TEXTURE = {"steel": _hammered(.085), "iron": _hammered(.07), "leather": _grain(2.9, .06), "belt": _grain(3.1, .06),
           "boots": _grain(2.7, .05), "mail": _rings, "shirt": _grain(2.3, .03), "scarf": _grain(1.5, .035), "hair": _strands}

# ---------------------------------------------------------------- shapes
def V(*v): return np.array(v[0] if len(v) == 1 else v, np.float32)
def unit(v): return v / (np.linalg.norm(v) + 1e-9)
def cap(a, b, ra, rb): return ("k", V(a), V(b), float(ra), float(rb))
def ell(c, r, cut=None):
    """Ellipsoid. cut = (normal, d): only the part with normal . p < d."""
    return ("b", V(c), V(r), cut)
def tube(points, r): return [cap(a, b, r, r) for a, b in zip(points, points[1:])]

def _distance(p, e):
    if e[0] == "k":
        _, a, b, ra, rb = e
        ab = b - a; q = p - a
        t = np.clip(q @ ab / max(float(ab @ ab), 1e-6), 0, 1)
        q -= t[:, None] * ab
        return np.sqrt(np.einsum("ij,ij->i", q, q)) - (ra + (rb - ra) * t)
    _, c, r, cut = e
    q = (p - c) / r; k0 = np.sqrt(np.einsum("ij,ij->i", q, q)); q /= r; k1 = np.sqrt(np.einsum("ij,ij->i", q, q))
    d = np.where(k0 < 1e-3, -r.min(), k0 * (k0 - 1) / (k1 + 1e-6))
    return d if cut is None else np.maximum(d, p @ cut[0] - cut[1])

def _field(p, groups, which=False):
    """Distance to the nearest surface. Shapes of one group melt together over a width k."""
    best = np.full(len(p), 1e3, np.float32); idx = np.zeros(len(p), int)
    for i, k, shapes in groups:
        d = None
        for e in shapes:
            v = _distance(p, e)
            if d is None: d = v
            elif k > 0: h = np.maximum(k - np.abs(d - v), 0); d = np.minimum(d, v) - h * h / (4 * k)
            else: d = np.minimum(d, v)
        if which: idx = np.where(d < best, i, idx)
        best = np.minimum(best, d)
    return (best, idx) if which else best

# ---------------------------------------------------------------- renderer
KEY  = unit(V(-.55, .42, .75))    # where the light comes from
FILL = V(.7, -.5, .4)
TILE = 24
_E   = np.eye(3, dtype=np.float32)

def _shade(near, wide, mats, o, start, d, light, fill):
    """Colour, depth and group of every ray that hits something."""
    t = np.full(len(o), start, np.float32); hit = np.zeros(len(o), bool); act = np.arange(len(o))
    for _ in range(60):
        if not len(act): break
        s = _field(o[act] + t[act, None] * d, near)
        t[act] += s * .85; hit[act[s < .03]] = True
        act = act[(s >= .03) & (t[act] < start + 60)]
    if not hit.any(): return hit, None, None, None
    p = o[hit] + t[hit, None] * d
    c0, idx = _field(p, near, True)
    n = np.zeros_like(p); curve = np.zeros(len(p))      # curve: worn edges light, grooves dark
    for j in range(3):
        a, b = _field(p + _E[j] * .2, near), _field(p - _E[j] * .2, near)
        n[:, j] = a - b; curve += a + b - 2 * c0
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6; curve = curve / .2 * 1.3
    ao = sum(np.maximum(0, h - _field(p + n * h, g)) * w for h, w, g in ((.7, .42, near), (2, .26, wide)))
    sun = np.ones(len(p))
    for h in (1, 2.6, 5, 8.5):
        sun = np.minimum(sun, np.clip(.5 + _field(p + n * .3 + light * h, wide) * 2.6 / h, 0, 1))
    lum  = .30 + .62 * np.clip(n @ light * .62 + .38, 0, 1) * (.35 + .65 * sun) + .14 * np.clip(n @ fill, 0, 1)
    edge = np.array([.06 if m == "scarf" else .42 for m in mats])[idx]
    lum  = np.clip((lum - .56) * 1.75 + .5 + np.clip(curve - .25, -.35, .5) * edge - ao * .66 + np.clip(p[:, 2] / 170, 0, .16) - .05, 0, 1)
    spec = np.clip(n @ unit(light - d), 0, 1) ** 44 * sun
    out  = np.zeros((len(p), 3))
    for i in np.unique(idx):
        m = mats[i]; w = idx == i
        x = np.full(w.sum(), .9) if m in FLAT else lum[w] + (TEXTURE[m](p[w]) if m in TEXTURE else 0)
        x = np.round(np.clip((x - .16) / .74, 0, 1) * 6) / 6 * 3                       # seven tones
        c = np.stack([np.interp(x, range(4), np.array(MAT[m], float)[:, j]) for j in range(3)], 1)
        s = np.round(np.clip(spec[w] * SHINE.get(m, 0) * 1.5, 0, 1) * 2) / 2
        out[w] = c + (V(250, 246, 234) - c) * s[:, None] * .85
    return hit, out, t[hit], idx

def render(groups, angle):
    """groups = [(material, melt, shapes)]. Works in small tiles, with only the shapes that are close by."""
    W = CELL; ca, sa = math.cos(angle), math.sin(angle)
    R = V([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])                     # world -> local via @R
    d, light, fill = V(0, -CP, -SP) @ R, KEY @ R, FILL @ R
    ys, xs = np.mgrid[0:W, 0:W]; u, v = (xs + .5 - W / 2) / DENSITY, (ys + .5 - GROUND) / DENSITY
    rays = np.stack([u, v * SP, -v * CP], -1).astype(np.float32) @ R - d * 60
    tiles = (np.arange(0, W, TILE) + TILE / 2)
    cu, cv = np.meshgrid((tiles - W / 2) / DENSITY, (tiles - GROUND) / DENSITY); half = TILE / DENSITY * .71
    reach = []                                                      # (group, shape, distance to every tile, depth)
    for i, (_, k, shapes) in enumerate(groups):
        for e in shapes:
            a, b, r = (e[1], e[2], max(e[3:])) if e[0] == "k" else (e[1], e[1], float(e[2].max()))
            a, b = R @ a, R @ b
            ax, ay, qx = a[0], a[1] * SP - a[2] * CP, b[0] - a[0]; qy = b[1] * SP - b[2] * CP - ay
            t = np.clip(((cu - ax) * qx + (cv - ay) * qy) / max(qx * qx + qy * qy, 1e-6), 0, 1)
            depth = min(-a[1] * CP - a[2] * SP, -b[1] * CP - b[2] * SP) + 60 - r
            reach.append((i, k, e, np.hypot(cu - ax - t * qx, cv - ay - t * qy) - r - half, depth, r))
    rgb = np.zeros((W, W, 3)); depth = np.full((W, W), 999.); gid = np.full((W, W), -1); mats = [g[0] for g in groups]
    def pick(ty, tx, margin, least=0):
        found = {}
        for i, k, e, dist, _, r in reach:
            if dist[ty, tx] < margin and r >= least: found.setdefault((i, k), []).append(e)
        return [(i, k, es) for (i, k), es in found.items()]
    for ty in range(len(tiles)):
        for tx in range(len(tiles)):
            near = pick(ty, tx, 1)
            if not near: continue
            start = min(z for i, k, e, dist, z, r in reach if dist[ty, tx] < 1) - 1.5
            box = np.s_[ty * TILE:(ty + 1) * TILE, tx * TILE:(tx + 1) * TILE]
            hit, col, t, idx = _shade(near, pick(ty, tx, 7, .8) or near, mats, rays[box].reshape(-1, 3), start, d, light, fill)
            if col is None: continue
            hit = hit.reshape(TILE, TILE); rgb[box][hit] = col; depth[box][hit] = t; gid[box][hit] = idx
    return _outline(rgb, depth, gid)

def _outline(rgb, depth, gid):
    """Dark inner lines, and an outline in the darkest shade of what it surrounds."""
    solid = depth < 900; im = np.zeros((*solid.shape, 4), np.uint8); im[solid, 3] = 255
    edge = np.zeros_like(solid); rim = np.zeros_like(solid); src = np.zeros_like(rgb)
    for step in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nd, ns, ng = (np.roll(a, step, (0, 1)) for a in (depth, solid, gid))
        edge |= solid & ns & ((depth - nd > 1.5) | ((gid != ng) & (depth - nd > .35)))
        new = ns & ~solid; rim |= new; src[new] = np.maximum(src[new], np.roll(rgb, step, (0, 1))[new])
    rgb[edge] = rgb[edge] * .52 + V(20, 14, 30) * .1
    im[..., :3] = np.clip(rgb, 0, 255); im[rim, :3] = np.clip(src[rim] * .18 + V(18, 14, 26), 0, 255); im[rim, 3] = 255
    return im

# ---------------------------------------------------------------- the man himself
def stretch(v):
    """From the old proportions to the new ones: longer legs, broader shoulders."""
    x, y, z = v
    return V(x * (1 if z > 9 else 1.1), y * (1.14 if z > 13 else 1.02 + max(0, 9 - z) * .05), z * 1.5 if z < 11 else z * 1.04 + 5.06)

def _limbs(p, add, armor):
    for s in (-1, 1):
        foot = stretch(p.foot[s]); hip, knee = stretch(p.leg(s, 0)), stretch(p.leg(s, .5)) + V(.9, s * .35, 0); ankle = foot + V(-.2, 0, 1.6)
        shin, side = knee - ankle, V(0, s, 0)
        add("belt" if armor else "trousers", .9, cap(hip, knee, 2.55, 1.95), cap(knee, ankle, 1.95, 1.5))
        add("boots" if armor else "leather", 1, cap(ankle + shin * (.35 if armor else .5), ankle, 1.95, 1.7), cap(foot + V(-.7, 0, -.2), foot + V(2.9, s * .25, -.5), 1.65, 1.25))
        if armor:
            add("steel", .6, cap(knee - shin * .25 + V(.5, 0, 0), ankle + V(.5, 0, 1.2), 1.9, 1.6), ell(knee + V(.9, 0, .2), (1.7, 2, 2)))
            add("iron", .2, *[cap(knee + V(2.2, y, .9), knee + V(2.5, 0, 1.5), .25, .25) for y in (-1.2, 1.2)], cap(knee + V(2, 0, -1.8), ankle + V(2.05, 0, 1.6), .24, .2))
            add("iron", .1, cap(foot + V(1.2, -1.45, .5), foot + V(1.2, 1.45, .5), .5, .5), cap(foot + V(-.2, -1.6, 1.9), foot + V(-.2, 1.6, 1.9), .55, .55))
        else:
            add("belt", .4, cap(ankle + shin * .52, ankle + shin * .62, 2.25, 2.3))
            add("gold", 0, ell(ankle + shin * .57 + V(2.1, s * .6, 0), (.35, .45, .45)))
            add("belt", .1, cap(foot + V(1, -1.35, .6), foot + V(1, 1.35, .6), .42, .42))
        shoulder, hand = stretch(p.shoulder[s]) + V(0, s * .5, -.4), stretch(p.hand[s])
        elbow = (shoulder + hand) / 2 + V(-.7, s * .9, -.5); lower, upper = hand - elbow, shoulder - elbow
        add("belt" if armor else "shirt", 1, cap(shoulder, elbow, 2.3, 1.75), cap(elbow, elbow + lower * .55, 1.75, 1.45))
        add("steel" if armor else "leather", .5, cap(elbow + lower * .25, elbow + lower * .85, 1.95, 1.55), *([ell(elbow + V(-.2, s * .3, 0), (1.7, 1.7, 1.9))] if armor else []))
        def band(at, w, r): return cap(at - side * w, at + side * w, r, r)
        if armor:
            add("iron", .1, band(elbow + lower * .3, 1.2, 1.25), band(elbow + lower * .8, 1.2, 1.25)); add("belt", .1, band(elbow + upper * .35, .5, 1.75))
        else:
            add("leather", .1, *[band(elbow + lower * t, .55, 1.35) for t in (.3, .5, .7)])
        add("boots" if armor else "skin", .7, ell(hand, (1.65, 1.5, 1.55)), cap(hand, hand + unit(hand - elbow) * .8, 1.3, 1.1))
        if armor:                                    # three plates over each other
            for k, (r, dy, dz) in enumerate((((2.9, 2.5, 1.75), 0, .35), ((3.1, 2.3, 1.5), 1, -.75), ((2.9, 2, 1.35), 1.8, -1.95))):
                o = shoulder + V(0, s * (.5 + dy), .7 + dz); cut = unit(V(0, s * .45, -.9))
                rim = [o + cut * .2 + V(math.sin(t) * r[0], s * math.cos(t) * r[1] * .9, math.cos(t) * r[1] * .4) for t in np.linspace(-1.5, 1.5, 10)]
                add("steel", 0, ell(o, r, (cut, float(cut @ o) + .25))); add("iron", .1, *tube(rim, .24))
                if k != 1: add("blade", 0, *[ell(v + V(0, s * .05, .28), (.27, .27, .27)) for v in rim[2:-1:3]])

def _torso(P, p, add, armor):
    if armor:
        add("steel", 1.3, ell(P(.5, 0, 16.6), (3.9, 4.7, 3.6)), ell(P(2.2, 1.8, 17.4), (2.2, 2.2, 1.9)), ell(P(2.2, -1.8, 17.4), (2.2, 2.2, 1.9)), cap(P(.3, 0, 14.6), P(.2, 0, 12.6), 3.6, 3.5))
        add("iron", .3, cap(P(3.9, -2.6, 14.2), P(4.2, 2.6, 14.2), .4, .4), cap(P(4.6, 0, 18.6), P(4.4, 0, 13), .35, .35), cap(P(-3.6, 0, 18.6), P(-3.6, 0, 12.6), .4, .4))
        add("gold", 0, *[ell(P(4.35 - abs(y) * .27, y, z), (.33, .33, .33)) for y in (-2.8, -1.4, 1.4, 2.8) for z in (14.4, 18.6)])
        for s in (-1, 1):
            add("iron", .1, cap(P(4.35, s * .6, 15.6), P(3.1, s * 3.2, 17.4), .26, .2), cap(P(4.35, s * .6, 14.9), P(3.1, s * 2.4, 16.4), .26, .2))
            add("steel", .2, cap(P(3.3, s * 3.3, 19), P(4.35, s * .6, 17.9), .42, .42))
            add("blade", 0, *[ell(P(*at), (.25, .25, .25)) for at in ((4.1, s * 1.6, 18.45), (4.4, s * 1.5, 16.9), (4.2, s * 2.3, 15.3))])
        add("mail", .8, cap(P(0, -1.6, 10.6), P(0, 1.6, 10.6), 3.5, 3.5), cap(P(0, -1.9, 9), P(0, 1.9, 9), 3.5, 3.6))
        around = lambda t, r, z, w=1.05: P(math.cos(t) * r, math.sin(t) * r * w, z)
        add("leather", .3, *[cap(around(t, 3.6, 10.6), around(t, 4.6, 7.2), .95, .8) for t in (.75, 1.25, 1.8, 2.4, 3.1, -.75, -1.25, -1.8, -2.4)])
        low, mid = 5.75 - p.sway * .3, 5.3 - p.sway * .15
        add("red", .5, *[cap(P(4, y, 10.8), P(5 + y * .1 - p.sway * .3, y * 1.15, 5.2), .7, .6) for y in (-1.1, 0, 1.1)])
        add("gold", .1, cap(P(low, -1.5, 5.4), P(low, 1.5, 5.4), .22, .22), *[cap(P(mid, y, 8), P(low, y, 5.4), .2, .2) for y in (-1.48, 1.48)])
    else:
        add("shirt", 1.2, cap(P(0, 0, 17.6), P(0, 0, 12.4), 3.7, 3.5), cap(P(0, -2.8, 18.2), P(0, 2.8, 18.2), 2.4, 2.4), cap(P(0, -1.4, 9.6), P(0, 1.4, 9.6), 3.5, 3.7))
        add("leather", 1, *[ell(P(-.1, s * 2.5, 15.6), (3.7, 2.3, 4.2)) for s in (-1, 1)], cap(P(-2.8, 0, 18), P(-2.6, 0, 12.6), 1.6, 1.6))
        add("belt", .1, cap(P(3.1, -3.2, 18.4), P(3.9, 2.6, 12.4), .55, .55)); add("gold", 0, ell(P(4.25, -.4, 15.6), (.35, .75, .75))); add("ink", 0, ell(P(4.5, -.4, 15.6), (.2, .35, .35)))
        add("gold", 0, *[ell(P(3.75, .9, z), (.28, .28, .28)) for z in (13, 14.4, 15.8, 17.2)])
        add("belt", .5, ell(P(1.2, 4.6, 10.6), (1.5, 1.1, 1.6))); add("gold", 0, ell(P(2, 5.6, 10.8), (.3, .3, .3)))
    ring = [P(math.cos(t) * 3.75, math.sin(t) * 3.7, 11.7) for t in np.linspace(0, math.tau, 13)]
    add("red" if armor else "belt", .3, *tube(ring, .85)); add("ink", 0, ell(P(4.95, 0, 11.7), (.3, .5, .45)))
    add("gold", .3, ell(P(4.4, 0, 11.7), (.75, 1.1, 1.05)), *([cap(P(4.3, s * .9, 11.9), P(3.9, s * 2.8, 11.2), .38, .38) for s in (-1, 1)] if armor else []))
    add("scarf", .9, *[cap(P(1.6 * math.cos(t), 2.2 * math.sin(t), 19.6), P(1.6 * math.cos(t + .8), 2.2 * math.sin(t + .8), 20.1), 1.75, 1.75) for t in np.arange(0, 6.2, .8)],
        ell(P(2.6, .3, 18.6), (1.6, 2, 1.4)), *([] if armor else [ell(P(-2.6, 1, 19.6), (1.5, 1.7, 1.4))]))

# Short hair, combed to one side: (root, middle, end) of every lock
LOCKS = [((1, -2.6, 4.7), (3.3, -1.7, 4.3), (4.2, .4, 3.0)), ((1, -1.4, 5), (3.2, .2, 4.5), (4, 2.2, 2.9)), ((.6, .2, 5.2), (2.6, 2, 4.5), (3.1, 3.6, 2.5)),
         ((1, -3, 4.2), (3.1, -2.9, 3.6), (3.6, -3.2, 2.1)), ((.4, 3, 3.9), (1.3, 3.9, 2), (1.5, 4, .1)), ((.4, -3, 3.9), (1.2, -3.9, 2), (1.3, -4, .1)),
         ((-2.4, 1.6, 4.6), (-4, 2, 3.4), (-5.2, 2.1, 1.8)), ((-2.4, -1.4, 4.6), (-4.2, -1.4, 3.4), (-5.5, -1.7, 1.9)), ((-3.4, 0, 1), (-4.7, .1, -.8), (-5, .4, -2.8)),
         ((-2.8, 2, 0), (-3.7, 2.4, -1.8), (-3.9, 2.7, -3.3)), ((-2.8, -2, 0), (-3.7, -2.4, -1.8), (-3.9, -2.6, -3.4)), ((-.6, -.6, 5.2), (-2, .3, 5.9), (-3.5, .8, 5.6))]

def _head(p, add, armor):
    at = p.pt(.5, 0, 25.6); mid = stretch(at); f = np.subtract(p.pt(6, 0, 25.6), p.pt(0, 0, 25.6)); turn = math.atan2(f[1], f[0])
    def H(x, y, z): x, y = rotate(x, y, turn); return mid + V(x, y, z) * .98      # looks straight ahead
    add("skin", 1.2, ell(H(0, 0, .5), (3.9, 3.6, 3.9)), ell(H(1.1, 0, -1.7), (2.7, 2.7, 2.4)), cap(H(3.9, 0, -.3), H(4.25, 0, -1), .5, .55), *[ell(H(-.4, s * 3.6, -.4), (.8, .6, 1.2)) for s in (-1, 1)])
    for s in (-1, 1):
        if p.fall < .5:
            add("white", 0, ell(H(3.42, s * 1.6, .1), (.6, .95, .7))); add("iris", 0, ell(H(3.8, s * 1.5, .05), (.45, .55, .72))); add("ink", 0, ell(H(4.1, s * 1.48, .1), (.25, .27, .42)))
        add("ink", 0, cap(H(3.95, s * .8, .7 if p.fall < .5 else 0), H(3.4, s * 2.6, .85 if p.fall < .5 else .1), .27, .22))
        add("hair", 0, cap(H(4.1, s * .65, 1.35), H(3.5, s * 2.7, 1.85), .36, .22))
    add("ink", 0, cap(H(3.72, -.62, -2.05), H(3.72, .62, -2.05), .13, .13))
    if armor:
        o = H(-.3, 0, 1.2); up = V(0, 0, 1)
        dome = lambda t, r: H(-.3 + r * math.cos(t), 0, 1.2 + r * math.sin(t))
        add("iron", .6, ell(o, (4.6, 4.3, 4.5), (-up, -float(H(0, 0, 1.7)[2]))), *[cap(H(.3, s * 3.75, 1.2), H(1.1, s * 3.45, -2.4), 1, .7) for s in (-1, 1)],
            cap(H(-3.4, -1.8, .6), H(-3.4, 1.8, .6), 1.5, 1.5), cap(H(-3.3, -1.6, -1.4), H(-3.3, 1.6, -1.4), 1.5, 1.4))
        add("steel", .4, *tube([dome(t, 4.9) for t in np.linspace(.15, 2.6, 8)], .62), cap(H(4.4, 0, 2), H(4.75, 0, .7), .5, .35))
        add("steel", .2, *tube([H(-.3 + 4.7 * math.cos(t), 4.4 * math.sin(t), 1.9) for t in np.linspace(-2.6, 2.6, 16)], .55))
        add("blade", 0, *[ell(H(-.3 + 5.2 * math.cos(t), 4.9 * math.sin(t), 1.95), (.24, .24, .24)) for a in (.35, .8, 1.25, 1.7, 2.15) for t in (a, -a)])
        for s in (-1, 1):
            add("steel", .2, *tube([H(-.3, s * 4.45 * math.cos(t), 1.2 + 4.75 * math.sin(t)) for t in np.linspace(.2, 1.45, 7)], .34))
            add("steel", .1, *tube([H(2.1, s * 3.75, 1.3), H(2.2, s * 3.2, -2.7), H(.2, s * 3.6, -3)], .28)); add("blade", 0, ell(H(1, s * 4.4, -.6), (.3, .3, .3)))
    else:
        add("hair", .7, ell(H(-.9, 0, 1.7), (4.1, 3.95, 3.8)), ell(H(-1.9, 0, -.6), (2.5, 3.4, 2.9)), *[cap(H(*a), H(*b), 1.1, .95) for a, b, _ in LOCKS], *[cap(H(*b), H(*c), .95, .25) for _, b, c in LOCKS])

def body(p, armor):
    """All shapes of one pose: [(material, melt, shapes)]."""
    groups = []
    add = lambda m, k, *shapes: groups.append((m, k, shapes))
    P = lambda x, y, z: stretch(p.pt(x, y, z))
    _limbs(p, add, armor); _torso(P, p, add, armor); _head(p, add, armor)
    if not p.fall: return groups
    a = p.fall * math.radians(84); c, s = math.cos(a), math.sin(a)
    tip = lambda v: V(v[0] * c - v[2] * s + p.fall * 9, v[1], max(1.4, v[0] * s + v[2] * c))
    def lay(e):
        if e[0] == "k": return ("k", tip(e[1]), tip(e[2]), *e[3:])
        cut = None
        if e[3]:
            n, d = e[3]; n2 = V(n[0] * c - n[2] * s, n[1], n[0] * s + n[2] * c); cut = (n2, float(n2 @ tip(e[1])) + d - float(n @ e[1]))
        r = e[2]; k = p.fall
        return ("b", tip(e[1]), V(r[0] * (1 - k) + r[2] * k, r[1], r[2] * (1 - k) + r[0] * k), cut)
    return [(m, k, [lay(e) for e in es]) for m, k, es in groups]

def build(task):
    """One picture strip: all frames of one direction."""
    outfit, anim, direction = task
    return np.concatenate([render(body(character.Pose(**pose), outfit == "knight"), direction * math.tau / DIRS) for pose in character.ANIMS[anim]], 1)

def main():
    wanted = sys.argv[1:]
    tasks  = [(o, a, d) for o in OUTFITS for a in character.ANIMS if not wanted or a in wanted for d in range(DIRS)]
    with Pool(max(1, (os.cpu_count() or 2) - 2)) as pool:          # leave cores free for other work
        rows = []
        for (outfit, anim, d), row in zip(tasks, pool.imap(build, tasks)):
            rows.append(row)
            if d == DIRS - 1:
                Image.fromarray(np.concatenate(rows)).save(os.path.join(OUT, f"soft_{outfit}_{anim}.png")); rows = []
                print(outfit, anim, flush=True)

if __name__ == "__main__":
    main()
