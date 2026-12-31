# character.py - The stranger and everything he can wear.
# Every piece is its own layer with the same pose, so every combination fits.
#
# New piece:  1) write a function that returns shapes  2) add it to PIECES
#             3) give it a name and effect in armor.py.  Done: puppet.py draws him live.
# Units: x = forward, y = sideways (right is +), z = up. Feet z=0, shoulders 19, head 26.
import math
import numpy as np
from art_render import ball, rotate, cone

class Pose:
    """Works out where every body part is in one frame."""
    flow = None                 # an enemy that lives: how its cloth hangs (behind, aside, wind)
    def __init__(self, step=None, breath=0., lean=0., hand=None, twist=0., fall=0., hands=None, crouch=0., both=False,
                 feet=None, rise=0., to=None, t=0., gait=None, still=False):
        """step: walk phase 0..1 | hand: sword angle in degrees | hands: fixed spot (right, left)
        both: second hand on the same weapon | crouch: bent knees | fall: 0..1 dying
        feet: fixed spots, side -> (x, lift) | rise: sword hand higher or lower
        to, t: blend towards another pose, 0..1 | gait: legs and bounce of a run, from puppet.stride
        still: the hands stay where they are when he turns his shoulders: he aims"""
        self.lean, self.twist, self.fall = lean, twist, fall
        wave = math.sin(step * 2 * math.pi) if step is not None else 0
        self.z0 = breath + abs(wave) * 1.3 - crouch
        self.top = lean * 6
        self.sway = math.sin(step * 4 * math.pi) * .8 if step is not None else breath * .5
        self.side, self.hips = 0., 0.                             # weight on one leg, turn of the hips
        self.foot = {}
        for s in (-1, 1):
            lift = max(0, math.cos(step * 2 * math.pi) * s) * 2.2 if step is not None else 0
            self.foot[s] = (wave * s * 5.5, s * 2.6, 1.6 + lift)
            if step is None and (hand is not None or crouch):      # wide fighting stance
                self.foot[s] = (-3.4 if s > 0 else 3.8, s * 3.2, 1.6)
            if feet: self.foot[s] = (feet[s][0], s * 3.4, 1.6 + feet[s][1])
        if gait:
            self.foot = {s: (x, y, 1.6 + z) for s, (x, y, z) in gait["feet"].items()}
            self.z0  += gait["bob"]; self.side, self.hips = gait["side"], gait["hips"]
            held = gait["held"]
            self.twist += gait["twist"] * (1 - .3 * len(held))
            if not hands:                                         # an empty hand swings against the legs, a full one stays in front
                w, up = gait["swing"], 1.5 + gait["pace"]
                loose = lambda s, w: (1.5 + w * 5.5, s * 6.5, 12.2 + max(w, 0) * up + abs(w) * .5)
                hands = ((4.6, 6.6, 12.6) if 1 in held else loose(1, -w), (5.4, -5.8, 13.6) if -1 in held else loose(-1, w))
        self.shoulder = {s: self.pt(0, s * 5, 18.8, 1) for s in (-1, 1)}
        if hands:                                                 # what he holds does not turn along with his shoulders
            turn = lambda s: 0 if still or gait and s in gait["held"] else 1
            self.hand = {1: self.pt(*hands[0], turn(1)), -1: self.pt(*hands[1], turn(-1))}
        elif hand is not None:
            # Past the shoulder the wrist takes over: the arm follows the blade only halfway
            a = math.radians(math.copysign(min(abs(hand), 65 + max(0, abs(hand) - 65) * .5), hand))
            def on_arc(r): return (math.cos(a) * r + self.top * .4, math.sin(a) * r, 16 + rise + self.z0)
            self.hand = {1: on_arc(9.5), -1: on_arc(5) if both else self.pt(.5, -7.6, 14, 1)}
        else:
            self.hand = {1: self.pt(3 - wave * 1.8, 6.6, 12), -1: self.pt(1 + wave * 3, -6.6, 12)}
        if to is not None: self._blend(Pose(**to), t)
    def _blend(self, other, t):
        mix = lambda a, b: a + (b - a) * t
        for k in ("lean", "twist", "z0", "top", "sway", "side", "hips"): setattr(self, k, mix(getattr(self, k), getattr(other, k)))
        for k in ("foot", "shoulder", "hand"):
            mine, theirs = getattr(self, k), getattr(other, k)
            setattr(self, k, {s: tuple(map(mix, mine[s], theirs[s])) for s in (-1, 1)})
    def pt(self, x, y, z, turn=None):
        """Point on the upper body: turns and leans along. The shoulders turn furthest,
        the hips lag behind and the head keeps looking ahead."""
        if turn is None:
            turn = .4 if z > 21 and (abs(y) < 6 or z > 28) else min(1, .5 + max(0, z - 11) / 14)
        x, y = rotate(x, y, self.twist * turn); return (x + self.top * min(1, z / 19), y + self.side * min(1, z / 12), z + self.z0)
    def arm(self, s, t):
        """Point on the arm: t=0 shoulder, t=1 hand."""
        return self._limb(self.shoulder[s], self.hand[s], t, 8.8, (-.8, s * .5, -.35))
    def leg(self, s, t):
        hip = (self.top * .4 - s * self.hips * .4, s * 2.3 + self.side * .8, 10 + self.z0 * .6)
        return self._limb(hip, self.foot[s], t, 9.2, (1, 0, .25))
    @staticmethod
    def _limb(a, b, t, length, way):
        """Point on an arm or leg. Too long for the distance? Then the joint halfway bends out."""
        short = length ** 2 - sum((q - p) ** 2 for p, q in zip(a, b))
        bend  = math.sqrt(short) / 2 if short > 0 else 0
        joint = [(p + q) / 2 + w * bend for p, q, w in zip(a, b, way)]
        a, b, t = (a, joint, t * 2) if t < .5 else (joint, b, t * 2 - 1)
        return tuple(p + (q - p) * t for p, q in zip(a, b))
    def fall_over(self, q):
        if not self.fall: return q
        a = self.fall * math.radians(84); c, s = math.cos(a), math.sin(a)
        tip = lambda v: np.array([v[0] * c - v[2] * s + self.fall * 9, v[1], max(1.4, v[0] * s + v[2] * c)])
        return [("k", tip(e[1]), tip(e[2]), *e[3:]) if e[0] == "k" else ("b", tip(e[1]), e[2], e[3]) for e in q]

# ---------------------------------------------------------------- the man himself
def figure(p):
    q = []
    for s in (-1, 1):
        x, y, z = p.foot[s]
        q += [cone(p.leg(s, 0), p.leg(s, .5), 2.4, 2.1, "trousers"), cone(p.leg(s, .5), p.leg(s, 1), 2.1, 1.9, "trousers"), cone(p.leg(s, .6), p.leg(s, 1), 2.2, 2.1, "leather"),
              ball((x + 1.3, y, z - .2), (2.9, 1.9, 1.6), "leather"),
              cone(p.shoulder[s], p.arm(s, .5), 2.2, 1.9, "shirt"), cone(p.arm(s, .5), p.arm(s, .78), 1.9, 1.8, "shirt"), cone(p.arm(s, .78), p.arm(s, .95), 1.6, 1.5, "skin"), ball(p.hand[s], 1.8, "skin")]
    q += [cone(p.pt(0, 0, 18), p.pt(0, 0, 11), 4, 4, "shirt"), cone(p.pt(0, -3.2, 18.8), p.pt(0, 3.2, 18.8), 2.8, 2.8, "shirt"),
          ball(p.pt(0, 0, 11.4), (4.4, 4.4, 1.2), "leather"), ball(p.pt(4.2, 0, 11.4), 1.1, "gold"),
          ball(p.pt(0, 0, 26.4), (5.3, 5.1, 5.6), "skin"), ball(p.pt(5.4, 0, 25.7), (1, .8, .9), "skin"),
          # red scarf: keeps you recognisable, even in full gear
          cone(p.pt(.3, 0, 19.2), p.pt(-1, 0, 19.8), 4, 4.2, "scarf")]
    dead = p.fall > .5
    for s in (-1, 1):
        q += [ball(p.pt(4.6, s * 2.1, 27.7), (.9, 1.2, .5) if dead else (1, .9, 1.45), "hair" if dead else "pupil"), ball(p.pt(-.2, s * 4.9, 25.6), (1.2, .8, 1.4), "skin")]
    return q

def scarf_tail(p):
    """Only for a still picture, in the game puppet.py lets it wave."""
    return [cone(p.pt(-4, 1.4, 20), p.pt(-7.4 - p.lean, 2 - p.sway * 1.6, 18 + p.lean), 1.7, 1.5, "scarf"),
            cone(p.pt(-7.4 - p.lean, 2 - p.sway * 1.6, 18 + p.lean), p.pt(-10.6 - p.lean * 4, 2.6 + p.sway * 2.6, 14.6 + p.lean * 3 + p.sway), 1.5, .9, "scarf")]

def hair_low(p):
    """Hair that also shows below a hat."""
    return [ball(p.pt(-2.3, 0, 26.8), (4.4, 5.3, 4.9), "hair")] + [
        cone(p.pt(x, y, 25), p.pt(x * 1.25, y * 1.2, z), 1.5, .5, "hair") for x, y, z in ((-5, 0, 21.6), (-4, 3.2, 22), (-4, -3.2, 21.8), (-1.6, 4.9, 22.8), (-1.6, -4.9, 22.8))]

def hair(p):
    q = hair_low(p) + [ball(p.pt(-1.6, 0, 29.6), (5.2, 5.4, 3.7), "hair")]
    tufts = ((2.6, 1.8, 31.4, 4.8, 3.6, 31.2), (2.8, -.6, 31.8, 5.2, -1.4, 31.6), (1, -3.2, 31, 1.4, -6.4, 30.4), (1, 3.6, 31, 2, 6.6, 32.6),
               (-1, -2.6, 31.6, -.4, -5.4, 34), (1, .4, 31.8, 3.4, 1.4, 34.4), (-3.4, 1.4, 31, -6.4, 2.6, 33.4), (-4.6, -1.6, 29.4, -8, -2.8, 30.6))
    return q + [cone(p.pt(*v[:3]), p.pt(*v[3:]), 1.7, .5, "hair") for v in tufts]

# ---------------------------------------------------------------- head
def wayfarers_hat(p):
    return [ball(p.pt(-2, 0, 30.6), (7.2, 7.8, 1), "shadow"), cone(p.pt(-1.8, 0, 31), p.pt(-2.4, 0, 35.4), 4.6, 2.9, "shadow"),
            cone(p.pt(-2.4, 0, 35.4), p.pt(-7, 1.2, 38.4), 2.9, .8, "shadow"), ball(p.pt(-1.8, 0, 32.2), (5.1, 5.1, 1.1), "gold")]

def iron_helm(p):
    q = [ball(p.pt(-1.1, 0, 27.6), (5.9, 5.7, 5.8), "steel"), cone(p.pt(4.4, 0, 31), p.pt(5.6, 0, 25.4), .8, .8, "steel"),
         cone(p.pt(3.8, 0, 32.2), p.pt(-5.6, 0, 31), .9, 1.1, "gold")]
    return q + [cone(p.pt(1.8, s * 4.7, 26.5), p.pt(2.4, s * 4.2, 22.8), 1.4, 1, "steel") for s in (-1, 1)]

def hood(p):
    return [ball(p.pt(-1.7, 0, 26.5), (5.9, 5.9, 6.2), "cloak"), cone(p.pt(-3.4, 0, 29), p.pt(-8.6, 0, 27.6), 3.4, .9, "cloak"),
            cone(p.pt(1.6, -3.6, 30.2), p.pt(1.6, 3.6, 30.2), 2, 2, "cloak")] + [
            cone(p.pt(1.4, s * 4.4, 29.6), p.pt(.8, s * 4.6, 22.4), 1.7, 1.7, "cloak") for s in (-1, 1)]

# ---------------------------------------------------------------- body
def leather_harness(p):
    q = [cone(p.pt(.2, 0, 17.8), p.pt(.2, 0, 12.4), 4.8, 4.6, "leather"), cone(p.pt(4.6, -3, 18.5), p.pt(4.8, 2.6, 13.4), .7, .7, "gold")]
    for s in (-1, 1):
        q += [ball(p.pt(0, s * 5.7, 19.4), (3, 2.7, 2.2), "leather"), cone(p.arm(s, .55), p.arm(s, .85), 2.3, 2.1, "leather")]
    for i in range(7):
        a = i * math.tau / 7; q.append(cone(p.pt(math.cos(a) * 3.7, math.sin(a) * 3.7, 11.5), p.pt(math.cos(a) * 5, math.sin(a) * 5, 8), 1.5, 1.5, "leather"))
    return q

def plate_armor(p):
    q = [ball(p.pt(.7, 0, 16.8), (4.9, 5.3, 5), "steel"), cone(p.pt(5.3, 0, 19.6), p.pt(5.4, 0, 13.6), .6, .6, "gold"),
         cone(p.pt(0, 0, 12), p.pt(0, 0, 8.6), 4.5, 5.6, "steel"), ball(p.pt(0, 0, 11.8), (5.1, 5.1, .9), "gold")]
    for s in (-1, 1):
        q += [ball(p.pt(0, s * 6.4, 20), (3.7, 3.4, 2.8), "steel"), ball(p.pt(0, s * 7.2, 18.2), (3.2, 2.6, 2.2), "steel"),
              cone(p.arm(s, .5), p.arm(s, .88), 2.5, 2.3, "steel"), ball(p.hand[s], 2.1, "steel"),
              cone(p.leg(s, .5), p.leg(s, .92), 2.6, 2.4, "steel")]
    return q

# ---------------------------------------------------------------- cloak
def _cloth(p, color, hem, clasp, flare=1.65):
    """Strips of cloth from shoulder to hem that trail behind when moving."""
    behind, aside, wind = p.flow or (p.lean, 0, 0)
    q = [cone(p.pt(-1.6, -4.8, 20.2), p.pt(-1.6, 4.8, 20.2), 2.7, 2.7, color)]
    for i, z in enumerate(hem):
        y = -5.4 + i * 10.8 / (len(hem) - 1); curve = 1.6 * (1 - (y / 5.4) ** 2)
        a = p.pt(-2.6 - curve, y, 19.4)
        b = p.pt(-4.4 - curve - behind * 7 - p.sway * (1 + .4 * math.sin(i)) - math.sin(wind - i * 1.1) * .8 * abs(behind), y * flare - aside * 5, z + behind * 3)
        q.append(cone(a, b, 1.5, 1.7, color))
    return q + [ball(p.pt(4.4, s * 2.4, 19.8), 1, clasp) for s in (-1, 1)]

# key -> colour, height of the hem per strip, how wide the hem is compared to the shoulders
CAPES = {"travel_cloak": ("cloak", [5] * 7, 1.6), "shadow_cloak": ("shadow", [6, 2.6, 5.6, 2, 5.6, 2.6, 6], 1.75)}
def clasps(p, key):
    """The part of a cape that does not wave."""
    color = CAPES[key][0]
    q = [cone(p.pt(-1.6, -4.8, 20.2), p.pt(-1.6, 4.8, 20.2), 2.7, 2.7, color)]
    q += [ball(p.pt(4.4, s * 2.4, 19.8), 1, "eye_red" if key == "shadow_cloak" else "gold") for s in (-1, 1)]
    if key == "shadow_cloak": q += [cone(p.pt(-3.2, s * 1.5, 20), p.pt(-4.2, s * 4.6, 26), 2, .8, "shadow") for s in (-1, 1)]
    return q
def travel_cloak(p): return _cloth(p, *CAPES["travel_cloak"][:2], "gold") + clasps(p, "travel_cloak")
def shadow_cloak(p): return _cloth(p, *CAPES["shadow_cloak"][:2], "eye_red", 1.8) + clasps(p, "shadow_cloak")

# ---------------------------------------------------------------- lists
PIECES = {                                    # slot -> key -> draw function (names and effects: armor.py)
    "head":  {"wayfarers_hat": wayfarers_hat, "iron_helm": iron_helm, "hood": hood},
    "body":   {"leather_harness": leather_harness, "plate_armor": plate_armor},
    "cloak": {"travel_cloak": travel_cloak, "shadow_cloak": shadow_cloak},
}
HAIR = {None: "hair", "wayfarers_hat": "hair_low"}   # other headgear hides the hair
LAYERS = {"figure": figure, "scarf_tail": scarf_tail, "hair": hair, "hair_low": hair_low,
         **{k: f for slot in PIECES.values() for k, f in slot.items()}}
LOOSE = {"scarf_tail", *CAPES}                        # moves by itself in the game, see puppet.py
HANDS_BLOCK = ((7, 3, 17), (7.4, -3, 17.5))
HANDS_BACK = ((-4.5, 6, 15), (-5.5, -6, 16))

# ---------------------------------------------------------------- attacks
SLASH = 13                                    # frames of a slash; two more bring him back to rest
def _settle(pose): return [dict(pose, to={}, t=t) for t in (.35, .7)]

def _between(keys, u):
    """Pose at moment u (0..1), flowing through evenly spaced key poses. Each key is a row of numbers:
    right hand x, y, z | left hand x, y, z | twist | lean | crouch | right foot | left foot"""
    x = u * (len(keys) - 1); i = min(int(x), len(keys) - 2); t = x - i
    k = lambda j: np.array(keys[max(0, min(len(keys) - 1, j))], float)
    a, b, c, d = k(i - 1), k(i), k(i + 1), k(i + 2)      # a curve through the keys, so nothing jerks
    v = b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
    hand = lambda x, y, z: (*rotate(x, y, -v[6]), z)     # keys say where a hand is, however far he turned
    lift = 2.6 * math.sin(u * math.pi)
    return dict(hands=(hand(*v[:3]), hand(*v[3:6])), twist=v[6], lean=v[7], crouch=v[8],
                feet={1: (v[9], lift * (keys[-1][9] > keys[0][9])), -1: (v[10], lift * (keys[-1][10] > keys[0][10]))})

def diagonal(keys):
    """A sword blow from the legs up. Same frames as slash(), plus one between rest and the windup."""
    frames = [_between(keys, i / (SLASH - 1)) for i in range(SLASH)]
    return frames + _settle(frames[-2]) + [dict(frames[1], to={}, t=.5)]

# From the right hip, turned away and deep in the knees, up over the left shoulder
RISE = [(-6, 7, 9,       6, -3, 16,     1.05, .2, 3.6,  -6, 4.5),
        (3, 9.5, 9.5,    5, -5, 15,     .75, .55, 3.6,  -3, 3),
        (10.4, 1.5, 14,  0, -7.6, 13,   -.05, .75, 2.2,  2, 0),
        (6, -7, 21.5,   -4, -7.5, 12,   -.75, .4, .6,    6, -3),
        (-2, -7, 27,    -6, -5.5, 12,  -1.1, -.05, 0,    7.5, -5.5)]
# ... and from there all his weight down again, to the right
CUT = [(-3, -6, 28,      1, -8, 17,    -1.15, -.25, .2,  6, -6),
       (5.5, -6.5, 25,   3, -7, 16,    -.7, .3, .4,     4, -2),
       (10.6, .5, 16,    0, -7.6, 14,   .05, .95, 2.6,  0, 3),
       (6, 8.5, 9.5,    -4, -7, 15,     .75, 1, 4.2,   -4, 7),
       (-3, 9.5, 8,     -5, -6, 17,     1.1, .7, 4.6,  -6, 8)]

def slash(d, both=False):
    """The whole body behind one sweep of the blade, from -120 to 120 degrees (d = -1: the other way).
    He steps out, sinks into it halfway and turns through."""
    frames = []
    for i in range(SLASH):
        u = i / (SLASH - 1); peak = math.sin(u * math.pi); h = d * (240 * u - 120)
        frames.append(dict(hand=h, twist=math.radians(h) * .48, lean=.1 + .5 * peak, crouch=.4 + 1.8 * peak, both=both, rise=d * (2.4 - 4.8 * u),
                           feet={d: (-5 + 11.5 * u, 2.6 * peak), -d: (4.5 - 10 * u, 0)}))
    return frames + _settle(frames[-2])

# Stabs: coil frames, then three frames of the blow itself (the last one is held), then back to rest
COILS  = {"thrust": 3, "stab": 2, "stabl": 2, "pounce": 2, "cross": 2, "poke": 2,
          "shoot": 3, "loft": 3, "hop": 3, "kick": 2, "aim": 2, "bash": 2, "cast": 2, "castl": 2, "gust": 2, "gustl": 2,
          "invoke": 2, "hurl": 2, "plant": 2}
_COIL  = dict(hands=((-5, 6, 16.5), (6, -4.5, 16)), twist=.7, crouch=1.6, lean=-.3, feet={1: (-5, 0), -1: (3.5, 0)})
_DEEP  = dict(hands=((-7.5, 5.5, 17), (7.5, -3.5, 17)), twist=.95, crouch=2.6, lean=-.65, feet={1: (-7, 0), -1: (4.5, 0)})
_LUNGE = dict(hands=((7.6, 5.6, 16.5), (-3, -8, 14)), twist=-.5, crouch=2.6, lean=.8, feet={1: (8, 0), -1: (-7, 0)})
def _stab(coil, end): return [dict(coil, to=end, t=.5), dict(coil, to=end, t=.85), end] + _settle(end)
THRUST = [dict(_COIL, to={}, t=.45), _COIL, _DEEP] + _stab(_DEEP, _LUNGE)
# Dagger: short and from the shoulder, the feet hardly move so it can go on and on
_READY = dict(hands=((-3.4, 6.6, 15.5), (5.5, -4.5, 16.5)), twist=.55, crouch=1.4, lean=.1, feet={1: (1, 0), -1: (-3, 0)})
_JAB   = dict(hands=((8, 4.6, 17), (-1.5, -7.6, 14.5)), twist=-.5, crouch=2.2, lean=.65, feet={1: (6, 0), -1: (-5.5, 0)})
STAB   = [dict(_READY, to={}, t=.45), _READY] + _stab(_READY, _JAB)

# From behind a shield: it stays up in front, the sword waits at his hip and comes out beside it
GUARD  = dict(hands=((-2, 7, 13.5), (7.6, -2.6, 16.5)), crouch=1.4, lean=.15)
_DRAWN = dict(hands=((-5, 6.8, 14.5), (7.6, -2.8, 16.8)), crouch=1.8, lean=.05, feet={1: (-4, 0), -1: (3, 0)})
_POKE  = dict(hands=((9.4, 5.4, 16), (5.6, -4, 16.5)), twist=-.15, crouch=2.2, lean=.6, feet={1: (-3, 0), -1: (6, 0)})
POKE   = [dict(_DRAWN, to=GUARD, t=.45), _DRAWN] + _stab(_DRAWN, _POKE)

def mirror(pose):
    """The same pose with left and right swapped."""
    out = dict(pose)
    if "hands" in pose: out["hands"] = tuple((x, -y, z) for x, y, z in reversed(pose["hands"]))
    if "feet" in pose: out["feet"] = {-s: spot for s, spot in pose["feet"].items()}
    if "twist" in pose: out["twist"] = -pose["twist"]
    if "to" in pose: out["to"] = mirror(pose["to"])
    return out

# Two weapons: a leap behind both points, and a cut with both blades: crossed beside his head, then open to both hips
_CROUCH = dict(hands=((-5.5, 6.5, 14), (-5.5, -6.5, 14)), crouch=3.6, lean=.6, feet={1: (-4, 0), -1: (4, 0)})
_SOAR   = dict(hands=((8, 3.8, 18), (8, -3.8, 18)), crouch=.6, lean=1.05, feet={1: (-6.5, 2.4), -1: (-2.5, 3.4)})
_POUNCE = dict(hands=((9, 3.4, 15), (9, -3.4, 15)), crouch=3.4, lean=.95, feet={1: (7, 0), -1: (-7, 0)})
POUNCE  = [dict(_CROUCH, to={}, t=.4), _CROUCH, dict(_SOAR, to=_CROUCH, t=.35), _SOAR, _POUNCE] + _settle(_POUNCE)
_FOLD  = dict(hands=((2.6, -6, 25.5), (3.8, 6, 24.5)), crouch=1.2, lean=-.3, feet={1: (-4, 0), -1: (3.5, 0)})
_MEET  = dict(hands=((9.2, -1, 20.5), (9.6, 1, 19.5)), crouch=1.8, lean=.6, feet={1: (3, 1), -1: (-2, 0)})
_OPEN  = dict(hands=((1, 9, 10.5), (1, -9, 10.5)), crouch=2.8, lean=.85, feet={1: (7, 0), -1: (-5.5, 0)})
CROSS  = [dict(_FOLD, to={}, t=.45), _FOLD, _MEET, dict(_OPEN, to=_MEET, t=.3), _OPEN] + _settle(_OPEN)

# Bow: the left hand holds it, the right one draws back to his cheek; his chest turns open behind the arrow
def _blow(coils, blow, end=None): return [dict(coils[0], to={}, t=.5)] + coils + [dict(blow, to=coils[-1], t=.35), blow, end or blow] + _settle(end or blow)
_SIDE  = {1: (-4.5, 0), -1: (4.5, 0)}
_NOCK  = dict(hands=((6, .8, 17.6), (9, -2, 17.6)), twist=.35, crouch=.6, feet=_SIDE, still=True)
_FULL  = dict(hands=((-3.4, 3.2, 20.6), (10.8, -1, 19.2)), twist=1, crouch=1.2, lean=-.08, feet=_SIDE, still=True)
_LOOSE = dict(hands=((-6.4, 6, 21), (11, -2, 18.8)), twist=1.2, crouch=1.2, lean=-.2, feet=_SIDE, still=True)
SHOOT  = _blow([_NOCK, _FULL], _LOOSE)
_UP    = dict(_FULL, hands=((-2.6, 3, 17), (7.4, -1, 27)), lean=-.7, crouch=1.6)            # at the moon
LOFT   = _blow([_NOCK, _UP], dict(_UP, hands=((-5, 6, 15.5), (7.6, -1.6, 27.4)), lean=-.85))
_DIP   = dict(_FULL, hands=((.5, 2.6, 18), (10, -1.4, 17.4)), crouch=3.2, lean=.3)         # deep in his knees ...
_FLOAT = dict(_LOOSE, crouch=-.6, lean=-.75, feet={1: (5, 3.4), -1: (8.5, 2.4)})           # ... off the ground, legs ahead ...
HOP    = _blow([_NOCK, _DIP], _FLOAT, dict(_LOOSE, crouch=3, lean=.35, feet={1: (-6.5, 0), -1: (4, 0)}))     # ... and down
_KNEE  = dict(hands=((2, 7, 15.5), (6, -6, 16.5)), twist=-.2, crouch=.6, lean=-.15, feet={1: (4, 9), -1: (0, 0)}, still=True)
_KICK  = dict(hands=((-4, 8, 16), (3, -8, 18)), twist=.45, crouch=-.4, lean=-.35, feet={1: (13, 10), -1: (-4.5, 0)}, still=True)
KICK   = [dict(_KNEE, to={}, t=.5), _KNEE] + _stab(_KNEE, _KICK)
# Crossbow: both hands on the stock, against his shoulder
CARRY  = dict(hands=((1.4, 4.4, 13), (7, -1.2, 13.4)), still=True)
_SHOULDER = dict(hands=((1.6, 2.8, 18), (8.6, -.4, 17.8)), twist=.45, crouch=.9, lean=.12, feet=_SIDE, still=True)
_KNOCK    = dict(hands=((-2.2, 3.4, 19.4), (4.8, .2, 20)), twist=.75, crouch=1.4, lean=-.42, feet={1: (-6.5, 0), -1: (4, 0)}, still=True)
AIM    = [dict(_SHOULDER, to=CARRY, t=.5)] + [_SHOULDER, dict(_KNOCK, to=_SHOULDER, t=.2), _KNOCK, dict(_KNOCK, to=_SHOULDER, t=.55)] + _settle(_SHOULDER)
_STOCK = dict(hands=((-4, 6, 18), (.5, -.5, 21)), twist=.8, crouch=1.6, lean=-.15, feet={1: (-4, 0), -1: (4, 0)}, still=True)
_BUTT  = dict(hands=((9.4, .5, 19.5), (5, -5, 17)), twist=-.7, crouch=2, lean=.75, feet={1: (7, 0), -1: (-5, 0)}, still=True)
BASH   = [dict(_STOCK, to=CARRY, t=.45), _STOCK] + _stab(_STOCK, _BUTT)
LOAD   = [dict(hands=(h, (8, -.6, 7.4)), crouch=c, lean=.6, still=True) for h, c in (((7, .6, 7.8), 2.2), ((7, .6, 7.8), 2.6), ((1.4, 2.2, 12.6), 1.8), ((1, 2.4, 13), 1.6))]
# Wand: a flick from the shoulder. Staff: with his whole back
_WIND  = dict(hands=((-1.6, 8, 21.5), (5.5, -5, 15.5)), twist=.6, crouch=.8, lean=-.1, feet={1: (-3, 0), -1: (3, 0)}, still=True)
_FLICK = dict(hands=((10, 2.4, 18.4), (-1.5, -7.4, 14.5)), twist=-.4, crouch=1.4, lean=.45, feet={1: (4.5, 0), -1: (-4.5, 0)}, still=True)
CAST   = [dict(_WIND, to={}, t=.5), _WIND] + _stab(_WIND, _FLICK)
_FOLDED = dict(hands=((3.4, -6.4, 19), (4.4, -4, 15)), twist=-.95, crouch=1.8, lean=.05, feet={1: (-2, 0), -1: (3.5, 0)}, still=True)
_SWEEP  = dict(hands=((7.8, 7.4, 17.6), (1, -8, 14)), twist=.4, crouch=2.2, lean=.6, feet={1: (6, 0), -1: (-5, 0)}, still=True)
GUST   = [dict(_FOLDED, to={}, t=.5), _FOLDED] + _stab(_FOLDED, _SWEEP)
_CALL  = dict(hands=((1.5, 5, 29.5), (3, -8, 19)), twist=.1, crouch=.2, lean=-.35, feet={1: (-3, 0), -1: (3, 0)}, still=True)
_SEND  = dict(hands=((8.6, 5, 21), (6.8, -7, 20)), twist=0, crouch=2, lean=.5, feet={1: (4, 0), -1: (-4, 0)}, still=True)
INVOKE = [dict(_CALL, to={}, t=.5), _CALL] + _stab(_CALL, _SEND)
_BACK  = dict(hands=((-3.4, 5.4, 21), (2.6, 1.6, 17.4)), twist=.85, crouch=1.4, lean=-.3, feet={1: (-5, 0), -1: (4, 0)}, still=True)
_HURL  = dict(hands=((9, 1.4, 20), (4, -2.6, 16)), twist=-.4, crouch=2, lean=.7, feet={1: (6, 0), -1: (-5, 0)}, still=True)
HURL   = [dict(_BACK, to={}, t=.5), _BACK] + _stab(_BACK, _HURL)
_RAISE = dict(hands=((5.4, 2, 24), (5, -.6, 19.5)), crouch=0, lean=-.25, feet={1: (-2.5, 0), -1: (2.5, 0)}, still=True)
_PLANT = dict(hands=((7.6, 1.4, 14), (7.2, -1, 10.6)), crouch=3.6, lean=.7, feet={1: (4.5, 0), -1: (-5.5, 0)}, still=True)
PLANT  = [dict(_RAISE, to={}, t=.5), _RAISE] + _stab(_RAISE, _PLANT)

_LAND = dict(hands=((8, 1, 10.5), (5.4, .4, 12.4)), crouch=3.6, lean=1, feet={1: (7, 0), -1: (-6, 0)})
CHOP = [dict(hands=((1, 4.4, 23), (2.4, 1.6, 21)), twist=.3, crouch=.8, feet={1: (-3, 0), -1: (3, 0)}),
        dict(hands=((-3.4, 3.4, 27.5), (-1.2, 1.4, 26)), twist=.35, crouch=1.6, lean=-.3, feet={1: (-5, 0), -1: (4, 0)}),
        dict(hands=((4.6, 2, 27.5), (3, .8, 25)), twist=.15, lean=.3, feet={1: (1, 3), -1: (0, 0)}),
        dict(hands=((9, 1.2, 19), (6.4, .5, 18.6)), crouch=1.8, lean=.7, feet={1: (6, 1), -1: (-4, 0)}), _LAND] + _settle(_LAND)

ANIMS = {
    "idle":  [dict(breath=a) for a in (0, .4, .8, .4)],
    "walk":  [dict(step=i / 8, lean=.25) for i in range(8)],
    "slashr": slash(1), "slashl": slash(-1), "slashr2": slash(1, both=True), "thrust": THRUST, "chop": CHOP,
    "rise": diagonal(RISE), "cut": diagonal(CUT), "stab": STAB,
    "stabl": [mirror(p) for p in STAB], "pounce": POUNCE, "cross": CROSS,
    "guard": [GUARD], "poke": POKE,
    "shoot": SHOOT, "loft": LOFT, "hop": HOP, "kick": KICK, "aim": AIM, "bash": BASH, "carry": [CARRY], "load": LOAD,
    "cast": CAST, "castl": [mirror(p) for p in CAST], "gust": GUST, "gustl": [mirror(p) for p in GUST],
    "invoke": INVOKE, "hurl": HURL, "plant": PLANT,
    "dash":  [dict(step=.2, lean=1.1, hands=HANDS_BACK), dict(step=.3, lean=1.3, hands=HANDS_BACK)],
    "hurt":  [dict(lean=-.6, breath=-.6, hands=((2.5, 8, 18), (3, -8, 18)))],
    # first frame stands still, the rest walks with the weapon raised
    "block":  [dict(hands=HANDS_BLOCK, crouch=1, lean=.1)] + [dict(step=i / 8, hands=HANDS_BLOCK, crouch=1, lean=.2) for i in range(8)],
    "smash":   [dict(hands=((10, 1.5, 12), (6.5, .5, 14)), crouch=4.5, lean=1)],
    "death": [dict(fall=v) for v in (.12, .3, .55, .8, .95, 1)],
}

def layers_for(outfit):
    """outfit = {"head": key or None, "body": ..., "cloak": ...}"""
    h = outfit.get("head")
    return [l for l in ("figure", "scarf_tail", HAIR.get(h), h, outfit.get("body"), outfit.get("cloak")) if l in LAYERS]
