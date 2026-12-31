# effects.py - Visual "game feel" effects
import math, random
import pygame


# ── Screen Shake ──────────────────────────────────────────────────────────────
class ScreenShake:
    def __init__(self):
        self.timer    = 0
        self.strength = 0
        self.kick_x = self.kick_y = 0.0

    def kick(self, dx, dy, strength):
        """Shove the camera along with a blow; it springs back by itself."""
        self.kick_x, self.kick_y = -dx * strength, -dy * strength

    def start(self, strength=6, duration=12):
        if strength > self.strength:
            self.strength = strength
            self.timer    = duration

    def update(self):
        kx, ky = int(self.kick_x), int(self.kick_y)
        self.kick_x *= 0.72; self.kick_y *= 0.72
        if self.timer > 0:
            self.timer -= 1
            decay = self.timer / 12
            ox = random.randint(-1, 1) * int(self.strength * decay)
            oy = random.randint(-1, 1) * int(self.strength * decay)
            if self.timer == 0:
                self.strength = 0
            return ox + kx, oy + ky
        return kx, ky


# ── Freeze Frames ─────────────────────────────────────────────────────────────
class FreezeFrames:
    def __init__(self):
        self.timer = 0

    def start(self, frames=2):
        self.timer = max(self.timer, frames)

    def update(self):
        if self.timer > 0:
            self.timer -= 1
            return True
        return False


# ── Particle ──────────────────────────────────────────────────────────────────
class Particle:
    def __init__(self, x, y, dx, dy, color, lifetime, radius=3, gravity=0.0):
        self.x = float(x); self.y = float(y)
        self.dx = dx; self.dy = dy
        self.color        = color
        self.max_lifetime = lifetime
        self.lifetime     = lifetime
        self.radius  = radius
        self.gravity = gravity

    def update(self):
        self.x  += self.dx
        self.y  += self.dy
        self.dy += self.gravity
        self.dx *= 0.92
        self.dy *= 0.92
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, surface, cam_x, cam_y):
        alpha = self.lifetime / self.max_lifetime
        r  = max(1, int(self.radius * alpha))
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        kl = tuple(int(c * alpha) for c in self.color)
        pygame.draw.circle(surface, kl, (sx, sy), r)


# ── Particle System ───────────────────────────────────────────────────────────
class ParticleSystem:
    def __init__(self):
        self.particles = []

    def update(self):
        self.particles = [p for p in self.particles if p.update()]

    def draw(self, surface, cam_x, cam_y):
        for p in self.particles:
            p.draw(surface, cam_x, cam_y)

    def sword_sparks(self, x, y, angle):
        for _ in range(12):
            spread = random.uniform(-40, 40)
            rad    = math.radians(angle + spread)
            speed  = random.uniform(2.5, 6.0)
            dx = math.cos(rad) * speed
            dy = math.sin(rad) * speed
            color = random.choice([
                (255, 240, 100), (255, 200, 50),
                (255, 255, 200), (220, 180, 50)
            ])
            self.particles.append(Particle(x, y, dx, dy, color,
                lifetime=random.randint(10, 20),
                radius=random.randint(2, 4),
                gravity=0.15))

    def death_explosion(self, x, y, color):
        for _ in range(25):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(2.0, 7.0)
            dx = math.cos(angle) * speed
            dy = math.sin(angle) * speed
            kl = random.choice([color, (255, 255, 200), (255, 200, 50), (255, 100, 50)])
            self.particles.append(Particle(x, y, dx, dy, kl,
                lifetime=random.randint(20, 35),
                radius=random.randint(3, 6),
                gravity=0.08))
        for _ in range(8):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(1.0, 3.0)
            dx = math.cos(angle) * speed
            dy = math.sin(angle) * speed
            self.particles.append(Particle(x, y, dx, dy, (255, 255, 255),
                lifetime=10, radius=random.randint(4, 8), gravity=0))

    def dodge_burst(self, x, y):
        """Expanding ring of white sparks on dodge start."""
        for _ in range(16):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(3.5, 7.0)
            dx = math.cos(angle) * speed
            dy = math.sin(angle) * speed
            color = random.choice([
                (255, 255, 255), (180, 220, 255),
                (140, 200, 255), (220, 240, 255)
            ])
            self.particles.append(Particle(x, y, dx, dy, color,
                lifetime=random.randint(6, 14),
                radius=random.randint(2, 4),
                gravity=0))

    def dodge_trail(self, x, y, color=(100, 160, 255)):
        self.particles.append(Particle(x, y, 0, 0, color,
            lifetime=10, radius=14, gravity=0))


# ── Blood ─────────────────────────────────────────────────────────────────────
class Blood:
    """Drops that really fly: up, down again, and then they stay on the ground as a stain."""
    AIR     = ((214, 30, 36), (166, 16, 26), (240, 70, 58))
    GROUND  = ((128, 16, 26), (104, 14, 24), (150, 24, 32))
    GRAVITY = 0.32
    STAINS  = 420                                   # the oldest ones disappear

    def __init__(self):
        self.drops, self.stains = [], []

    def spray(self, x, y, angle, force=1.0, spread=30, height=20):
        """angle: where to, in degrees. force: 1 = dagger, 3 = hammer. height: of the wound above the ground."""
        for _ in range(int(7 + 9 * force)):
            a     = math.radians(angle + random.gauss(0, spread * 0.6))
            speed = random.uniform(0.6, 2.2 + 1.5 * force)
            self.drops.append([x, y, height + random.uniform(-6, 6), math.cos(a) * speed, math.sin(a) * speed * 0.8,
                               random.uniform(0.2, 2.2 + 0.7 * force), random.choice((2, 2, 4, 4, 6)), random.randrange(3)])

    def update(self):
        flying = []
        for d in self.drops:
            d[0] += d[3]; d[1] += d[4]; d[2] += d[5]
            d[5] -= self.GRAVITY
            if d[2] > 0:
                flying.append(d)
            else:                                   # a fast drop leaves a longer stain
                long = int(min(6, abs(d[3]) * 1.5)) // 2 * 2
                self.stains.append((int(d[0]) // 2 * 2, int(d[1]) // 2 * 2, d[6] + long, max(2, d[6] - 2), self.GROUND[d[7]]))
        self.drops  = flying
        self.stains = self.stains[-self.STAINS:]

    def draw_ground(self, surface, cam_x, cam_y, feet):
        for x, y, w, h, color in self.stains:
            surface.fill(color, (x - cam_x - w // 2, y - cam_y + feet, w, h))

    def draw_air(self, surface, cam_x, cam_y, feet):
        for x, y, z, dx, dy, dz, size, color in self.drops:
            sx, sy = int(x - cam_x), int(y - cam_y + feet - z * 0.67)
            pygame.draw.line(surface, self.AIR[color], (sx, sy), (sx - dx * 1.6, sy - (dy - dz * 0.67) * 1.6), max(2, size - 2))
            surface.fill(self.AIR[color], (sx - size // 2, sy - size // 2, size, size))


# ── Jolt ──────────────────────────────────────────────────────────────────────
class Jolt:
    """A body that is knocked out of shape by a blow and swings back. In pixels, at the head."""
    def __init__(self):
        self.x = self.y = self.dx = self.dy = 0.0

    def kick(self, x, y):
        """At once, so you also see it while time stands still."""
        self.x += x; self.y += y * 0.6
        self.dx += x * 0.15; self.dy += y * 0.09
        size = math.hypot(self.x, self.y)
        if size > 20:
            self.x *= 20 / size; self.y *= 20 / size

    def update(self):
        self.dx = (self.dx - self.x * 0.16) * 0.78
        self.dy = (self.dy - self.y * 0.16) * 0.78
        self.x += self.dx; self.y += self.dy


# ── Floating Damage Numbers ───────────────────────────────────────────────────
class DamageNumber:
    def __init__(self, x, y, text, color, large=False):
        self.x = float(x); self.y = float(y)
        self.text         = text
        self.color        = color
        self.lifetime     = 55
        self.max_lifetime = 55
        self.dy    = -1.8
        self.large = large
        self.font  = pygame.font.SysFont("monospace", 22 if large else 16, bold=large)

    def update(self):
        self.y  += self.dy
        self.dy *= 0.96
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, surface, cam_x, cam_y):
        alpha = self.lifetime / self.max_lifetime
        kl = tuple(int(c * alpha) for c in self.color)
        t  = self.font.render(self.text, True, kl)
        sx = int(self.x - cam_x) - t.get_width() // 2
        sy = int(self.y - cam_y)
        surface.blit(t, (sx, sy))


class DamageNumberSystem:
    def __init__(self):
        self.numbers = []

    def add(self, x, y, damage, is_player_damage=False,
            color_override=False, override_color=(255, 220, 50)):
        if color_override:
            self.numbers.append(DamageNumber(x, y, str(damage), override_color, large=True))
        elif is_player_damage:
            self.numbers.append(DamageNumber(x, y, f"-{int(damage)}", (255, 80, 80), large=True))
        else:
            self.numbers.append(DamageNumber(x, y, f"-{int(damage)}", (255, 220, 80)))

    def update(self):
        self.numbers = [n for n in self.numbers if n.update()]

    def draw(self, surface, cam_x, cam_y):
        for n in self.numbers:
            n.draw(surface, cam_x, cam_y)


# ── Hit Flash ─────────────────────────────────────────────────────────────────
class HitFlash:
    def __init__(self):
        self.white    = None
        self.timer    = 0
        self.strength = 0

    def start(self, strength=80):
        self.strength = strength
        self.timer    = 6

    def draw(self, surface):
        if self.timer > 0:
            alpha   = int(self.strength * (self.timer / 6))
            if self.white is None:
                self.white = pygame.Surface(surface.get_size()).convert()
                self.white.fill((255, 255, 255))
            self.white.set_alpha(alpha)
            surface.blit(self.white, (0, 0))
            self.timer -= 1