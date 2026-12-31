# enemy_art.py - Shapes and animations of every enemy.
# Each creature is a function that returns balls and cones for one pose; ANIMS lists the frames.
# There are no pictures of them: puppet.py draws them live. A pose always gives the same number of shapes,
# because one pose glides into the next shape by shape (only a sleeping wolf jumps up).
# Units: x = forward, y = sideways (right is +), z = up.
import math

import numpy as np

import character
from art_render import MAT, ball, cone
from character import Pose

MAT.update({
    "bear":      [(30, 20, 28), (54, 36, 38), (86, 58, 48), (124, 88, 64)],
    "bear_dark": [(22, 15, 24), (38, 26, 32), (60, 41, 40), (88, 62, 52)],
    "muzzle":    [(62, 44, 42), (98, 72, 58), (140, 108, 80), (180, 146, 106)],
    "moss":      [(28, 44, 36), (44, 70, 46), (72, 102, 56), (112, 142, 74)],
    "cap":       [(60, 128, 130), (104, 190, 182), (150, 226, 208), (214, 252, 236)],
    "bone":      [(96, 86, 82), (146, 134, 118), (196, 184, 158), (232, 224, 200)],
    "mouth":     [(70, 18, 28), (110, 30, 36), (150, 46, 46), (150, 46, 46)],
    "ruff":      [(46, 40, 46), (76, 68, 70), (112, 102, 98), (152, 142, 130)],
})


def lerp3(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))


def transform(q, f):
    """Move every shape point through f (for toppling over)."""
    return [("k", np.array(f(e[1])), np.array(f(e[2])), *e[3:]) if e[0] == "k" else ("b", np.array(f(e[1])), *e[2:]) for e in q]


def scale(q, k, wide=1.):
    """Make a creature bigger; wide stretches it sideways only."""
    v = np.array([k, k * wide, k])
    return [("k", np.array(e[1]) * v, np.array(e[2]) * v, e[3] * k, e[4] * k, e[5]) if e[0] == "k" else ("b", np.array(e[1]) * v, np.array(e[2]) * v, e[3]) for e in q]


def topple(q, t, height, low):
    """Fall on the right side: t = 0 standing .. 1 lying down."""
    a = t * math.radians(82)
    c, s = math.cos(a), math.sin(a)
    return transform(q, lambda v: (v[0], v[1] * c + v[2] * s - t * height * .45, max(low * t, v[2] * c - v[1] * s + t * 5)))


# ── The Ancient Bear ─────────────────────────────────────────────────────────

def bear(step=None, gallop=None, rear=0., crouch=0., breath=0., nod=0., jaw=0., swipe=None, side=1, paws=None,
         spread=0., turn=0., fall=0., hind=0.):
    """step/gallop: phase 0..1 | rear: upright angle | crouch: lower body | nod: head up/down | jaw: open mouth
    swipe: paw angle in degrees, with paw `side` (1 = right) | paws: fixed spot of the front paws
    spread: front paws apart | turn: head sideways | hind: hind legs stretched back"""
    q   = []
    tau = math.tau
    bob = 0
    if step is not None: bob = abs(math.sin(step * tau)) * 1.2
    if gallop is not None:
        rear += math.sin(gallop * tau) * .24
        bob   = max(0, math.sin(gallop * tau + .8)) * 4
    hip = np.array([-12., 0, 14 - crouch + bob + breath * .3])
    along, up = np.array([math.cos(rear), 0, math.sin(rear)]), np.array([-math.sin(rear), 0, math.cos(rear)])
    def body(a, y, u): return tuple(hip + along * a + np.array([0, y, 0]) + up * u)
    puff = breath * .5

    # Trunk: rump, belly, and the high hump of the shoulders
    q += [ball(body(-1, 0, 0), (10.5, 10, 10), "bear"), cone(body(3, 0, -.6), body(17, 0, .4), 10.4 + puff, 10.6 + puff, "bear"),
          ball(body(18, 0, 4.4), (10, 9.4, 9.2 + puff), "bear"), ball(body(-10.5, 0, 3), 2.8, "bear_dark")]
    for a, y, u, r in ((14, 0, 13.4, 3), (9, -4, 11, 2.6), (8, 5, 10.4, 2.6), (3, 0, 10.8, 2.6), (-3, -3, 9.6, 2.4), (-4, 4, 9.2, 2.4)):
        q.append(cone(body(a, y, u - 2), body(a - 5.5, y * 1.2, u + .8), r, .7, "bear_dark"))     # shaggy back

    # The forest has grown over it: moss, glowing mushrooms, dead branches and a forgotten sword
    q += [ball(body(17, -4.4, 11), (6, 4.4, 2.8), "moss"), ball(body(10, 2, 9.8), (5, 4.6, 2.2), "moss"),
          ball(body(-2, -2, 9), (4.6, 4, 2.2), "moss"), ball(body(21, 5, 9.4), (3.4, 3.4, 2.4), "moss")]
    for a, y, u, r in ((15, -6.4, 14, 1.9), (18.6, -4, 15.4, 1.5), (0, -3.4, 12.6, 1.7), (10.6, 4, 13.2, 1.4)):
        q += [cone(body(a, y, u - 3.4), body(a, y, u - .4), .7, .7, "bone"), ball(body(a, y, u), (r, r, r * .7), "cap")]
    for s in (-1, 1):
        a, b, c = body(13, s * 6, 10), body(10.5, s * 10.5, 18), body(6.5, s * 12, 23.5)
        q += [cone(a, b, 1.6, 1.1, "wood"), cone(b, c, 1.1, .5, "wood"), cone(b, body(14, s * 13, 22), 1, .5, "wood")]
    q += [cone(body(5, -1, 9), body(1, -3, 21), .9, .9, "steel"), cone(body(1.6, -5.6, 19), body(1.6, .8, 20), .8, .8, "gold"),
          cone(body(1, -3, 21), body(.2, -3.4, 24.5), .8, .8, "leather"), ball(body(0, -3.5, 25), 1.1, "gold")]

    # Head hangs low from the shoulders; it stays fairly level when the bear stands up
    tilt = rear * .45 + nod - .22
    hx, hz = math.cos(tilt), math.sin(tilt)
    neck = np.array(body(23, 0, 3))
    cy, sy_ = math.cos(turn), math.sin(turn)
    def head(f, y, u):
        x = f * hx - u * hz; z = f * hz + u * hx
        return (neck[0] + x * cy - y * sy_, neck[1] + x * sy_ + y * cy, neck[2] + z)
    q += [cone(tuple(neck), head(7, 0, 0), 8, 7, "bear"), ball(head(8.4, 0, .6), (6.8, 7, 6.4), "bear"),
          cone(head(12.4, 0, -.8), head(17.6, 0, -1.4), 3.9, 3, "muzzle"), ball(head(20, 0, .2), (1.5, 1.8, 1.3), "void")]
    q.append(cone(head(11.5, 0, -3.4 - jaw), head(16.4, 0, -4 - jaw * 3.4), 2.8, 2, "bear_dark"))
    q.append(cone(head(12, 0, -3 - jaw), head(16.4, 0, -2.8 - jaw * 2), 2.4, 1.9, "mouth"))
    q += [cone(head(17.4, s * 1.9, -1.4), head(17.6, s * 1.9, -1.4 - 4.2 * min(1, jaw * 3)), .8, .3, "bone") for s in (-1, 1)]
    for s in (-1, 1):
        q += [ball(head(5.6, s * 5.6, 5.8), (1.9, 2.8, 2.9), "bear"), ball(head(6.6, s * 5.7, 5.8), (1.4, 1.7, 1.8), "bear_dark"),
              ball(head(13.4, s * 3.3, 2.4), 1.25, "eye_wolf"), cone(head(12.6, s * 1.8, 4.6), head(11, s * 5.2, 5), 1.3, 1, "bear_dark")]

    # Legs
    def leg(start, paw, r, front, lift=0.):
        mid = tuple((np.array(start) + paw) / 2 + (np.array([-1.6, 0, 0]) if front else np.array([1.8, 0, .4])))
        paw = np.array(paw, float)
        q.extend([cone(start, mid, r, r * .86, "bear"), cone(mid, tuple(paw), r * .86, r * .72, "bear_dark"),
                  ball(tuple(paw + (1.2, 0, 0)), (4.6, 3.8, 2.9), "bear_dark")])
        for c in (-1, 0, 1):
            q.append(cone(tuple(paw + (4.4, c * 2.1, -.2)), tuple(paw + (7.6 + lift, c * 2.5, -1.4 - lift)), 1, .4, "bone"))

    for s in (-1, 1):
        def gait(shift):
            if step is None: return 0, 0
            f = (step + shift) * tau
            return math.sin(f) * 7, max(0, math.cos(f)) * 3.4
        hx_, hz_ = gait(0 if s > 0 else .5)
        fx_, fz_ = gait(.5 if s > 0 else 0)
        if gallop is not None:
            g = gallop * tau + s * .25
            hx_, hz_ = math.sin(g + 2.6) * 11, max(0, math.cos(g + 2.6)) * 5
            fx_, fz_ = math.sin(g) * 12, max(0, math.cos(g)) * 6
        leg(body(0, s * 6, -2), (-12 + hx_ - hind, s * 7.6, 2.6 + hz_ + hind * .25), 5.8, False)
        shoulder = body(18, s * 7, -.5)
        if swipe is not None and s == side:
            a   = math.radians(swipe)
            paw = (8 + math.cos(a) * 21, math.sin(a) * 23, 14)
            leg(shoulder, paw, 5.6, True, 1.6)
        elif paws:
            leg(shoulder, (paws[0], s * (7 + spread), paws[1]), 5.6, True, 1.2 if paws[1] > 8 else 0)
        else:
            leg(shoulder, (12 + fx_ + rear * 4, s * (7 + spread), 2.6 + fz_ + (6 * rear if swipe is not None else 0)), 5.4, True)
    return scale(topple(q, fall, 22, 3) if fall else q, 1.2, 1.12)


def _gallop(n): return [dict(gallop=i / n, nod=-.1, jaw=.6) for i in range(n)]


BEAR = {
    "idle":    [dict(breath=b, nod=n) for b, n in ((0, 0), (.5, -.02), (1, -.05), (.5, -.02))],
    "walk":    [dict(step=i / 8, nod=math.sin(i / 8 * math.tau * 2) * .06, turn=math.sin(i / 8 * math.tau) * .08) for i in range(8)],
    "windup":  [dict(rear=r, swipe=a, nod=.05, jaw=j) for r, a, j in ((.15, 70, 0), (.32, 100, .4), (.42, 120, .8))],
    "swipe_r": [dict(rear=r, swipe=a, jaw=.8, turn=-math.radians(a) * .2, crouch=c) for r, a, c in
                ((.38, 85, 0), (.3, 45, 0), (.2, 5, 1), (.12, -35, 2), (.06, -65, 2))],
    "swipe_l": [dict(rear=r, swipe=a, side=-1, jaw=.8, turn=-math.radians(a) * .2, crouch=c) for r, a, c in
                ((.38, -85, 0), (.3, -45, 0), (.2, -5, 1), (.12, 35, 2), (.06, 65, 2))],
    "scrape":  [dict(crouch=3, rear=-.16, nod=-.25, paws=(p, z), jaw=j) for p, z, j in ((16, 2.6, 0), (20, 6, .3), (12, 4, .3), (6, 2.6, 0))],
    "charge":  _gallop(6),
    "rear":    [dict(rear=r, paws=(p, z), spread=s, jaw=j, nod=n) for r, p, z, s, j, n in
                ((.3, 15, 10, 1, .2, 0), (.62, 17, 26, 3, .6, .05), (.92, 15, 40, 6, 1.1, .2), (1.12, 11, 52, 8, 1.4, .35))],
    "slam":    [dict(rear=-.2, crouch=3, paws=(20, 2.6), spread=4, jaw=1, nod=-.15), dict(rear=-.1, crouch=2, paws=(18, 2.6), spread=3, jaw=.5, nod=-.1)],
    "jump":    [dict(crouch=5, rear=-.08, nod=.2, paws=(14, 2.6), spread=1), dict(rear=.55, paws=(30, 30), jaw=.8, hind=6),
                dict(rear=.1, paws=(27, 12), jaw=.9, hind=5), dict(rear=-.35, paws=(28, 3), spread=3, jaw=1, hind=5)],
    "stun":    [dict(crouch=7, rear=-.1, nod=n, turn=t, paws=(21, 2.6), spread=5, jaw=.4) for n, t in ((-.25, -.18), (-.3, 0), (-.25, .18), (-.3, 0))],
    "death":   [dict(rear=.35, jaw=1.1, nod=.3, paws=(16, 14)), dict(rear=.12, jaw=.9, nod=.1, fall=.15, crouch=2), dict(jaw=.7, fall=.4, crouch=3),
                dict(jaw=.5, fall=.7, crouch=3, nod=-.05), dict(jaw=.4, fall=.92, crouch=3, nod=-.1), dict(jaw=.3, fall=1, crouch=3, nod=-.15)],
}


# ── Wolf ─────────────────────────────────────────────────────────────────────

def wolf(phase=None, pose="run", breath=0., sway=0., jaw=0., fall=0.):
    q = []
    if pose == "sleep":
        q += [cone((-5, 1, 4), (4, -1, 4 + breath), 4.6, 5 + breath * .4, "fur"), cone((4, 0, 5), (7, 5, 3.6), 4.4, 3.4, "mane"),
              cone((7.5, 6, 3.4), (2.5, 9, 2.2), 2.9, 1.5, "fur"), cone((-8, 0, 3), (-3, 8, 2), 2.4, 1.3, "mane")]
        for s in (0, 1): q.append(cone((8.6 - s * 3, 4.8 + s * .8, 5.4), (9.6 - s * 3, 4.4 + s, 8.2), 1.4, .5, "mane"))
        return q
    low, stretch, head = {"run": (0, 0, 0), "crouch": (-2.8, -1.5, -3.4), "leap": (3, 4, 0), "hurt": (-1, -1.5, 2)}[pose]
    hop = abs(math.sin(phase * math.tau)) * 1.2 if phase is not None else 0
    z   = 10 + low + hop
    hz  = z + head + breath * .6 - fall * 5                             # a dead head hangs, dead legs stretch out
    f   = stretch
    # Deep chest, thin waist, raised rump when it crouches
    q += [cone((-8 - f * .5, 0, z + (2 if pose == "crouch" else 0)), (-1, 0, z + .4), 3.8, 3.6, "fur"),
          cone((-1, 0, z + .4), (5 + f * .5, 0, z + .6), 3.6, 5.2 + breath * .3, "fur"),
          cone((2, 0, z + 2.6), (8.5 + f, 0, hz + 3.8), 5.2 + breath * .3, 4.2, "mane"),
          ball((11 + f, 0, hz + 4.6), (3.9, 3.8, 3.4), "fur"),
          cone((12.5 + f, 0, hz + 4.1), (17.4 + f, 0, hz + 3.2), 2.2, 1.3, "fur"), ball((18.6 + f, 0, hz + 3.7), .95, "void"),
          cone((12 + f, 0, hz + 2.4 - jaw * .5), (16 + f, 0, hz + 1.8 - jaw * 2.4), 1.6, 1, "ruff")]
    q.append(cone((13 + f, 0, hz + 2.6 - jaw * .4), (16 + f, 0, hz + 2.6 - jaw), 1.3, .9, "mouth"))
    # Scruffy mane
    for x, y, u in ((6, 0, 7.6), (3, -3, 6.4), (3, 3, 6.4), (-1, 0, 5.4), (7.5, -4, 4.6), (7.5, 4, 4.6)):
        q.append(cone((x + f * .6, y, z + u - 1.6), (x - 4.6 + f * .4, y * 1.25, z + u + (1.6 if pose == "crouch" else .4)), 2, .5, "mane"))
    st = math.sin(phase * math.tau) * 2 if phase is not None else sway
    q += [cone((-10 - f, 0, z + 1), (-16 - f, st, z + (3 if pose != "leap" else 1)), 1.9, 2.6, "mane"),
          cone((-16 - f, st, z + 3), (-21 - f, st * 1.8, z + 1.6), 2.5, .6, "mane")]
    back = 3 if pose in ("crouch", "leap", "hurt") else 0               # ears flat when angry
    for s in (-1, 1):
        q += [cone((9.4 + f, s * 2.5, hz + 7), (8.6 + f - back, s * 3.2, hz + 11 - back * .8), 1.6, .5, "mane"),
              ball((14 + f, s * 1.9, hz + 5.9), .95, "eye_wolf")]
        for v, (hx, _) in enumerate(((4, 0), (-7, .5))):
            if pose == "leap": vx = 9 if v == 0 else -8; vz = z - 4
            else:
                g  = (phase or 0) * math.tau + (0 if (s > 0) == (v == 0) else math.pi)
                vx = math.sin(g) * 4.6 if phase is not None else (2.4 if pose == "crouch" and v == 0 else 0)
                vz = 1.2 + (max(0, math.cos(g)) * 2.4 if phase is not None else 0)
            vx += fall * (9 if v == 0 else -8); vz += fall * (z - 5)
            q += [cone((hx, s * 3.2, z - 1), (hx + vx * .4 + (-1.2 if v == 0 else 1.6), s * 3.4, (z + vz) / 2), 2.6, 1.6, "fur"),
                  cone((hx + vx * .4 + (-1.2 if v == 0 else 1.6), s * 3.4, (z + vz) / 2), (hx + vx, s * 3.4, vz), 1.6, 1.3, "fur"),
                  ball((hx + vx + .9, s * 3.4, vz), (1.9, 1.4, 1.1), "mane")]
    return topple(q, fall, 12, 1.4) if fall else q


WOLF = {
    "idle":   [dict(breath=b, sway=s) for b, s in ((0, -1), (.5, 0), (1, 1), (.5, 0))],
    "walk":   [dict(phase=i / 6) for i in range(6)],
    "crouch": [dict(pose="crouch", jaw=1), dict(pose="crouch", jaw=1, breath=-.5)],
    "leap":   [dict(pose="leap", jaw=1)],
    "hurt":   [dict(pose="hurt", jaw=1)],
    "sleep":  [dict(pose="sleep", breath=b) for b in (0, .5, 1, .5)],
    "death":  [dict(pose="hurt", fall=f, jaw=j) for f, j in ((.15, 1), (.4, 1), (.7, .7), (.92, .5), (1, .4))],
}


# ── Bandits ──────────────────────────────────────────────────────────────────

def _legs(p):
    q = []
    for s in (-1, 1):
        x, y, z = p.foot[s]
        q += [cone(p.leg(s, 0), p.leg(s, 1), 2.3, 1.9, "trousers"), cone(p.leg(s, .55), p.leg(s, 1), 2.3, 2.1, "leather"),
              ball((x + 1.3, y, z - .2), (2.9, 1.9, 1.6), "leather")]
    return q


def _tunic(p, color, hem, width=5.4):
    """Torso with a ragged hem that hangs over the legs."""
    q = [cone(p.pt(0, 0, 18), p.pt(0, 0, 11), 4, 4.4, color), cone(p.pt(0, -3.4, 19), p.pt(0, 3.4, 19), 2.9, 2.9, color)]
    for i, length in enumerate(hem):
        a = (i + .5) / len(hem) * math.tau
        top, end = (math.cos(a) * 3.2, math.sin(a) * 3.4, 12), (math.cos(a) * width - p.sway, math.sin(a) * width, length)
        q.append(cone(p.pt(*top), p.pt(*end), 2, 1.3, color))
    return q + [ball(p.pt(0, 0, 11.8), (4.9, 4.9, 1.3), "leather"), ball(p.pt(4.7, 0, 11.8), 1.1, "steel")]


def _arms(p, color):
    return [e for s in (-1, 1) for e in (cone(p.shoulder[s], p.arm(s, .6), 2.4, 2.2, color),
                                         cone(p.arm(s, .55), p.arm(s, .92), 2, 1.8, "leather"), ball(p.hand[s], 1.8, "leather"))]


def _hood(p, color, peak):
    q = [ball(p.pt(-.5, 0, 26.2), (5.6, 5.4, 5.7), color), cone(p.pt(-3, 0, 28.8), p.pt(-8.6, 0, peak), 3.2, .8, color),
         cone(p.pt(-1.6, -3.4, 20.8), p.pt(-1.6, 3.4, 20.8), 3, 3, color), ball(p.pt(2.7, 0, 25.6), (3.5, 3.9, 4), "void")]
    return q + [ball(p.pt(5.7, s * 1.75, 26.2), .95, "eye_red") for s in (-1, 1)]


def swordsman(p, **_):
    """Red hood, one stolen shoulder plate and a cloth over his face."""
    q  = _legs(p) + _tunic(p, "red", (7, 5, 8, 4.6, 7, 5.6, 8, 5)) + _arms(p, "red") + _hood(p, "red", 26.6)
    q += [ball(p.pt(3.4, 0, 22.8), (3.3, 3.6, 2.2), "bone"),                                          # face cloth
          ball(p.pt(0, 6.2, 20.6), (3.4, 3.1, 2.6), "steel"), cone(p.pt(0, 6.6, 22), p.pt(0, 9, 24.4), 1, .4, "steel"),
          cone(p.pt(3.2, 4, 19.6), p.pt(4.2, -3, 12.6), 1.1, 1.1, "leather")]                          # strap
    return q


def archer(p, bow=None, **_):
    """Slim purple cloak, a full quiver and a longbow."""
    q  = _legs(p) + _tunic(p, "bandit", (6, 6.6, 6, 6.6, 6, 6.6), 4.8) + _arms(p, "bandit") + _hood(p, "bandit", 25.2)
    q += character._cloth(p, "bandit", [7, 5.4, 6.4, 4.8, 7], "gold")
    q.append(cone(p.pt(-7.4, 3.6, 12), p.pt(-7.6, -2.6, 22), 2, 2.2, "leather"))
    for y, z in ((-3.4, 26), (-4.4, 25), (-2.4, 26.6)):                                                # arrows
        q += [cone(p.pt(-7.6, -2.6, 21), p.pt(-7.8, y, z), .5, .5, "wood"), ball(p.pt(-7.8, y, z), (.9, .9, 1.5), "bone")]
    hx, hy, hz = p.hand[-1]
    pts = [(hx + 2.4 - 4 * (i / 4) ** 2, hy, hz + i * 2.3) for i in range(-4, 5)]
    q  += [cone(pts[i], pts[i + 1], .95, .95, "wood") for i in range(8)]
    nock = p.hand[1] if bow else (pts[0][0], hy, hz)
    q  += [cone(end, nock, .35, .35, "bone") for end in (pts[0], pts[-1])]
    tip = (hx, hy, hz + .4) if bow is None else (hx + 5, hy, hz + .4)                                   # no arrow: hidden in his hand
    return q + [cone(tip if bow is None else p.hand[1], tip, .55, .55, "wood"), ball(tip, 1.1, "steel")]


def warden(p, **_):
    """Self-made lord of the woods: crested helm, stolen plate, fur collar, torn cape and the key on his belt."""
    q  = _legs(p) + _tunic(p, "red", (6, 4.6, 5.6, 4.2, 6, 4.6), 5.6)
    q += [ball(p.pt(.6, 0, 16.4), (4.9, 5.2, 4.8), "steel"), cone(p.pt(4.9, 0, 13.6), p.pt(5, 0, 6), 1.7, 2.2, "scarf")]
    for s in (-1, 1):
        q += [cone(p.shoulder[s], p.arm(s, .6), 2.6, 2.4, "leather"), cone(p.arm(s, .5), p.arm(s, .92), 2.5, 2.2, "steel"), ball(p.hand[s], 2.1, "steel"),
              ball(p.pt(0, s * 6.6, 20.8), (4, 3.6, 3), "steel"), ball(p.pt(0, s * 7.8, 18.4), (3.4, 2.6, 2.2), "steel"),
              cone(p.pt(0, s * 7.4, 22.6), p.pt(-.6, s * 10, 26), 1.1, .4, "bone"),
              cone(p.leg(s, .5), p.leg(s, .95), 2.6, 2.4, "steel")]
    for i in range(9):                                                                                # fur collar
        a = i / 9 * math.tau
        q.append(ball(p.pt(math.cos(a) * 3.6 - .6, math.sin(a) * 4.6, 21.4), 1.9, "ruff"))
    q += [ball(p.pt(0, 0, 27), (5.2, 4.9, 5.6), "steel"), ball(p.pt(3, 0, 26.6), (2.9, 3.6, 1.3), "void"),
          cone(p.pt(5.2, 0, 25), p.pt(4.6, 0, 22.6), .9, .7, "void"), cone(p.pt(-4, 0, 29), p.pt(4.4, 0, 29.4), 1, 1, "gold")]
    q += [cone(p.pt(x, 0, 31.6), p.pt(x - 2.6 - p.lean, p.sway * .6, z), 1.5, .9, "scarf") for x, z in ((3, 35.6), (.6, 36.4), (-2, 35.4), (-4, 32.6))]
    q += [ball(p.pt(5.6, s * 1.75, 26.7), .95, "eye_red") for s in (-1, 1)]
    q += [cone(p.pt(2.6, 5, 11), p.pt(3, 6, 6.4), .7, .7, "gold"), ball(p.pt(2.6, 5, 11.4), 1.4, "gold"), cone(p.pt(3, 6, 6.6), p.pt(4.6, 6, 6.6), .6, .6, "gold")]
    q += character._cloth(p, "red", [6, 3, 5.4, 2.4, 4.6, 3, 5.6, 2.6, 6], "gold", 1.5)
    return scale(q, 1.2)


HUMAN = {
    "idle":  [dict(breath=a) for a in (0, .4, .8, .4)],
    "walk":  [dict(step=i / 8, lean=.3) for i in range(8)],
    "hurt":  [dict(lean=-.6, breath=-.6, hands=((2.5, 8, 18), (3, -8, 18)))],
    "death": [dict(fall=v) for v in (.12, .35, .65, .9, 1)],
    # stance broken: sagged through the knees, arms hanging
    "broken": [dict(crouch=5.5, lean=l, hands=((5, 5, 7 + b), (6, -5, 7 + b))) for l, b in ((.75, 0), (.8, .4), (.85, 0), (.8, -.4))],
}
SWING = character.slash(1)[:character.SLASH]
AIM   = [dict(hands=((9 - 8.5 * b, 2.4, 19.4), (10.5, -1.6, 19.4)), bow=b, crouch=.6, twist=-.12) for b in (.15, .55, 1)]


def _human(draw):
    def shapes(bow=None, flow=None, hands_at=None, **pose):
        """flow: how his cloth hangs | hands_at: gets the spot of both hands"""
        p = Pose(**pose)
        if flow: p.flow = flow; p.sway += math.sin(flow[2]) * .5 * abs(flow[0])
        if hands_at is not None: hands_at.update(p.hand)
        return p.fall_over(draw(p, bow=bow))
    return shapes


# name -> (shape function, animations, frame size in art pixels)
ENEMIES = {
    "bear":      (bear, BEAR, 108),
    "wolf":      (wolf, WOLF, 72),
    "archer":    (_human(archer), {**HUMAN, "aim": AIM}, 72),
    "swordsman": (_human(swordsman), {**HUMAN, "swing": SWING}, 72),
    "warden":    (_human(warden), {**HUMAN, "swing": SWING}, 84),
}


def dead_eyes(q):
    """The light in the eyes goes out."""
    return [(*e[:-1], "void") if e[-1].startswith("eye") else e for e in q]


def frames(name, anim):
    """Shapes of every frame of one animation."""
    draw, anims, _ = ENEMIES[name]
    out = [draw(**pose) for pose in anims[anim]]
    return out[:len(out) // 2] + [dead_eyes(q) for q in out[len(out) // 2:]] if anim == "death" else out
