# shots.py - Everything the player shoots or casts: arrows, bolts, sparks, fire and arrow rain.
# The numbers are in weapons.py ("shot" and "zone"). Enemy arrows are the class Arrow in entities.py.
import math
import random

import pygame

import graphics
import sound
from constants import SCREEN_H, SCREEN_W, TILE
from effects import Particle
from weapons import MARK_TIME

HEIGHT = 8                      # a shot is drawn this far above the spot it is at: the height of your hands
SIGHT  = 330                    # how far a homing spark looks for somebody
ARCANE = ((70, 46, 150), (142, 108, 240), (222, 208, 255))      # wand: dark, middle, bright
WITCH  = ((14, 84, 92), (52, 190, 168), (208, 255, 232))        # staff
GLOW   = {"spark": (10, (74, 54, 132)), "star": (15, (92, 68, 156)), "lance": (15, (92, 68, 156)), "orb": (17, (30, 128, 112))}


def angle_to(a, b):
    return (b - a + 180) % 360 - 180


class Shot:
    """One thing in the air. Damage and force are fixed at the moment it leaves."""
    def __init__(self, x, y, angle, spec, move, damage, power, heavy=False, gold=False):
        self.x, self.y, self.angle, self.spec, self.move = x, y, angle, spec, move
        self.damage, self.power, self.heavy, self.gold = damage, power, heavy, gold     # power: (impact, stance)
        self.kind   = spec["kind"]
        self.speed  = spec["speed"]
        self.left   = spec["range"]
        self.radius = spec.get("radius", 6)
        self.pierce = 99 if gold else spec.get("pierce", 0)
        self.homing = spec.get("homing", 0)
        self.mark   = spec.get("mark", False)
        self.blast  = spec.get("blast", 0)
        self.seen   = set()             # who it has hit already
        self.prey   = None
        self.tail   = []
        self.tick   = 0
        self.end    = None              # "wall", "hit" or "spent"

    @property
    def way(self): return math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))

    def _seek(self, targets):
        """Bend towards somebody: whoever is close and more or less ahead."""
        if self.tick < self.spec.get("wait", 0):
            return
        def turn(v): return abs(angle_to(self.angle, math.degrees(math.atan2(v.y - self.y, v.x - self.x))))
        def far(v):  return math.hypot(v.x - self.x, v.y - self.y)
        if not self.prey or self.prey.hp <= 0 or self.prey not in targets:
            wide = 170 if self.spec.get("wait") else 75
            near = [v for v in targets if far(v) < SIGHT and turn(v) < wide]
            self.prey = min(near, key=lambda v: far(v) + turn(v) * 2, default=None)
        if self.prey:
            off = angle_to(self.angle, math.degrees(math.atan2(self.prey.y - self.y, self.prey.x - self.x)))
            self.angle += max(-self.homing, min(self.homing, off))

    def update(self, is_blocked, targets):
        """One frame further. Returns whom it touches now."""
        self.tick += 1
        self.tail  = self.tail[-6:] + [(self.x, self.y)]
        if self.homing:
            self._seek(targets)
        dx, dy = self.way
        hits, steps = [], max(1, math.ceil(self.speed / 8))
        for _ in range(steps):                      # in small steps, so nothing is skipped
            far = min(self.speed / steps, self.left)
            self.x += dx * far; self.y += dy * far; self.left -= far
            if is_blocked(int(self.x // TILE), int(self.y // TILE)):
                self.end = "wall"
                break
            for v in targets:
                if v.hp > 0 and v.id not in self.seen and math.hypot(v.x - self.x, v.y - self.y) < v.radius + self.radius:
                    self.seen.add(v.id)
                    hits.append(v)
                    self.pierce -= 1
                    if self.pierce < 0:
                        self.end = "hit"
                        return hits
            if self.left <= 0:
                self.end = "spent"
                break
        return hits

    def draw(self, surface, cam_x, cam_y):
        x, y = self.x - cam_x, self.y - cam_y - HEIGHT
        if not (-60 < x < SCREEN_W + 60 and -60 < y < SCREEN_H + 60):
            return
        dx, dy = self.way
        if self.kind in ("arrow", "bolt"):
            long = min(self.tick, 3) * self.speed * (1.1 if self.gold else 0.7)
            color = (214, 176, 92) if self.gold else (98, 112, 138)
            ax, ay = x - dx * 24, y - dy * 24
            pygame.draw.polygon(surface, color, [(ax - dy * 2, ay + dx * 2), (ax + dy * 2, ay - dx * 2), (ax - dx * long, ay - dy * long)])
            image = arrow_image(self.kind, self.angle, self.gold)
            surface.blit(image, (x - image.get_width() // 2, y - image.get_height() // 2))
        elif self.kind == "lance":
            long = min(self.tick, 4) * self.speed * 0.8
            for half, color in zip((7, 5, 2), ARCANE):
                pygame.draw.polygon(surface, color, [(x + dx * half * 3, y + dy * half * 3), (x - dy * half, y + dx * half),
                                                     (x - dx * long, y - dy * long), (x + dy * half, y - dx * half)])
        else:
            colors, big = (WITCH, self.radius) if self.kind == "orb" else (ARCANE, 7 if self.kind == "star" else 4)
            n = len(self.tail)
            for i, (tx, ty) in enumerate(self.tail):            # a tail that thins out
                r = int(big * (i + 1) / (n + 1)) // 2 * 2
                if r: _dot(surface, tx - cam_x, ty - cam_y - HEIGHT, r, colors[0 if i < n - 3 else 1])
            wave = math.sin(self.tick * 0.9) * 1.5
            _dot(surface, x, y, big + 2 + wave, colors[1])
            _dot(surface, x - dx * 2, y - dy * 2, big * 0.6, colors[2])


def _dot(surface, x, y, r, color):
    """Round spot in the chunky pixels of the game."""
    x, y, r = int(x) // 2 * 2, int(y) // 2 * 2, max(2, int(r) // 2 * 2)
    surface.fill(color, (x - r, y - r // 2, r * 2, r // 2 * 2 or 2))
    surface.fill(color, (x - r // 2, y - r, r // 2 * 2 or 2, r * 2))
    if r > 4: surface.fill(color, (x - r * 3 // 4, y - r * 3 // 4, r * 3 // 2, r * 3 // 2))


_images = {}

def arrow_image(kind, angle, gold=False, stuck=False):
    """Arrow or bolt, its point in the middle of the picture. stuck: the point is inside something."""
    key = (kind, round(angle / 5) % 72, gold, stuck)
    if key not in _images:
        a, bolt = math.radians(key[1] * 5), kind == "bolt"
        dx, dy  = math.cos(a), math.sin(a)
        s = pygame.Surface((32, 32), pygame.SRCALPHA)
        long = 9 if bolt else 13
        def at(back, side=0): return round(16 - dx * back - dy * side), round(16 - dy * back + dx * side)
        first = 3 if stuck else 0
        pygame.draw.line(s, graphics.OUTLINE, at(first), at(long + 1), 5 if bolt else 3)
        pygame.draw.line(s, (255, 226, 130) if gold else (142, 98, 60), at(first + 1), at(long), 2 if bolt else 1)
        for side in (-1, 1):
            pygame.draw.line(s, (255, 244, 190) if gold else (150, 52, 48) if bolt else (226, 218, 196), at(long - 3), at(long + 1, side * 2))
        if not stuck:
            pygame.draw.line(s, (255, 252, 226) if gold else (214, 226, 240), at(0), at(3 if bolt else 2), 2 if bolt else 1)
        _images[key] = pygame.transform.scale(s, (64, 64)).convert_alpha()
    return _images[key]


class Zone:
    """A spot on the ground where something is about to happen: fire that bursts out, or a rain of arrows."""
    def __init__(self, x, y, spec, radius, move, damage, power, heavy=False):
        self.x, self.y, self.spec, self.radius, self.move = x, y, spec, radius, move
        self.damage, self.power, self.heavy = damage, power, heavy
        self.kind  = spec["kind"]
        self.wait  = spec["delay"]
        self.times = spec.get("times", 1)
        self.tick  = 0
        self.falling = []               # arrows on their way down: [x, y, frames left]

    def update(self):
        """True at every moment that it hits."""
        self.tick += 1
        self.wait -= 1
        if self.kind == "rain":
            if self.times and self.wait < 12 and self.tick % 2 == 0:
                a, r = random.uniform(0, math.tau), self.radius * math.sqrt(random.random())
                self.falling += [[self.x + math.cos(a + k) * r, self.y + math.sin(a + k) * r * 0.95, 12] for k in (0, 2.4)]
            for f in self.falling: f[2] -= 1
        if self.wait <= 0 and self.times:
            self.times -= 1
            self.wait   = self.spec.get("every", 0)
            return True
        return False

    @property
    def done(self): return not self.times and not self.falling

    def landed(self):
        """Arrows that reach the ground right now."""
        down, self.falling = [f for f in self.falling if f[2] <= 0], [f for f in self.falling if f[2] > 0]
        return down

    def draw_ground(self, surface, cam_x, cam_y):
        if self.times:
            ring(surface, self.x - cam_x, self.y - cam_y + graphics.FEET, self.radius,
                 (150, 176, 214) if self.kind == "rain" else WITCH[1], self.tick)

    def draw(self, surface, cam_x, cam_y):
        for x, y, left in self.falling:
            image = arrow_image("arrow", 78)
            surface.blit(image, (x - cam_x - 32 - left * 5, y - cam_y - 32 + graphics.FEET - left * 24))


def ring(surface, x, y, r, color, tick):
    """Dashed circle that turns: yours, so it never looks like a warning."""
    n = max(10, int(r / 5))
    for i in range(n):
        a = i * math.tau / n + tick * 0.02
        px, py = int(x + math.cos(a) * r) // 2 * 2, int(y + math.sin(a) * r) // 2 * 2
        surface.fill(graphics.OUTLINE, (px - 2, py, 6, 4))
        surface.fill(color, (px - 2, py - 2, 6, 4))


class Fire:
    """Cold witchfire that bursts out of the ground: a flash, and then tongues that die down."""
    LIFE = 26

    def __init__(self, x, y, r, colors=WITCH):
        self.x, self.y, self.r, self.colors, self.tick = x, y, r, colors, 0
        self.tongues = []
        for _ in range(int(r * 0.34)):
            a, d = random.uniform(0, math.tau), math.sqrt(random.random())
            self.tongues.append((math.cos(a) * d * r, math.sin(a) * d * r, random.uniform(0.7, 1.4) * (1.25 - d * 0.6), random.randrange(7)))
        self.tongues.sort(key=lambda t: t[1])

    def draw(self, surface, cam_x, cam_y):
        t = self.tick = self.tick + 1
        x, y = self.x - cam_x, self.y - cam_y + graphics.FEET
        if t < 9:                                           # the shock runs out to exactly where it hits
            r = int(self.r * (1 - (1 - t / 8) ** 2))
            if r > 4:
                pygame.draw.circle(surface, self.colors[2 if t < 4 else 1], (int(x), int(y)), r, max(2, 10 - t))
        for ox, oy, size, late in self.tongues:
            age = (t - late * 0.7 - math.hypot(ox, oy) / self.r * 4) / (self.LIFE - 7)
            if not 0 < age < 1: continue
            tall = 40 * size * min(1.0, age * 7) * (1 - age) ** 0.8
            px, py = int(x + ox) // 2 * 2, int(y + oy) // 2 * 2
            if age > 0.6:                                   # nothing left but an ember that floats up
                surface.fill(self.colors[1], (px, int(py - 14 - 30 * (age - 0.6) * size) // 2 * 2, 2, 2))
            for wide, part, color in zip((7 * size, 4.5 * size, 2), (1.0, 0.66, 0.34), self.colors):
                for up in range(0, int(tall * part), 4):    # wide below, thin on top, and it licks around
                    k = up / (tall * part)
                    w = int(wide * (1 - k) ** 0.7 * (0.75 + 0.5 * math.sin(min(1, k * 2.2 + 0.2) * math.pi / 2))) // 2 * 2
                    if w: surface.fill(color, (px - w + int(math.sin(t * 0.55 + late + up * 0.16) * k * 7) // 2 * 2, py - up - 4, w * 2, 4))
        return t < self.LIFE


class Flare:
    """Small burst of light where a spark lands."""
    def __init__(self, x, y, size=1.0, colors=ARCANE):
        self.x, self.y, self.size, self.colors, self.tick = x, y, size, colors, 0
        self.rays = [random.uniform(0, math.tau) for _ in range(7)]

    def draw(self, surface, cam_x, cam_y):
        self.tick += 1
        t = self.tick / 9
        x, y = self.x - cam_x, self.y - cam_y - HEIGHT
        for i, a in enumerate(self.rays):
            far, r = 26 * self.size * t * (0.7 + 0.1 * (i % 5)), 5 * self.size * (1 - t)
            if r >= 1: _dot(surface, x + math.cos(a) * far, y + math.sin(a) * far, r, self.colors[2 if t < 0.35 else 1])
        if t < 0.5: _dot(surface, x, y, 11 * self.size * (1 - t), self.colors[2])
        return self.tick < 9


class Wave:
    """A gust from a wand: arcs of air that roll away from him."""
    def __init__(self, x, y, angle, reach, half):
        self.x, self.y, self.angle, self.reach, self.half, self.tick = x, y, angle, reach, half, 0

    def draw(self, surface, cam_x, cam_y):
        self.tick += 1
        t = self.tick / 11
        for k, color in enumerate(ARCANE):
            r = self.reach * (1 - (1 - t) ** 2) - (2 - k) * 7
            if r < 12: continue
            half, wide = math.radians(self.half) * (0.75 + 0.25 * t), (9 - 3 * k) * (1 - t) + 1
            outer, inner = [], []
            for i in range(13):
                a = math.radians(self.angle) - half + 2 * half * i / 12
                w = wide * math.sin(math.pi * i / 12)
                for line, far in ((outer, r + w), (inner, r - w)):
                    line.append((self.x - cam_x + math.cos(a) * far, self.y - cam_y - HEIGHT + math.sin(a) * far))
            pygame.draw.polygon(surface, color, outer + inner[::-1])
        return self.tick < 11


class Stuck:
    """An arrow that sticks in a tree or the ground for a while."""
    STAY = 200

    def __init__(self, x, y, kind, angle):
        self.x, self.y, self.tick = x, y, 0
        self.image = arrow_image(kind, angle, stuck=True)

    def draw(self, surface, cam_x, cam_y):
        self.tick += 1
        if self.tick < self.STAY - 40 or self.tick % 4 < 2:         # flickers before it goes
            surface.blit(self.image, (self.x - cam_x - 32, self.y - cam_y - 32))
        return self.tick < self.STAY


# ══════════════════════════════════════════════════════════════════════════════
#  IN THE LEVEL
# ══════════════════════════════════════════════════════════════════════════════

class ShotRules:
    """Mixin for BaseLevel: moves what the player shoots, and lets it hit."""

    def _clear_shots(self):
        self.shots, self.zones, self.planted = [], [], []
        self.player.fired = []

    def _update_shots(self):
        sp = self.player
        for new in sp.fired:
            (self.zones if isinstance(new, Zone) else self.shots).append(new)
        sp.fired = []
        targets  = list(self.enemies) + ([self.boss] if self.boss and self.boss.state != "jump_air" else [])
        for v in targets:
            if v.marked: v.marked -= 1
        for shot in self.shots:
            for v in shot.update(self.is_blocked, targets):
                if not shot.blast:
                    self._shot_hits(shot, v)
            if shot.end:
                self._shot_ends(shot, targets)
        self.shots = [s for s in self.shots if not s.end]

        for zone in self.zones:
            if zone.update():
                self._zone_hits(zone, zone.x, zone.y, zone.radius, targets)
            for x, y, _ in zone.landed() if zone.falling else ():
                self.planted.append(Stuck(x, y + graphics.FEET, "arrow", 78))
        self.zones = [z for z in self.zones if not z.done]

    def _shot_hits(self, shot, target):
        dx, dy = shot.way
        self._land_hit(target, shot.damage, dx, dy, shot.move, shot)
        if shot.kind in ("arrow", "bolt"):
            sound.play("arrow_hit")
            if target.hp > 0 and shot.end and not getattr(target, "edef", {}).get("armored"):       # it stays in there
                target.stuck = (*target.stuck[-2:], (random.randint(-5, 5), random.randint(-16, -4), shot.kind, shot.angle))
        else:
            self.bursts.append(Flare(shot.x, shot.y, 1.0 if shot.kind == "spark" else 1.7))
            self._light_flash(shot.x, shot.y, (80, 60, 144), 24 if shot.kind == "spark" else 40, 8)
            sound.play("spark_hit")
        if shot.mark and target.hp > 0:
            target.marked = MARK_TIME

    def _shot_ends(self, shot, targets):
        if shot.blast:
            self._zone_hits(shot, shot.x, shot.y, shot.blast, targets)
        elif shot.end == "wall" and shot.kind in ("arrow", "bolt"):
            self.planted.append(Stuck(shot.x, shot.y - HEIGHT, shot.kind, shot.angle))
            self.particles.sword_sparks(shot.x, shot.y - HEIGHT, shot.angle + 180)
            sound.play("arrow_wood")
        elif shot.end == "spent" and shot.kind in ("arrow", "bolt"):
            self.planted.append(Stuck(shot.x, shot.y, shot.kind, shot.angle))
        elif shot.end != "hit":
            self.bursts.append(Flare(shot.x, shot.y, 0.7))

    def _zone_hits(self, source, x, y, radius, targets):
        """Everybody in a circle: an orb that bursts, fire from the ground, or a flight of arrows."""
        if source.kind == "rain":
            sound.play("arrow_hit")
        else:
            self.bursts.append(Fire(x, y, radius))
            self._light_flash(x, y, (40, 150, 130), radius // 2 + 30, 18)
            self.shake.start(int(3 + radius / 14), 10)
            sound.play("witchfire_burst")
            if radius > 70: self.scars.append(graphics.Crack(x, y, radius * 0.6))
        for v in targets:
            if v.hp > 0 and math.hypot(v.x - x, v.y - y) < radius + v.radius * 0.6:
                away = math.hypot(v.x - x, v.y - y)
                nx, ny = ((v.x - x) / away, (v.y - y) / away) if away > 6 else source.way if hasattr(source, "way") else (0.0, 1.0)
                self._land_hit(v, source.damage, nx, ny, source.move, source)

    def _gust(self, move, reach):
        """The wand sweeps the air clean."""
        sp    = self.player
        angle = math.degrees(math.atan2(sp.fy, sp.fx))
        self.bursts.append(Wave(sp.x, sp.y, angle, reach, move["tolerance"]))
        self._light_flash(sp.x + sp.fx * 40, sp.y + sp.fy * 40, (72, 56, 128), 44, 9)

    def _sweep_arrows(self, reach, half):
        """Enemy arrows in front of a gust are gone."""
        sp, kept = self.player, []
        angle    = math.degrees(math.atan2(sp.fy, sp.fx))
        for a in self.arrows:
            ax, ay = a.x - sp.x, a.y - sp.y
            if math.hypot(ax, ay) < reach + 20 and abs(angle_to(angle, math.degrees(math.atan2(ay, ax)))) < half + 15:
                self.planted.append(Stuck(a.x, a.y, "arrow", random.randrange(360)))
            else:
                kept.append(a)
        self.arrows = kept

    def _burst_mark(self, target, nx, ny):
        """The blade finds the mark that a spark left."""
        target.marked = 0
        self.bursts.append(Flare(target.x, target.y, 2.6))
        self.bursts.append(graphics.Burst(target.x, target.y, 80, ARCANE[2]))
        self._light_flash(target.x, target.y, (112, 84, 176), 60, 12)
        for _ in range(8):
            a, v = random.uniform(0, math.tau), random.uniform(1.5, 4.5)
            self.particles.particles.append(Particle(target.x, target.y - 8, math.cos(a) * v, math.sin(a) * v, ARCANE[1], lifetime=22, radius=4, gravity=0.04))
        sound.play("spark_burst")

    # ── Drawing ───────────────────────────────────────────────────────────────
    def _draw_shot_ground(self, surface, cam_x, cam_y):
        self.planted = [p for p in self.planted[-40:] if p.draw(surface, cam_x, cam_y)]
        for z in self.zones:
            z.draw_ground(surface, cam_x, cam_y)
        spot = self.player.aiming_at()
        if spot:
            ring(surface, spot[0] - cam_x, spot[1] - cam_y + graphics.FEET, spot[2], WITCH[2 if spot[3] else 1], self.player.tick)

    def _draw_shots(self, surface, cam_x, cam_y):
        for s in self.shots + self.zones:
            s.draw(surface, cam_x, cam_y)

    def _shot_lights(self):
        """(x, y, radius in dots, colour) of everything that glows in the dark."""
        return [(s.x, s.y - HEIGHT, *GLOW[s.kind]) for s in self.shots if s.kind in GLOW] + self.player.light()


def draw_on_body(surface, e, cam_x, cam_y):
    """What a shot left behind on an enemy: arrows in his body, or the mark of a spellblade."""
    for ox, oy, kind, angle in e.stuck:
        surface.blit(arrow_image(kind, angle, stuck=True), (e.x + ox - cam_x - 32, e.y + oy - cam_y - 32))
    if e.marked and (e.marked > 50 or e.marked % 8 < 5):
        x, y = e.x - cam_x, e.y - cam_y - 30 - e.radius + math.sin(e.marked * 0.12) * 3
        x, y, w = int(x) // 2 * 2, int(y) // 2 * 2, 3 + abs(math.cos(e.marked * 0.09)) * 5
        for grow, color in ((3, graphics.OUTLINE), (1, ARCANE[1]), (-2, ARCANE[2])):
            pygame.draw.polygon(surface, color, [(x, y - 9 - grow), (x + w + grow, y), (x, y + 9 + grow), (x - w - grow, y)])
