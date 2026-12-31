# soft_player.py - Shows the player in the new art style (trial: python main.py --lab --new).
# Pictures: soft_render.py.  Cape and scarf: cloth.py.  graphics.py calls this when NEW_ART is on.
import math
import os

import pygame

import character
from art_render import DIRS, OUT, rotate
from cloth import Cloth
from constants import ZOOM
from soft_render import CELL, CP, DENSITY, GROUND, MAT, SP, stretch

FEET    = int(12 * ZOOM)        # feet are this far below an entity's centre, in new pixels
OUTLINE = (22, 16, 28)

_frames, _hands = {}, {}        # (outfit, anim, frame, direction) -> (picture, x, y of the feet in it)
_loaded = set()
_state  = {"outfit": "stranger", "cape": None, "cloth": None, "tick": None}


def set_outfit(armor):
    """Two outfits so far: iron helm or plate armor makes him a knight."""
    armor = armor or {}
    _state["outfit"] = "knight" if armor.get("head") == "iron_helm" or armor.get("body") == "plate_armor" else "stranger"
    kind = armor.get("cloak") or "scarf"
    if _state["cape"] != kind:
        _state["cape"], _state["cloth"] = kind, Cloth(kind)


def load(anim):
    """Cut one sheet into frames without the empty space around them. False when it was there already."""
    outfit = _state["outfit"]
    if (outfit, anim) in _loaded:
        return False
    sheet = pygame.image.load(os.path.join(OUT, f"soft_{outfit}_{anim}.png")).convert_alpha()
    for d in range(DIRS):
        for i in range(sheet.get_width() // CELL):
            cell = sheet.subsurface((i * CELL, d * CELL, CELL, CELL))
            box  = cell.get_bounding_rect()
            _frames[outfit, anim, i, d] = (cell.subsurface(box).copy(), CELL // 2 - box.x, GROUND - box.y)
    _loaded.add((outfit, anim))
    return True


def direction(fx, fy): return round(math.atan2(fy, fx) / math.tau * DIRS) % DIRS


def frame(anim, i, fx, fy):
    load(anim)
    return _frames[_state["outfit"], anim, int(i) % len(character.ANIMS[anim]), direction(fx, fy)]


def draw(surface, figure, x, y, qx=1.0, qy=1.0, glow=None, alpha=255):
    """figure: what frame() gives. x, y: the player's centre in new pixels. qx, qy: squash and stretch."""
    img, ax, ay = figure
    if glow or alpha < 255:
        img = img.copy()
        if glow: img.fill(glow, special_flags=pygame.BLEND_RGB_ADD)
        img.set_alpha(alpha)
    if abs(qx - 1) > .03 or abs(qy - 1) > .03:
        img = pygame.transform.scale(img, (int(img.get_width() * qx), int(img.get_height() * qy)))
        ax, ay = ax * qx, ay * qy
    surface.blit(img, (int(x - ax), int(y + FEET - ay)))


def hand(anim, i, fx, fy, side):
    """Where a hand is, relative to the feet, and how close to the camera."""
    i, d = int(i) % len(character.ANIMS[anim]), direction(fx, fy)
    if (anim, i, d, side) not in _hands:
        x, y, z = stretch(character.Pose(**character.ANIMS[anim][i]).hand[side])
        x, y = rotate(x, y, d * math.tau / DIRS)
        _hands[anim, i, d, side] = (float(x * DENSITY), float((y * SP - z * CP) * DENSITY), float(y))
    return _hands[anim, i, d, side]


# ── Cape and scarf ───────────────────────────────────────────────────────────

def cloth(tick, x, y, lift, anim, i, fx, fy):
    """Move the cloth along (once per tick) and give its picture. x, y, lift: in world pixels."""
    piece, d = _state["cloth"], direction(fx, fy)
    if tick != _state["tick"] or piece.pos is None:
        _state["tick"] = tick
        k    = ZOOM / DENSITY
        pose = character.Pose(**character.ANIMS[anim][int(i) % len(character.ANIMS[anim])])
        piece.update(x * k, y * k / SP, lift * k / CP, pose, d * math.tau / DIRS)
        if piece.tick % 2:                      # a new picture 30 times a second is plenty
            piece.picture = piece.image()
    return piece.picture


def cloth_in_front(fx, fy):
    """You see his back: the cloth hangs over him."""
    return math.sin(direction(fx, fy) * math.tau / DIRS) < .05


# ── Weapon in his hand ───────────────────────────────────────────────────────

def draw_sword(surface, start, end, golden=False, heavy=False):
    """Sword with a dark groove, a gold guard and a light and a dark side."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy) or 1
    dx, dy = dx / length, dy / length
    length = max(length, 20)
    wide   = 6.5 if heavy else 4 if length > 50 else 3
    def at(along, side=0): return (start[0] + dx * along - dy * side, start[1] + dy * along + dx * side)
    def poly(color, *points): pygame.draw.polygon(surface, color, [at(*p) for p in points])
    light = 1 if dx - dy > 0 else -1                        # this edge catches the moon
    guard, point = 6, wide * 2.4
    bright, shade = ((255, 246, 190), (226, 168, 66)) if golden else ((226, 228, 214), (150, 156, 156))
    o = wide + 1.5
    poly(OUTLINE, (guard, o), (length - point, o), (length + 2, 0), (length - point, -o), (guard, -o))
    poly(shade, (guard, -wide * light), (length - point, -wide * light), (length, 0), (guard, 0))
    poly(bright, (guard, wide * light), (length - point, wide * light), (length, 0), (guard, 0))
    if not golden:
        poly((78, 80, 90), (guard + 2, wide * .3), (length * .72, wide * .3), (length * .78, 0), (length * .72, -wide * .3), (guard + 2, -wide * .3))
    span = wide + 5
    pygame.draw.line(surface, OUTLINE, at(-9), at(guard), 6)
    pygame.draw.line(surface, (112, 80, 64), at(-8), at(guard), 3)
    pygame.draw.line(surface, OUTLINE, at(guard, span + 1), at(guard, -span - 1), 6)
    pygame.draw.line(surface, (196, 148, 78), at(guard, span), at(guard, -span), 3)
    for spot in (at(guard, span), at(guard, -span), at(-10)):
        pygame.draw.circle(surface, OUTLINE, spot, 4); pygame.draw.circle(surface, (196, 148, 78), spot, 3)
        pygame.draw.circle(surface, (238, 208, 134), (spot[0] - 1, spot[1] - 1), 1)


def draw_fist(surface, grip):
    colors = MAT["boots" if _state["outfit"] == "knight" else "skin"]
    pygame.draw.circle(surface, OUTLINE, grip, 5)
    pygame.draw.circle(surface, colors[2], grip, 4)
    pygame.draw.circle(surface, colors[3], (grip[0] - 1, grip[1] - 2), 2)
