# cloth.py - Cape and scarf that really move (new art style).
# The cloth is a small net of points. Every frame each point keeps some of its speed, falls, catches
# wind and is pulled back to its neighbours. The top row hangs on the shoulders, the rest follows.
# Units and axes as in soft_render.py: x right, y towards the camera, z up, around the player's feet.
import math

import numpy as np
import pygame

from soft_render import CP, DENSITY, KEY, SP, stretch

GRAVITY = 0.055
AIR     = 0.94          # speed kept per frame, lower = trails higher behind you
SIZE    = 200           # drawing area in pixels
MIDDLE  = (100, 130)    # the player's feet in it

COLORS = {              # from deep shadow to light
    "travel_cloak": [(40, 18, 30), (80, 28, 38), (124, 44, 46), (170, 74, 62)],
    "shadow_cloak": [(20, 16, 34), (38, 30, 58), (62, 48, 90), (98, 78, 130)],
    "scarf":        [(70, 20, 32), (122, 32, 40), (170, 50, 48), (208, 86, 68)],
    "gold":         [(84, 50, 38), (142, 94, 50), (196, 148, 78), (238, 208, 134)],
}


def _spline(points, samples):
    """Matrix that turns points into a smooth curve through them, and one for its slope."""
    m, slope = np.zeros((samples, points), np.float32), np.zeros((samples, points), np.float32)
    for i, u in enumerate(np.linspace(0, points - 1, samples)):
        k = min(int(u), points - 2); t = u - k
        w  = (-.5 * t + t * t - .5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, .5 * t + 2 * t * t - 1.5 * t ** 3, .5 * (t ** 3 - t * t))
        dw = (-.5 + 2 * t - 1.5 * t * t, -5 * t + 4.5 * t * t, .5 + 4 * t - 4.5 * t * t, 1.5 * t * t - t)
        for j in range(4):
            n = max(0, min(points - 1, k - 1 + j))
            m[i, n] += w[j]; slope[i, n] += dw[j]
    return m, slope


class Cloth:
    def __init__(self, kind):
        self.kind = kind
        self.cape = kind != "scarf"
        self.rows, self.cols = (9, 7) if self.cape else (8, 2)      # the scarf has two tails
        self.drop  = 2.75 if self.cape else 1.75                    # length of one row
        down, along = (96, 72) if self.cape else (60, 11)
        self.down, self.across = _spline(self.rows, down), _spline(self.cols if self.cape else 3, along)
        self.reach = (np.arange(self.rows) * self.drop)[:, None, None].astype(np.float32)
        self.pos = self.old = None
        self.place = None               # where the player was
        self.tick  = 0

    # ── Movement ─────────────────────────────────────────────────────────────
    def _anchors(self, pose, angle):
        """The points that are fixed to the shoulders (cape) or the knot (scarf)."""
        if self.cape:
            spots = [(-3.4 - 1.2 * (1 - y * y), y * 4.7, 19.2) for y in np.linspace(-1, 1, self.cols)]
        else:
            spots = [(-4.1, 1.9, 19.4), (-4.1, .3, 19.2)]
        p = np.array([stretch(pose.pt(*s)) for s in spots], np.float32)
        c, s = math.cos(angle), math.sin(angle)
        return np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c, p[:, 2]], 1)

    def update(self, x, y, lift, pose, angle):
        """x, y, lift: place of the player in units. angle: where he looks."""
        self.tick += 1
        top, now = self._anchors(pose, angle), np.array((x, y, lift), np.float32)
        ahead = np.array((math.cos(angle), math.sin(angle)), np.float32)
        if self.place is None or np.abs(now - self.place).max() > 30:       # new room: hang still
            self.pos = np.stack([top - (0, 0, self.drop * r) for r in range(self.rows)]).astype(np.float32)
            self.old = self.pos.copy()
            self.place = now
        moved = now - self.place; self.place = now
        self.pos -= moved; self.old -= moved                                # the world stands still, he moves
        pos   = self.pos
        speed = np.clip((pos - self.old) * AIR, -4, 4)
        self.old = pos.copy()
        pos += speed
        pos[..., 2] -= GRAVITY
        t    = self.tick
        gust = .003 + .003 * math.sin(t * .021) + .002 * math.sin(t * .057)
        wave = np.sin(t * .11 - np.arange(self.rows)[:, None] * .9 + np.arange(self.cols) * 1.1)
        pos[..., 0] += gust * (1 + wave) * (1 if self.cape else 2.5)
        pos[..., 1] += .004 * wave
        for _ in range(3):
            if self.cape: self._keep_width(pos)
            for start in (0, 1):                                            # rows pull on each other
                n = (self.rows - start) // 2
                self._pull(pos[start:start + 2 * n:2], pos[start + 1:start + 2 * n:2], self.drop * .6, self.drop)
            pos[0] = top
            d = pos - top; n = np.sqrt((d * d).sum(2, keepdims=True)) + 1e-6
            pos[:] = top + d * np.minimum(1, self.reach / n)                # never longer than it is
            behind = pos[..., 0] * ahead[0] + pos[..., 1] * ahead[1] - top[:, :2].mean(0) @ ahead
            if self.cape: over = np.maximum(0, behind - .3)                 # stays outside his back
            else:         over = np.maximum(0, behind + .2 * np.arange(self.rows)[:, None])
            pos[..., :2] -= over[..., None] * ahead
            pos[..., 2] = np.maximum(pos[..., 2], .6 - lift)
        pos[0] = top

    def _keep_width(self, pos):
        rest = (9.4 + 5.6 * np.arange(self.rows) / (self.rows - 1)) / (self.cols - 1)
        for start in (0, 1):
            a, b = pos[1:, start:-1:2], pos[1:, start + 1::2]
            n = min(a.shape[1], b.shape[1])
            self._pull(a[:, :n], b[:, :n], rest[1:, None, None] * .72, rest[1:, None, None])

    @staticmethod
    def _pull(a, b, least, most):
        """Move two rows of points so that their distance is between least and most."""
        d = b - a; length = np.sqrt((d * d).sum(2, keepdims=True)) + 1e-6
        fix = d * (1 - np.clip(length, least, most) / length) * .5
        a += fix; b -= fix

    # ── Picture ──────────────────────────────────────────────────────────────
    def _sheets(self):
        """The net(s) to draw, as (points, colour depth)."""
        if self.cape:
            r, c = np.arange(self.rows)[:, None] / (self.rows - 1), np.arange(self.cols)
            out  = self.pos.copy()                                          # folds, deeper towards the hem
            d    = self.pos[:, -1] - self.pos[:, 0]; n = np.sqrt((d * d).sum(1, keepdims=True)) + 1e-6
            side = np.stack([-d[:, 1], d[:, 0], d[:, 2] * 0], 1) / n
            out += side[:, None] * (np.sin(c * 2.5 + self.tick * .03) * (r * 1.0))[..., None]
            return [out]
        sheets = []
        for k in range(self.cols):
            line = self.pos[:, k]; i = np.arange(self.rows)
            along = np.gradient(line, axis=0); along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-6
            twist = np.sin(i * .8 + k * 2 - self.tick * .07) * .7
            wide  = np.stack([np.sin(twist) * .8, np.cos(twist) * .45, np.full(self.rows, .9)], 1)
            wide -= along * (wide * along).sum(1, keepdims=True)
            wide /= np.linalg.norm(wide, axis=1, keepdims=True) + 1e-6
            w = (1.5 + .25 * i / self.rows)[:, None]
            sheets.append(np.stack([line - wide * w, line, line + wide * w], 1).astype(np.float32))
        return sheets

    def image(self):
        """(picture, x, y): x, y is the spot of the player's feet in it."""
        rgb, solid = np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE), bool)
        for net in self._sheets():
            self._paint(net, rgb, solid)
        rim = np.zeros_like(solid)
        rim[1:] |= solid[:-1]; rim[:-1] |= solid[1:]; rim[:, 1:] |= solid[:, :-1]; rim[:, :-1] |= solid[:, 1:]
        rim &= ~solid
        filled = solid | rim
        ys, xs = np.flatnonzero(filled.any(1)), np.flatnonzero(filled.any(0))
        y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1               # only the part with cloth
        out = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        out[..., :3] = rgb[y0:y1, x0:x1]; out[rim[y0:y1, x0:x1], :3] = (26, 16, 28); out[filled[y0:y1, x0:x1], 3] = 255
        return pygame.image.frombuffer(out.tobytes(), (x1 - x0, y1 - y0), "RGBA"), MIDDLE[0] - int(x0), MIDDLE[1] - int(y0)

    def _paint(self, net, rgb, solid):
        (down, dslope), (across, aslope) = self.down, self.across
        q = net.astype(np.float32).transpose(2, 0, 1)                       # x, y and z apart
        p, a, b = down @ q @ across.T, dslope @ q @ across.T, down @ q @ aslope.T
        n = np.stack([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])
        n /= np.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) + 1e-6
        seen = n[1] * CP + n[2] * SP                                        # does this side face the camera?
        dot  = n[0] * float(KEY[0]) + n[1] * float(KEY[1]) + n[2] * float(KEY[2])
        light = np.clip(np.copysign(dot, dot * seen) * .62 + .38, 0, 1) * .85 + .10 + np.clip(p[2] / 150, 0, .15)
        if self.cape: light -= (seen < 0) * np.float32(.22)                 # the inside is darker
        tone  = np.round(np.clip((light - .12) / .8, 0, 1) * 6).astype(int)
        shades = _palette(self.kind)[tone]
        if self.cape:                                                       # golden hem
            a, b = int(len(down) * .93), int(len(down) * .965)
            shades[a:b] = _palette("gold")[tone[a:b]]
        x = np.round(p[0] * DENSITY + MIDDLE[0]).astype(int)
        y = np.round((p[1] * SP - p[2] * CP) * DENSITY + MIDDLE[1]).astype(int)
        near = p[1] * CP + p[2] * SP                              # paint the far side first
        if near[0].mean() > near[-1].mean():      x, y, shades = x[::-1], y[::-1], shades[::-1]
        if near[:, 0].mean() > near[:, -1].mean(): x, y, shades = x[:, ::-1], y[:, ::-1], shades[:, ::-1]
        ok = (x > 0) & (x < SIZE - 2) & (y > 0) & (y < SIZE - 1)
        x, y, shades = x[ok], y[ok], shades[ok]
        rgb[y, x + 1] = shades; rgb[y, x] = shades                          # two wide, so no holes
        solid[y, x + 1] = solid[y, x] = True


_palettes = {}
def _palette(kind):
    if kind not in _palettes:
        c = np.array(COLORS[kind], np.float32)
        _palettes[kind] = np.stack([np.interp(np.linspace(0, 3, 7), range(4), c[:, j]) for j in range(3)], 1).astype(np.float32)
    return _palettes[kind]
