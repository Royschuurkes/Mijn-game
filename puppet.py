# puppet.py - Draws the player live, every frame again. No pictures on disk, so a change in
# character.py or armor.py is visible at once and every movement is smooth.
#
# render()    turns balls and cones into pixel art, with light, outline and depth
# stride()    how he runs: legs, hips, shoulders, bounce
# Cloth       cape and scarf: a net of points that lags behind
# Stranger    puts it together: glides from pose to pose, leans into speed and swings back
import math

import numpy as np
import pygame

import art_render
import character
from art_render import CP, GROUND, MAT, SP, cone, rotate

SIZE  = 80                              # size of the drawing in art pixels
FLOOR = SIZE * GROUND                   # height of the ground line in it
LIGHT = np.array([-.5, .25, .83]) / np.linalg.norm([-.5, .25, .83])
LIGHT = np.array([LIGHT[0], LIGHT[1] * SP - LIGHT[2] * CP, LIGHT[1] * CP + LIGHT[2] * SP], np.float32)     # as the camera sees it


# ── From shapes to pixels ────────────────────────────────────────────────────

def _view(angle):
    """Matrix from the puppet's own axes to: right on screen, down on screen, towards the camera."""
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0], [s * SP, c * SP, -CP], [s * CP, c * CP, SP]], np.float32)


def _pixels(left, right, top, bottom):
    """All pixels inside a list of boxes: (which box, x, y)."""
    x0, y0, x1, y1 = np.clip((np.floor(left), np.floor(top), np.ceil(right), np.ceil(bottom)), 0, SIZE).astype(np.int32)
    w   = x1 - x0
    n   = w * (y1 - y0)
    box = np.repeat(np.arange(len(n)), n)
    j   = np.arange(len(box)) - (np.cumsum(n) - n)[box]
    row, column = np.divmod(j, w[box])
    return box, x0[box] + column, y0[box] + row


def _capsules(ends, r):
    """Cones with round ends. Gives (pixel, depth, shape) and a function for the normals of some of them."""
    lo, hi = (ends[..., :2] - r[..., None]).min(1), (ends[..., :2] + r[..., None]).max(1)
    i, x, y = _pixels(lo[:, 0], hi[:, 0], lo[:, 1], hi[:, 1])
    a, ab  = ends[:, 0], ends[:, 1] - ends[:, 0]
    flat   = ab[:, 0] ** 2 + ab[:, 1] ** 2 + 1e-4
    steep  = ab[:, 2] / np.sqrt((flat + ab[:, 2] ** 2) * flat)
    abx, aby, abz, ax, ay, az, ra, dr, st, fl = np.stack(
        (ab[:, 0], ab[:, 1], ab[:, 2], a[:, 0], a[:, 1], a[:, 2], r[:, 0], r[:, 1] - r[:, 0], steep, 1 / flat)).astype(np.float32)[:, i]
    px, py = x + np.float32(.5) - ax, y + np.float32(.5) - ay
    t      = (px * abx + py * aby) * fl
    across = px * aby - py * abx                                             # distance to the axis
    thick  = np.sqrt(np.maximum((ra + dr * np.clip(t, 0, 1)) ** 2 - across * across * fl, 0))
    t      = np.clip(t + thick * st, 0, 1)
    rad    = ra + dr * t
    nx, ny = px - abx * t, py - aby * t
    up     = rad * rad - nx * nx - ny * ny
    ok     = np.flatnonzero(up > 0)
    up     = np.sqrt(up[ok])
    def normals(k): return np.stack((nx[ok[k]], ny[ok[k]], up[k])) / rad[ok[k]]
    return y[ok] * SIZE + x[ok], (az + abz * t)[ok] + up, i[ok], normals


def _balls(c, m):
    """The same for balls and eggs. m: matrix that makes the shape out of a round ball."""
    s = m @ m.transpose(0, 2, 1); q = np.linalg.inv(s).astype(np.float32)
    ex, ey = np.sqrt(s[:, 0, 0]), np.sqrt(s[:, 1, 1])
    i, x, y = _pixels(c[:, 0] - ex, c[:, 0] + ex, c[:, 1] - ey, c[:, 1] + ey)
    px, py = x + np.float32(.5) - c[i, 0], y + np.float32(.5) - c[i, 1]
    xx, xy, xz, yy, yz, zz = np.stack((q[:, 0, 0], q[:, 0, 1], q[:, 0, 2], q[:, 1, 1], q[:, 1, 2], q[:, 2, 2]))[:, i]
    b  = xz * px + yz * py
    d  = b * b - zz * (xx * px * px + 2 * xy * px * py + yy * py * py - 1)
    ok = np.flatnonzero(d > 0)
    z  = (np.sqrt(d[ok]) - b[ok]) / zz[ok]
    def normals(k):
        o = ok[k]; u, v, w = px[o], py[o], z[k]
        n = np.stack((xx[o] * u + xy[o] * v + xz[o] * w, xy[o] * u + yy[o] * v + yz[o] * w, xz[o] * u + yz[o] * v + zz[o] * w))
        return n / np.sqrt((n * n).sum(0))
    return y[ok] * SIZE + x[ok], c[i[ok], 2] + z, i[ok], normals


def render(groups):
    """groups = [(shapes, angle, bend)], bend moves points of the shapes. Gives an image array with colour and alpha."""
    ends, thick, spots, sizes, cm, bm = [], [], [], [], [], []
    for shapes, angle, bend in groups:
        view = _view(angle)
        k = [e for e in shapes if e[0] == "k"]; b = [e for e in shapes if e[0] == "b"]
        ends.append(bend(np.array([(e[1], e[2]) for e in k], np.float32).reshape(-1, 2, 3)) @ view.T)
        thick += [(e[3], e[4]) for e in k]; cm += [e[5] for e in k]
        spots.append(bend(np.array([e[1] for e in b], np.float32).reshape(-1, 3)) @ view.T)
        sizes.append(view[None] * np.array([e[2] for e in b], np.float32).reshape(-1, 1, 3)); bm += [e[3] for e in b]
    middle = np.array((SIZE / 2, FLOOR, 0), np.float32)
    cones  = _capsules(np.concatenate(ends) + middle, np.array(thick, np.float32))
    balls  = _balls(np.concatenate(spots) + middle, np.concatenate(sizes))
    pix, depth = np.concatenate((cones[0], balls[0])), np.concatenate((cones[1], balls[1])).astype(np.float32)

    front = np.full(SIZE * SIZE, -999., np.float32)                          # the closest shape wins
    np.maximum.at(front, pix, depth)
    win   = np.flatnonzero(depth == front[pix])
    split = np.searchsorted(win, len(cones[0]))
    k, b  = win[:split], win[split:] - len(cones[0])
    shape = np.concatenate((cones[2][k], balls[2][b] + len(cm)))
    pix, depth = pix[win], depth[win]
    height = (depth * SP - (pix // SIZE - FLOOR) * CP) / 120
    light  = LIGHT @ np.concatenate((cones[3](k), balls[3](b)), 1) + np.clip(height, 0, .12)
    colors = np.array([MAT[m] for m in cm + bm], np.uint8)
    rgb    = np.zeros((SIZE * SIZE, 3), np.uint8)
    rgb[pix] = colors[shape, (light > .12).astype(int) + (light > .52) + (light > .86)]
    far = np.where(front > -900, 200 - front, 999.).reshape(SIZE, SIZE)
    # Only the part with something in it gets its lines and outline
    rows, columns = pix // SIZE, pix % SIZE
    part = (slice(max(0, rows.min() - 1), rows.max() + 2), slice(max(0, columns.min() - 1), columns.max() + 2))
    out  = np.zeros((SIZE, SIZE, 4), np.uint8)
    out[part] = art_render.finish(rgb.reshape(SIZE, SIZE, 3)[part], far[part])
    return out


# ── Running ──────────────────────────────────────────────────────────────────

def stride(phase, pace, ahead, aside, held=()):
    """One moment of a run. phase 0..1: a step with each foot. pace 0: jog, 1: sprint.
    ahead, aside: the way he goes, compared to the way he looks. held: hands with something in them, 1 right, -1 left."""
    ground = .44 - .06 * pace                       # part of the time that a foot is on the ground
    length = 6.4 + 1.8 * pace
    wave   = math.cos(phase * math.tau)             # 1: right foot in front
    feet   = {}
    for s in (1, -1):
        t = (phase + (0 if s > 0 else .5)) % 1
        if t < ground:
            reach, lift = 1 - 2 * t / ground, 0
        else:                                       # heel up behind, then the knee swings through
            v = (t - ground) / (1 - ground)
            reach, lift = -math.cos(v * math.pi), (3.4 + 2 * pace) * math.sin(math.pi * v ** .7)
        feet[s] = (reach * length * ahead, s * (3.5 - .6 * pace) + reach * length * aside * .75, lift)
    middle = phase - ground / 2                     # deepest when a foot carries his weight
    swing  = wave * (1 if ahead > -.3 else -1)
    return dict(feet=feet, bob=-(1.1 + .5 * pace) * math.cos(middle * 2 * math.tau),
                side=(.7 - .3 * pace) * math.cos(middle * math.tau),
                twist=(.34 + .16 * pace) * swing, hips=1.5 * swing, swing=swing, pace=pace, held=held)


# ── Cape and scarf ───────────────────────────────────────────────────────────

class Cloth:
    """A net of points. The top row hangs on his shoulders, the others fall, trail and swing on."""
    GRAVITY, AIR = .06, .93

    def __init__(self, tops, lengths, rows, spread, back):
        """tops: where each strip hangs. spread: how wide the hem is compared to the top. back: how far
        behind his back it stays."""
        self.tops, self.rows, self.back = tops, rows, back
        self.drop  = np.array(lengths, np.float32)[None, :, None] / (rows - 1)
        self.reach = np.arange(rows)[:, None, None] * self.drop
        gap        = np.linalg.norm(np.diff(np.array(tops, np.float32), axis=0), axis=1)[None, :, None] if len(tops) > 1 else None
        self.gap   = gap * (1 + (spread - 1) * np.arange(rows)[:, None, None] / (rows - 1)) if gap is not None else None
        self.pos   = None
        self.tick  = 0

    def update(self, top, moved, angle, lift):
        """top: the fixed points now. moved: how far he went. All around his feet, but not turned with him."""
        self.tick += 1
        if self.pos is None or np.abs(moved).max() > 30:                     # new room: hang still
            self.pos = (top[None] - np.array((0, 0, 1)) * self.reach).astype(np.float32)
            self.old = self.pos.copy()
            return
        self.pos -= moved; self.old -= moved
        pos, speed = self.pos, np.clip((self.pos - self.old) * self.AIR, -4, 4)
        self.old = pos.copy()
        pos += speed
        t, r, c = self.tick, np.arange(self.rows)[:, None], np.arange(len(self.tops))
        pos[..., 2] -= self.GRAVITY
        pos[..., 0] += (.006 + .004 * math.sin(t * .021)) * (1 + np.sin(t * .11 - r * .9 + c * 1.1))      # a breath of wind
        ahead = np.array((math.cos(angle), math.sin(angle)), np.float32)
        for _ in range(3):
            if self.gap is not None:
                for k in (0, 1):
                    n = (len(self.tops) - k) // 2
                    self._pull(pos[:, k:k + 2 * n:2], pos[:, k + 1:k + 2 * n:2], self.gap[:, k::2][:, :n] * .7, self.gap[:, k::2][:, :n])
            for k in (0, 1):
                n = (self.rows - k) // 2
                self._pull(pos[k:k + 2 * n:2], pos[k + 1:k + 2 * n:2], self.drop * .6, self.drop)
            pos[0] = top
            d = pos - top; length = np.sqrt((d * d).sum(2, keepdims=True)) + 1e-6
            pos[:] = top + d * np.minimum(1, self.reach / length)            # never longer than it is
            inside = pos[..., 0] * ahead[0] + pos[..., 1] * ahead[1] - top[:, :2].mean(0) @ ahead + self.back * r
            pos[..., :2] -= np.maximum(0, inside)[..., None] * ahead
            pos[..., 2] = np.maximum(pos[..., 2], 1.4 - lift)

    @staticmethod
    def _pull(a, b, least, most):
        """Move pairs of points until their distance is between least and most."""
        d = b - a; length = np.sqrt(np.einsum("ijk,ijk->ij", d, d))[..., None] + 1e-6
        fix = d * (.5 - .5 * np.minimum(np.maximum(length, least), most) / length)
        a += fix; b -= fix

    def shapes(self, color, first, last):
        """Cones from point to point, first and last: how thick at the top and at the end."""
        n = self.rows - 1; pos = self.pos.tolist(); r = lambda i: first + (last - first) * i / n
        return [cone(pos[i][c], pos[i + 1][c], r(i), r(i + 1), color) for c in range(len(self.tops)) for i in range(n)]


def _cape(key):
    color, hem, spread = character.CAPES[key]
    ys = np.linspace(-5.2, 5.2, len(hem))
    return color, Cloth([(-2.8 - 1.5 * (1 - (y / 5.2) ** 2), y, 19.4) for y in ys], [19.4 - z for z in hem], 5, spread, .25)


# ── The stranger ─────────────────────────────────────────────────────────────

class Stranger:
    CYCLE = (66, 92)                    # pixels he covers in two steps: jog and sprint

    def __init__(self):
        self.outfit = {}
        self.tail   = Cloth([(-3.8, 1.8, 20), (-3.8, .4, 19.6)], [10.5, 8], 5, 1, -.15)
        self.cape   = None
        self.pose   = None              # what you see now, on its way to the pose it should be
        self.angle  = 0.0
        self.phase, self.pace = 0.0, 0.0
        self.lean, self.sway_speed = np.zeros(2), np.zeros(2)       # his body springs along with his speed
        self.place, self.tick, self.speed = None, None, np.zeros(2)
        self._spots = {}
        self.image  = None

    def wear(self, armor):
        new = {slot: key for slot, key in (armor or {}).items() if key}
        if new != self.outfit:
            if new.get("cloak") != self.outfit.get("cloak"):
                self.cape = _cape(new["cloak"]) if new.get("cloak") in character.CAPES else None
            self.outfit, self.image = new, None

    def push(self, x, y):
        """A blow, taken or given: the body jolts at once and swings back. Also visible while time stands still."""
        self.lean        = np.clip(self.lean + np.array((x, y)) * .6, -6, 6)
        self.sway_speed += np.array((x, y)) * .3
        self.image       = None

    def _target(self, anim, spot, gait):
        """Pose at a moment between two frames of an animation."""
        frames = character.ANIMS[anim]
        i = int(spot); t = spot - i
        a = character.Pose(**frames[i % len(frames)], gait=gait)
        if t > .01:
            a._blend(character.Pose(**frames[(i + 1) % len(frames) if anim == "idle" else min(i + 1, len(frames) - 1)], gait=gait), t)
        return a

    def update(self, tick, x, y, lift, anim, spot, fx, fy, exact=False, running=False, sprint=False, held=()):
        """Move along with the game, once per tick. spot: frame of the animation, may lie between two."""
        self.angle = math.atan2(fy, fx)
        first = self.place is None
        if not first and tick == self.tick:
            return                                                          # time stands still
        self.tick, self.image = tick, None
        place = np.array((x, y / SP, lift / CP)) / 2                        # in art pixels on the ground
        moved = np.zeros(3) if first else place - self.place
        self.place = place
        if np.abs(moved).max() > 30: moved[:] = 0
        step  = moved[:2] * (1, SP)
        self.speed += (step - self.speed) * .3
        # He leans into his speed, and swings back when he stops
        push = np.clip(self.speed * 1.3, -3, 3) if running else self.speed * .3
        self.sway_speed += (push - self.lean) * .10 - self.sway_speed * .24
        self.lean = np.clip(self.lean + self.sway_speed, -6, 6)
        gait = None
        self.pace += ((1.0 if sprint else 0.0) - self.pace) * .15
        if running:
            far = math.hypot(*step) * 2
            self.phase = (self.phase + min(far, 14) / (self.CYCLE[0] + (self.CYCLE[1] - self.CYCLE[0]) * self.pace)) % 1
            way = math.atan2(self.speed[1], self.speed[0]) - self.angle
            gait = stride(self.phase, self.pace, math.cos(way), math.sin(way), held)
        else:
            self.phase = .08                                                # the next run starts with a push off
        target = self._target(anim, spot, gait)
        if self.pose is None or exact: self.pose = target
        else:
            self.pose._blend(target, .6 if running else .38)
            self.pose.fall = target.fall
        self._hang(moved, lift)

    def _hang(self, moved, lift):
        for cloth in [self.cape[1]] if self.cape else [self.tail]:
            top = self._bent(np.array([self.pose.pt(*p) for p in cloth.tops], np.float32))
            c, s = math.cos(self.angle), math.sin(self.angle)
            top = np.stack([top[:, 0] * c - top[:, 1] * s, top[:, 0] * s + top[:, 1] * c, top[:, 2]], 1)
            cloth.update(top, moved.astype(np.float32), self.angle, lift / 2 / CP)

    def _bent(self, p):
        """Points of the body after leaning: the feet stay, the head goes furthest."""
        lx, ly = rotate(*self.lean, -self.angle)
        return p + (np.maximum(0, p[..., 2:] / 19) ** 1.4 * (lx, ly, -.02 * (lx * lx + ly * ly))).astype(np.float32)

    def shapes(self):
        p = self.pose
        q = [e for layer in character.layers_for(self.outfit) if p.fall >= .3 or layer not in character.LOOSE for e in character.LAYERS[layer](p)]
        if self.cape: q += character.clasps(p, self.outfit["cloak"])
        return p.fall_over(q)

    def picture(self):
        if self.image is None: self.image = self._draw()
        return self.image

    def _draw(self):
        groups = [(self.shapes(), self.angle, self._bent)]
        if self.pose.fall < .3:
            loose = self.cape[1].shapes(self.cape[0], 1.6, 1.8) if self.cape else self.tail.shapes("scarf", 1.6, 1)
            groups.append((loose, 0, lambda p: p))
        out = render(groups)
        img = pygame.image.frombuffer(out.tobytes(), (SIZE, SIZE), "RGBA").convert_alpha()
        return pygame.transform.scale(img, (SIZE * 2, SIZE * 2))

    def _on_screen(self, p):
        x, y = rotate(p[0], p[1], self.angle)
        return float(x) * 2, float(y * SP - p[2] * CP) * 2, float(y)

    def hand(self, side):
        """Where a hand is on screen, compared to his feet: (x, y, depth)."""
        return self._on_screen(self._bent(np.array(self.pose.hand[side])))

    def hand_at(self, anim, spot, side):
        """The same for any moment of an animation: the streak of a weapon uses it."""
        key = (anim, round(spot, 1), side)
        if key not in self._spots:
            self._spots[key] = self._target(anim, key[1], None).hand[side]
        return self._on_screen(self._bent(np.array(self._spots[key])))
