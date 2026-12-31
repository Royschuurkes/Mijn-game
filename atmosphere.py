# atmosphere.py - Light and mood of the forest: moonlight, shadows, mist, wind, leaves, fire and glowing eyes.
#
# All light goes into one small map (1 dot = 4 x 4 pixels) that the finished picture is multiplied with. So more
# light costs almost nothing. What stands still (tree shadows, moonlit spots) is painted once per room.
# Tuning: MOODS is the feeling of each kind of room, the rest of the numbers are at the top.
import math
import random

import pygame

import graphics
from constants import SCREEN_H, SCREEN_W, TILE

DOT = 4                                         # pixels per dot in the light map
W, H = SCREEN_W // DOT + 2, SCREEN_H // DOT + 2
MOON_CAST = (0.95, -0.56)                       # where a shadow falls, per unit of height
FIRE_REACH = 230                                # this close to a fire, shadows turn away from it

# night: colour of the dark | glow: extra light in moonlit spots | beams, mist, leaves: how much of it
MOODS = {
    "combat": dict(night=(138, 147, 190), glow=(52, 60, 50), beams=6, mist=4, leaves=12),
    "npc":    dict(night=(142, 149, 188), glow=(54, 60, 48), beams=6, mist=3, leaves=12),
    "rest":   dict(night=(144, 148, 182), glow=(56, 58, 44), beams=6, mist=2, leaves=9),
    "boss":   dict(night=(118, 131, 176), glow=(46, 60, 58), beams=4, mist=8, leaves=18),
}
PLAYER_LIGHT = (64, (104, 88, 34))
FIRE_LIGHT   = (74, (150, 62, 0))


def wind(tick, x):
    """How hard it blows here and now, about -0.4..1. Gusts roll through the forest from left to right."""
    t = tick * 0.011 - x * 0.0022
    return 0.3 + 0.35 * math.sin(t) + 0.35 * math.sin(t * 2.3 + 1.3)


def _soft(w, h, color, steps, power=1.4):
    """Oval of light in steps, brightest in the middle."""
    s = pygame.Surface((w, h))
    for i in range(steps):
        k = (i + 1) / steps
        r = pygame.Rect(0, 0, int(w * (1 - i / steps)), int(h * (1 - i / steps))); r.center = (w // 2, h // 2)
        pygame.draw.ellipse(s, [int(v * k ** power) for v in color], r)
    return s


class Atmosphere:
    """The mood of one room."""
    def __init__(self, room, map_w, map_h, trees, tick=0):
        self.mood    = MOODS.get(room["type"], MOODS["combat"])
        self.flashes = []                       # [x, y, frames left, frames in total, colour, radius]
        self.fires   = []
        rng = random.Random(map_w * 1000 + map_h * 10 + len(trees))        # a room looks the same when you return
        self.w, self.h = map_w * TILE, map_h * TILE
        self._paint(rng, trees)
        n = self.mood["beams"]
        self.beams = [((i + rng.random()) / n * self.w, rng.uniform(0.25, 0.95) * self.h, rng.uniform(0, 6), rng.choice((0, 1, 2)))
                      for i in range(n)]
        self.mist  = [(rng.random() * self.w, (i + rng.random()) / self.mood["mist"] * self.h, rng.uniform(0.12, 0.3), rng.randrange(3))
                      for i in range(self.mood["mist"])]
        self.dark  = pygame.Surface((W, H)).convert()
        self.big   = pygame.Surface((W * DOT, H * DOT)).convert()
        self.edge  = self._edge()
        self.beam_art = [self._beam(w, h) for w, h in ((13, 60), (19, 74), (9, 50))]
        self.pool     = [_soft(44, 26, [v * k // 3 for v in (72, 78, 62)], 5).convert() for k in (1, 2, 3)]     # where a beam lands
        self.warmth   = _soft(108, 84, (74, 27, 3), 9, 1.8)                  # air that glows around a fire
        self.warmth   = pygame.transform.scale_by(self.warmth, DOT).convert()
        self.mist_art = [self._mist(rng) for _ in range(3)]
        for tx, ty, size in trees:                                          # bend every kind of tree now, not during a fight
            for k in range(-1, 3): graphics.draw_tree(self.dark, tx, ty, size, 99999, 99999, k / 2.4)
        self.glow  = {c: _soft(18, 18, c, 5).convert() for c in ((84, 58, 16), (90, 26, 14))}

    # ── Painted once ──────────────────────────────────────────────────────────
    def _paint(self, rng, trees):
        """The light that stands still: moonlit clearings and the shadows of the trees."""
        w, h = self.w // DOT, self.h // DOT
        self.still = pygame.Surface((w, h)).convert()
        self.still.fill(self.mood["night"])
        for _ in range(max(4, w * h // 9000)):
            size = rng.randint(50, 110)
            spot = _soft(size, int(size * 0.7), [int(v * rng.uniform(0.5, 1)) for v in self.mood["glow"]], 6)
            self.still.blit(spot, (rng.randrange(w) - size // 2, rng.randrange(h) - size // 3), special_flags=pygame.BLEND_RGB_ADD)
        shade = pygame.Surface((w, h)); shade.fill((255, 255, 255))
        for soft, color in ((3, (214, 218, 228)), (0, (158, 166, 192))):    # a pale rim and a dark heart
            for tx, ty, size in trees:
                x, y = (tx + size / 2) * TILE / DOT, ((ty + size) * TILE - 6) / DOT
                tall, r = 11 * size, 7 * size + soft
                dx, dy  = MOON_CAST[0] * tall, MOON_CAST[1] * tall
                pygame.draw.line(shade, color, (x, y), (x + dx, y + dy), 2 + 2 * size + soft)
                for a, b, k in ((0.8, 0.1, 0.8), (1.25, -0.2, 1), (1.6, 0.2, 0.75)):      # the crown, a bit ragged
                    c = pygame.Rect(0, 0, int(r * 2 * k), int(r * 1.3 * k)); c.center = (x + dx * a + b * r * 0.4, y + dy * a + b * r)
                    pygame.draw.ellipse(shade, color, c)
        self.still.blit(shade, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    @staticmethod
    def _edge():
        """The corners of the picture are darker."""
        s = pygame.Surface((W, H)).convert()
        s.fill((168, 172, 190))
        for i in range(9):
            r = pygame.Rect(0, 0, int(W * (1.36 - i * 0.06)), int(H * (1.36 - i * 0.06))); r.center = (W // 2, H // 2)
            v = 178 + i * 77 // 8
            pygame.draw.ellipse(s, (v, v, min(255, v + 8)), r)
        return s

    @staticmethod
    def _beam(w, h):
        """A shaft of moonlight in the air, in three strengths. It comes in slanting from the left."""
        out, lean = [], int(h * 0.5)
        for power in (1, 2, 3):
            s = pygame.Surface((w + lean, h))
            for half, k in ((w / 2, 0.4), (w / 3, 0.7), (w / 6, 1.0)):
                color = [int(v * k * power / 3) for v in (30, 38, 48)]
                pygame.draw.polygon(s, color, [(w / 2 - half, 0), (w / 2 + half, 0), (lean + w / 2 + half, h), (lean + w / 2 - half, h)])
            for y in range(h):                                              # fades in above and out below
                k = min(1.0, y / 30, (h - y) / 10)
                if k < 1: s.fill([int(255 * k)] * 3, (0, y, w + lean, 1), special_flags=pygame.BLEND_RGB_MULT)
            out.append(pygame.transform.scale_by(s, DOT).convert())
        return out

    @staticmethod
    def _mist(rng):
        s = pygame.Surface((110, 34))
        for color in ((5, 7, 9), (5, 7, 9), (4, 6, 8)):
            layer = pygame.Surface(s.get_size())
            for _ in range(7):
                w, h = rng.randint(24, 62), rng.randint(6, 13)
                pygame.draw.ellipse(layer, color, (rng.randint(2, 108 - w), rng.randint(2, 31 - h), w, h))
            s.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        return pygame.transform.scale_by(s, DOT).convert()

    # ── Light that comes and goes ─────────────────────────────────────────────
    def flash(self, x, y, color, radius=40, frames=8):
        """A short burst of light, for blows that count."""
        self.flashes.append([x, y, frames, frames, color, radius])

    def cast(self, x, y):
        """Where the shadow of somebody at this spot falls, per unit of height."""
        dx, dy = MOON_CAST
        for fx, fy in self.fires:
            ax, ay = x - fx, y - fy
            far    = math.hypot(ax, ay)
            if 1 < far < FIRE_REACH:
                k, long = min(1.0, (1 - far / FIRE_REACH) * 1.8), 0.35 + far / 320
                dx += (ax / far * long - dx) * k; dy += (ay / far * long * 0.74 - dy) * k
        return dx, dy

    @staticmethod
    def _power(tick, phase):
        """How strong a moonbeam is, 0..3: a cloud passes, it fades and returns."""
        return int((math.sin(tick * 0.008 + phase) * 0.5 + 0.62) * 3.2) if math.sin(tick * 0.008 + phase) > -0.9 else 0

    # ── Every frame ───────────────────────────────────────────────────────────
    def draw_light(self, surface, cam_x, cam_y, tick, player, eyes=(), lights=()):
        """Night over the whole picture, with everything that gives light."""
        dark = self.dark
        cx, cy = cam_x // DOT, cam_y // DOT                                  # the map stays put in the world
        def add(img, x, y): dark.blit(img, (int(x) - cx - img.get_width() // 2, int(y) - cy - img.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)
        dark.fill(self.mood["night"])
        dark.blit(self.still, (-cx, -cy))
        for x, y, phase, kind in self.beams:
            power = self._power(tick, phase)
            if power: add(self.pool[power - 1], x / DOT, y / DOT)
        dark.blit(self.edge, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        r, color = PLAYER_LIGHT
        add(graphics.light_disc(r, color), player.x / DOT, player.y / DOT)
        for i, (x, y) in enumerate(self.fires):
            t = tick + i * 50
            r = FIRE_LIGHT[0] + int(2.5 * math.sin(t * 0.13) + 1.8 * math.sin(t * 0.31) + 1.5 * math.sin(t * 0.77))
            add(graphics.light_disc(r, FIRE_LIGHT[1]), x / DOT, y / DOT)
            add(graphics.light_disc(r // 3, (80, 44, 14)), x / DOT, y / DOT)
        for x, y, r, color in lights:                                       # magic, in the air or in his hand
            add(graphics.light_disc(r, color), x / DOT, y / DOT)
        for f in self.flashes:
            k = f[2] / f[3]
            add(graphics.light_disc(max(4, int(f[5] * (0.6 + 0.4 * k)) // DOT * DOT), tuple(int(v * k) // 16 * 16 for v in f[4])), f[0] / DOT, f[1] / DOT)
            f[2] -= 1
        self.flashes = [f for f in self.flashes if f[2] > 0]

        shining = [(x, y, c) for x, y, c in eyes for x, y in [self._visible(surface, x, y, c)] if x is not None]
        pygame.transform.scale(dark, self.big.get_size(), self.big)
        surface.blit(self.big, (-(cam_x % DOT), -(cam_y % DOT)), special_flags=pygame.BLEND_RGB_MULT)
        for x, y, color in shining:                                         # eyes do not get darker at night
            glow = self.glow[(84, 58, 16) if color[2] == 70 and color[1] > 150 else (90, 26, 14)]
            surface.blit(glow, (x - 9, y - 9), special_flags=pygame.BLEND_RGB_ADD)
            surface.fill(color, (x // 2 * 2, y // 2 * 2, 2, 2))

    @staticmethod
    def _visible(surface, x, y, color):
        """Look whether an eye is really on screen here, and not behind something."""
        x, y = int(x), int(y)
        if 8 < x < SCREEN_W - 8 and 8 < y < SCREEN_H - 8:
            for ox, oy in ((0, 0), (0, -2), (0, 2), (-2, 0), (2, 0), (-2, -2), (2, -2), (0, 4), (0, -4)):
                if surface.get_at((x + ox, y + oy))[:3] == color: return x + ox, y + oy
        return None, None

    def draw_air(self, surface, cam_x, cam_y, tick, player):
        """What floats in front of everything: mist, leaves and fireflies."""
        for x, y, speed, kind in self.mist:
            img  = self.mist_art[kind]
            wide = self.w + 500
            sx   = (x + tick * speed) % wide - 470 - cam_x
            sy   = y - 60 + math.sin(tick * 0.006 + x) * 14 - cam_y
            if -450 < sx < SCREEN_W and -140 < sy < SCREEN_H:
                surface.blit(img, (int(sx) // 2 * 2, int(sy) // 2 * 2), special_flags=pygame.BLEND_RGB_ADD)
        for x, y, phase, kind in self.beams:
            power = self._power(tick, phase)
            if power:
                img = self.beam_art[kind][power - 1]
                w, h = img.get_size(); sx, sy = int(x - cam_x) - w + 30, int(y - cam_y) - h + 24
                n    = h // 8                                               # it is slanted: in slices there is less empty air to draw
                for i in range(0, h, n):
                    left = i // 2
                    surface.blit(img, (sx + left, sy + i), (left, i, w - h // 2 + n // 2 + DOT, n), special_flags=pygame.BLEND_RGB_ADD)
        for x, y in self.fires:
            surface.blit(self.warmth, (int(x - cam_x) - self.warmth.get_width() // 2, int(y - cam_y) - self.warmth.get_height() // 2 - 10), special_flags=pygame.BLEND_RGB_ADD)
        self._leaves(surface, cam_x, cam_y, tick)
        self._fireflies(surface, cam_x, cam_y, tick, player)

    def _leaves(self, surface, cam_x, cam_y, tick):
        """They whirl down on the wind, lie still for a moment and are gone."""
        for i in range(self.mood["leaves"]):
            life  = 420 + i * 37 % 160
            t     = tick + i * 173
            turn  = t // life                                               # every fall starts somewhere else
            t    %= life
            fall  = min(1.0, t / (life * 0.8))
            x     = (i * 397 + turn * 611) % (SCREEN_W + 200) + fall * 190 + math.sin(t * 0.05 + i) * 16 * (1 - fall)
            y     = (i * 251 + turn * 433) % SCREEN_H - 170 + fall * 230
            x, y  = (x - cam_x) % (SCREEN_W + 200) - 100, (y - cam_y) % (SCREEN_H + 100) - 50
            color = ((142, 80, 50), (112, 62, 46), (128, 104, 56))[i % 3]
            wide  = 4 if fall == 1 or math.sin(t * 0.13 + i) > -0.2 else 2   # turns on its side now and then
            surface.fill(color, (int(x) // 2 * 2, int(y) // 2 * 2, wide, 2 if wide == 4 else 4))

    def _fireflies(self, surface, cam_x, cam_y, tick, player):
        """Little lights that make way when you come near."""
        for i in range(26):
            t    = tick * 0.006 + i * 2.4
            glow = math.sin(t * 5 + i)
            if glow <= 0: continue
            x, y = i * 397 % self.w + math.sin(t * 1.7) * 40, i * 211 % self.h + math.cos(t * 1.3) * 30
            ax, ay = x - player.x, y - player.y
            far    = math.hypot(ax, ay) or 1
            if far < 90:
                x += ax / far * (90 - far) * 0.8; y += ay / far * (90 - far) * 0.8
            x, y = int(x - cam_x) // 2 * 2, int(y - cam_y) // 2 * 2
            if glow > 0.5: surface.blit(graphics.light_disc(7, (38, 44, 12)), (x - 6, y - 6), special_flags=pygame.BLEND_RGB_ADD)
            surface.fill((226, 240, 140), (x, y, 2, 2))


# ── Campfire ─────────────────────────────────────────────────────────────────

def draw_fire(surface, sx, sy, tick, small=False):
    """Logs, tongues of flame that never repeat, and sparks that rise. small: only embers."""
    def box(color, x, y, w, h): surface.fill(color, (sx + x * 2, sy + y * 2, w * 2, h * 2))
    for x, y in ((-8, 1), (-7, 3), (-3, 4), (2, 4), (6, 3), (7, 1)):        # stones
        box((40, 44, 54), x - 1, y, 3, 2); box((92, 98, 108), x - 1, y - 1, 2, 1)
    for x in range(-5, 6):                                                  # two crossed logs
        box((58, 36, 30), x, 2 - x // 4, 1, 2); box((92, 58, 40), x, 1 + x // 4, 1, 1)
    glow = 0.5 + 0.5 * math.sin(tick * 0.08)
    for x in (-3, 0, 2): box((int(190 + 60 * glow), int(70 + 40 * glow), 24), x, 1, 2, 1)
    if small: return
    lean = wind(tick, sx) * 2.2
    for color, size, wide in (((198, 62, 28), 1.0, 5), ((244, 136, 40), 0.72, 3.4), ((255, 226, 130), 0.42, 2)):
        for x in range(-int(wide), int(wide) + 1):
            dance = math.sin(tick * 0.21 + x * 1.7) + math.sin(tick * 0.37 - x * 0.9)
            tall  = int((1 - (x / (wide + 0.6)) ** 2) * 13 * size + dance * 1.6 * size)
            for y in range(max(1, tall)):
                box(color, x + int(lean * (y / 13) ** 1.5), 1 - y, 1, 1)
    for i in range(7):                                                      # sparks
        t = (tick * (1 + i % 3 * 0.25) + i * 31) % 90 / 90
        x = math.sin(i * 2.1 + t * 5) * 5 + lean * t * 9
        if t < 0.85: box((255, 190, 90) if t < 0.5 else (214, 92, 40), int(x), int(-8 - t * 32), 1, 1)
