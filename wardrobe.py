# wardrobe.py - View every character, try on armor and see art changes instantly.
# Run:  python wardrobe.py
# Keep this open while editing character.py, art_render.py or armor.py: the view
# refreshes when you save. Made a typo? The error shows at the bottom.
# Outfits are stored in savegame_test.json, never in your real save.
import importlib
import json
import math
import os
import subprocess
import sys
import traceback

import armor
import art_render
import character
import enemy_art
import puppet
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
TEST_SAVE = os.path.join(HERE, "savegame_test.json")
REAL_SAVE = os.path.join(HERE, "savegame.json")
W, H = 960, 640
C_BG, C_PANEL, C_BORDER = (20, 22, 32), (32, 35, 48), (62, 68, 88)
C_TEXT, C_DIM, C_GOLD = (226, 220, 200), (134, 136, 150), (228, 186, 92)
C_GOOD, C_BAD = (150, 205, 130), (214, 112, 92)
NAMES = {"player": "The Stranger", "bear": "The Ancient Bear", "archer": "Archer", "swordsman": "Swordsman", "warden": "Iron Warden", "wolf": "Wolf"}
FPS = {"idle": 4, "walk": 10, "death": 7, "sleep": 2, "aim": 4, "dash": 8, "block": 8}
TIPS = ("Left/right arrow: turn", "Space: turn automatically", "Colours: top of art_render.py",
        "Shapes: character.py, enemy_art.py", "Saving a file shows it right away")


def read_save():
    for path in (TEST_SAVE, REAL_SAVE):
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return {}


class Wardrobe:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Wardrobe")
        self.screen = pygame.display.set_mode((W, H))
        self.clock  = pygame.time.Clock()
        self.font   = pygame.font.SysFont("segoeui", 17)
        self.small  = pygame.font.SysFont("segoeui", 14)
        self.title  = pygame.font.SysFont("georgia", 26)
        self.outfit = dict(read_save().get("armor") or {})
        self.who, self.anim, self.direction, self.turning = "player", "idle", 4, False
        self.time, self.tick, self.error, self.last = 0.0, 0, "", None
        self.buttons = []
        self.stamps  = self.file_stamps()
        self.clear()

    # ── Rendering: enemies at most one picture per frame, the player is live ──
    def clear(self):
        self.images = {}
        self.body, self.sides = puppet.Stranger(), {}; self.x = self.y = 0.0       # the player: large, and small from every side
        self.others = {n: anims for n, (_, anims, _) in enemy_art.ENEMIES.items()}

    def frame_size(self, who):
        size = enemy_art.ENEMIES[who][2]
        return size, size, size * art_render.GROUND

    def anims(self): return character.ANIMS if self.who == "player" else self.others[self.who]
    def key(self, i, d, anim=None): return (self.who, anim or self.anim, i, d)

    def render(self, key):
        who, anim, i, d = key
        img = art_render.render(enemy_art.frames(who, anim)[i], d * math.tau / art_render.DIRS, *self.frame_size(who))
        self.images[key] = pygame.image.frombuffer(img.tobytes(), (img.shape[1], img.shape[0]), "RGBA").convert_alpha()

    def live(self, body, tick, d, anim, spot):
        """The player as the game draws him. While walking he covers ground."""
        angle = d * math.tau / art_render.DIRS
        run   = anim == "walk"
        self.x += math.cos(angle) * 3 * run; self.y += math.sin(angle) * 3 * run
        body.wear(self.outfit)
        body.update(tick, self.x, self.y, 0, "idle" if run else anim, spot, math.cos(angle), math.sin(angle), running=run)
        return body.picture()

    # ── Live reload ──────────────────────────────────────────────────────────
    def file_stamps(self):
        return [os.path.getmtime(os.path.join(HERE, n)) for n in ("art_render.py", "character.py", "puppet.py", "enemy_art.py", "armor.py")]

    def report(self): self.error = traceback.format_exc().strip().splitlines()[-1]

    def reload(self):
        try:
            stamps = self.file_stamps()
        except OSError:
            return                                      # the editor is still saving
        if stamps == self.stamps:
            return
        self.stamps = stamps
        try:
            for module in (armor, art_render, character, puppet, enemy_art):
                importlib.reload(module)
            self.clear()
            self.error = ""
            if self.anim not in self.anims(): self.anim = "idle"
        except Exception:
            self.report()                               # keep showing the last good version

    # ── Actions ──────────────────────────────────────────────────────────────
    def pick_who(self, who):
        self.who, self.time, self.last = who, 0, None
        if self.anim not in self.anims(): self.anim = "idle"

    def pick_anim(self, anim): self.anim, self.time = anim, 0
    def turn(self, n): self.direction = (self.direction + n) % art_render.DIRS
    def toggle_turning(self): self.turning = not self.turning

    def cycle(self, slot, step):
        options = [None, *character.PIECES[slot]]
        now     = self.outfit.get(slot)
        self.outfit[slot] = options[(options.index(now if now in options else None) + step) % len(options)]
        save = read_save()
        save["armor"] = self.outfit
        with open(TEST_SAVE, "w") as f:
            json.dump(save, f, indent=2)

    def play(self):
        subprocess.Popen([sys.executable, os.path.join(HERE, "wardrobe.py"), "--play"], cwd=HERE)

    # ── Drawing ──────────────────────────────────────────────────────────────
    def text(self, text, x, y, color=C_TEXT, font=None, center=False):
        img = (font or self.font).render(text, True, color)
        self.screen.blit(img, (x - img.get_width() // 2 if center else x, y))

    def button(self, label, x, y, w, action, active=False, h=30):
        r     = pygame.Rect(x, y, w, h)
        hover = r.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (74, 62, 40) if active else (48, 52, 70) if hover else C_PANEL, r, border_radius=5)
        pygame.draw.rect(self.screen, C_GOLD if active else C_BORDER, r, 1, border_radius=5)
        self.text(label, r.centerx, r.centery - 12, C_GOLD if active else C_TEXT, center=True)
        self.buttons.append((r, action))

    def draw(self):
        s = self.screen
        s.fill(C_BG)
        self.buttons = []
        self.text("Character", 24, 20, C_GOLD, self.title)
        for j, who in enumerate(["player", *self.others]):
            self.button(NAMES.get(who, who), 24, 62 + j * 36, 180, lambda who=who: self.pick_who(who), who == self.who)
        self.text("Animation", 24, 288, C_GOLD, self.title)
        for j, anim in enumerate(self.anims()):
            self.button(anim.replace("_", " ").capitalize(), 24 + j % 2 * 92, 330 + j // 2 * 36, 88, lambda anim=anim: self.pick_anim(anim), anim == self.anim)

        # Large view
        view = pygame.Rect(228, 20, 432, 432)
        pygame.draw.rect(s, (46, 66, 60), view, border_radius=8)
        pygame.draw.ellipse(s, (34, 50, 50), (view.centerx - 66, 268, 132, 58))
        if self.who == "player":
            img = pygame.transform.scale_by(self.live(self.body, self.tick, self.direction, self.anim, self.time), 3)
            s.set_clip(view); s.blit(img, img.get_rect(center=view.center)); s.set_clip(None)
        else:
            img = self.images.get(self.key(int(self.time) % len(self.anims()[self.anim]), self.direction)) or self.last
            if img:
                self.last = img
                s.blit(pygame.transform.scale(img, view.size), view)
        self.button("<", 238, 412, 40, lambda: self.turn(1))
        self.button("Turn", 394, 412, 100, self.toggle_turning, self.turning)
        self.button(">", 610, 412, 40, lambda: self.turn(-1))

        # Eight sides at in-game size
        self.text("At in-game size:", 228, 462, C_DIM, self.small)
        step = 2 if self.who == "player" or self.frame_size(self.who)[0] <= 90 else 4   # big creatures: four sides
        if self.who == "player":                        # one side per frame
            j = self.tick % 8 * 2
            self.sides[j] = self.live(puppet.Stranger(), 0, j, "idle", 0)
        for j in range(0, art_render.DIRS, step):
            img = self.sides.get(j) if self.who == "player" else self.images.get(self.key(0, j, "idle"))
            if img:
                if self.who != "player": img = pygame.transform.scale_by(img, 2)
                s.blit(img, img.get_rect(midbottom=(228 + (j + step / 2) * 27, 600 + (img.get_width() - 144) // 3)))

        self.text("Equipment", 690, 20, C_GOLD, self.title)
        if self.who == "player":
            for j, slot in enumerate(character.PIECES):
                y, key = 66 + j * 92, self.outfit.get(slot)
                piece  = armor.ARMOR.get(key)
                self.text(armor.SLOTS.get(slot, slot), 690, y, C_DIM, self.small)
                self.button("<", 690, y + 22, 34, lambda slot=slot: self.cycle(slot, -1))
                self.button(">", 902, y + 22, 34, lambda slot=slot: self.cycle(slot, 1))
                self.text(armor.armor_name(key) if key else "Nothing", 813, y + 25, C_TEXT if key else C_DIM, center=True)
                if piece:
                    self.text(piece["effect"], 813, y + 55, C_GOOD, self.small, center=True)
                    self.text(piece["drawback"], 813, y + 72, C_BAD, self.small, center=True)
            self.button("Play with this outfit", 690, 350, 246, self.play, h=38)
        else:
            self.text("Only the stranger changes armor.", 690, 66, C_DIM, self.small)
        for j, tip in enumerate(TIPS):
            self.text(tip, 690, 470 + j * 22, C_DIM, self.small)
        if self.error:
            pygame.draw.rect(s, (92, 30, 34), (228, 594, 708, 32), border_radius=5)
            self.text(self.error[:100], 240, 600, (255, 214, 200), self.small)
        pygame.display.flip()

    # ── Main loop ────────────────────────────────────────────────────────────
    def step(self, events):
        for e in events:
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE: return False
                if e.key == pygame.K_LEFT:   self.turn(1)
                if e.key == pygame.K_RIGHT:  self.turn(-1)
                if e.key == pygame.K_SPACE:  self.toggle_turning()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for r, action in self.buttons:
                    if r.collidepoint(e.pos):
                        action()
                        break
        self.tick += 1
        if self.tick % 20 == 0:
            self.reload()
        n = len(self.anims()[self.anim])
        i = int(self.time) % n
        if self.who == "player":
            self.time = (self.time + FPS.get(self.anim, 6) / 60) % n
        elif self.key(i, self.direction) in self.images:    # wait for a frame, never skip one
            self.time += FPS.get(self.anim, 6) / 60
        if self.turning and self.tick % 12 == 0: self.turn(1)
        if self.who != "player": self.render_next(n, i)
        try:
            self.draw()
        except Exception:
            self.report()                               # a mistake in the art code: show it and wait
        return True

    def render_next(self, n, i):
        try:
            wanted  = [self.key((i + j) % n, self.direction) for j in range(n)]
            wanted += [self.key(0, d, "idle") for d in range(0, art_render.DIRS, 2)]
            todo = next((k for k in wanted if k not in self.images), None)
            if todo and not self.error: self.render(todo)
        except Exception:
            self.report()

    def run(self):
        while self.step(pygame.event.get()):
            self.clock.tick(60)
        pygame.quit()


def play():
    """Start a test game."""
    subprocess.run([sys.executable, os.path.join(HERE, "main.py"), "--test"], cwd=HERE)


if __name__ == "__main__":
    play() if "--play" in sys.argv else Wardrobe().run()
