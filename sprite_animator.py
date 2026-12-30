# sprite_animator.py — Frame-based sprite animation system
# Sprite sheet: 32x32 frames, 4 cols x 30 rows
# Sprite faces south (towards camera). Flipped horizontally for west-facing.

import pygame
import math
import os

FRAME_W = 32
FRAME_H = 32

# Animation definitions: name -> list of (row, col) tuples + fps
# Each entry is one frame on the sprite sheet.
ANIMATIONS = {
    "idle":      {"frames": [(0,0),(0,1),(1,0),(1,1)],            "fps": 4,  "loop": True},
    "walk":      {"frames": [(2,0),(2,1),(2,2),(2,3),
                              (3,0),(3,1),(3,2),(3,3)],            "fps": 10, "loop": True},
    "attack_1":  {"frames": [(4,0),(4,1),(4,2),(4,3)],            "fps": 14, "loop": False},
    "attack_2":  {"frames": [(5,0),(5,1),(5,2),(5,3)],            "fps": 14, "loop": False},
    "attack_3":  {"frames": [(9,0),(9,1),(9,2),(9,3),
                              (10,0),(10,1),(10,2),(10,3)],        "fps": 16, "loop": False},
    "dash":      {"frames": [(6,0),(6,1)],                         "fps": 12, "loop": False},
    "hurt":      {"frames": [(8,0),(8,1)],                         "fps": 8,  "loop": False},
    "death":     {"frames": [(12,0),(12,1),
                              (13,0),(13,1),
                              (14,0),(14,1)],                      "fps": 6,  "loop": False},
}


class SpriteAnimator:
    """Loads a sprite sheet and plays frame animations mapped to game states."""

    def __init__(self, sheet_path, scale=3):
        self.scale    = scale
        self.sheet    = pygame.image.load(sheet_path).convert_alpha()
        self._cache   = {}          # (row, col, flip) -> scaled Surface
        self.state    = "idle"
        self.frame_i  = 0           # index into current anim's frame list
        self.timer    = 0.0         # fractional frame accumulator
        self.done     = False       # True when non-looping anim finished
        self._flip_h  = False       # mirror horizontally (west-facing)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_state(self, state, force=False):
        """Switch animation state. Won't restart if already playing unless force=True."""
        if state not in ANIMATIONS:
            return
        if state == self.state and not force:
            return
        self.state   = state
        self.frame_i = 0
        self.timer   = 0.0
        self.done    = False

    def update(self, facing_angle_deg):
        """Advance animation one game tick. facing_angle_deg = degrees from atan2."""
        # Flip based on facing: west-ish = flip
        self._flip_h = (90 < facing_angle_deg % 360 < 270)

        anim = ANIMATIONS[self.state]
        fps  = anim["fps"]
        self.timer += fps / 60.0     # 60 fps game loop assumed

        if self.timer >= 1.0:
            self.timer -= 1.0
            n = len(anim["frames"])
            if self.frame_i < n - 1:
                self.frame_i += 1
            elif anim["loop"]:
                self.frame_i = 0
            else:
                self.done = True     # signal to caller: anim finished

    def draw(self, surface, sx, sy):
        """Draw current frame centred on screen position (sx, sy)."""
        anim    = ANIMATIONS[self.state]
        row, col = anim["frames"][self.frame_i]
        key     = (row, col, self._flip_h)

        if key not in self._cache:
            frame = pygame.Surface((FRAME_W, FRAME_H), pygame.SRCALPHA)
            frame.blit(self.sheet, (0, 0), (col * FRAME_W, row * FRAME_H, FRAME_W, FRAME_H))
            scaled = pygame.transform.scale(frame, (FRAME_W * self.scale, FRAME_H * self.scale))
            if self._flip_h:
                scaled = pygame.transform.flip(scaled, True, False)
            self._cache[key] = scaled

        img = self._cache[key]
        w, h = img.get_size()
        surface.blit(img, (sx - w // 2, sy - h // 2))

    @property
    def is_done(self):
        return self.done
