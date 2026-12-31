# equip_menu.py - Equipment screen [Tab]: inventory, armor slots and the player in view.
import math

import pygame

import puppet
import sound
from armor import ARMOR, SLOTS, toggle_armor, worn
from constants import SCREEN_H, SCREEN_W
from items import ITEMS
from weapons import SHIELDS, WEAPONS, equip_weapon, toggle_off_hand

LEFT_W, PAD, ROW_H, VISIBLE, LIST_Y = 270, 14, 28, 11, 40
C_PANEL, C_BORDER, C_SLOT, C_SELECT = (26, 22, 17), (55, 48, 36), (35, 30, 22), (56, 48, 32)
C_TEXT, C_DIM, C_GOLD = (220, 210, 185), (140, 128, 104), (220, 185, 80)
C_GOOD, C_BAD = (150, 205, 130), (214, 112, 92)
C_ARMOR = (170, 150, 220)
CATEGORY_COLOR = {"Weapon": (200, 156, 90), "Shield": (110, 160, 210), "Active": C_GOOD,
                  "Passive": (180, 130, 200), "Accessory": C_GOLD,
                  **{name: C_ARMOR for name in SLOTS.values()}}

RANGED_TEXT = {         # left, right, both, left after a dodge
    "shortbow": ("quick arrows, also while you walk", "leap back and shoot three", "six arrows in a row", "an arrow through two enemies"),
    "longbow":  ("hold to draw, let go on the flash", "kick", "rain of arrows where you point", "a quick arrow"),
    "crossbow": ("one heavy bolt, once more to load. A dodge loads too", "blow with the stock, loads too", "all bolts at once, close by", "a bolt through two enemies"),
    "wand":     ("sparks that find their way", "a gust that also stops arrows. With a shield: block", "a swarm of sparks", "a lance through everyone"),
    "staff":    ("fire that bursts where you point", "hold: fire from the ground", "a ring of fire around you", "burning swing"),
}

NUMBER_KEYS = {pygame.K_1: 0, pygame.K_KP1: 0, pygame.K_2: 1, pygame.K_KP2: 1, pygame.K_3: 2, pygame.K_KP3: 2,
               pygame.K_4: 3, pygame.K_KP4: 3, pygame.K_5: 4, pygame.K_KP5: 4}


def wrap(font, text, width):
    """Break text on words so it fits the width."""
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if line and font.size(test)[0] > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line] if line else lines


class EquipMenu:
    """Mixin for BaseLevel: everything behind the Tab key."""
    mirror = puppet.Stranger()              # the player in the picture on the left

    # ── Data ─────────────────────────────────────────────────────────────────
    def _inv_items(self):
        """Flat list of everything the player owns."""
        save = self.save
        rows  = [("Weapon", k, WEAPONS[k]) for k in save.get("inventory_weapons", ["sword"]) if k in WEAPONS]
        rows += [("Shield", k, SHIELDS.get(k, {})) for k in save.get("inventory_shields", [])]
        rows += [(SLOTS[a["slot"]], k, a) for k, a in ARMOR.items() if k in save.get("inventory_armor", [])]
        rows += [(ITEMS[k]["type"].title(), k, ITEMS[k]) for k in save.get("items", []) if k in ITEMS]
        return [{"cat": cat, "key": key, "data": data} for cat, key, data in rows]

    def _is_equipped(self, entry):
        key, cat = entry["key"], entry["cat"]
        if key in ARMOR:
            return (self.save.get("armor") or {}).get(ARMOR[key]["slot"]) == key
        if cat == "Active":
            return key in (self.save.get("hotbar") or [])
        if cat == "Weapon":
            return key in (self.save.get("main_hand"), self.save.get("off_hand"))
        slot = {"Shield": "off_hand", "Accessory": "accessory"}.get(cat)
        return slot is not None and self.save.get(slot) == key

    def _set_hotbar(self, index, key):
        hotbar = (list(self.save.get("hotbar") or []) + [None] * 5)[:5]
        hotbar[index] = key
        self.save["hotbar"] = hotbar

    def _toggle_entry(self, entry):
        """Equip an entry, or remove it when it is already equipped."""
        save, key, cat = self.save, entry["key"], entry["cat"]
        equipped = self._is_equipped(entry)
        if key in ARMOR:
            toggle_armor(save, key)
        elif cat == "Weapon":
            self.player._stop_move()
            equip_weapon(save, key)                     # there is always a weapon in hand
        elif cat == "Shield":
            self.player._stop_move()
            toggle_off_hand(save, key)
        elif cat == "Accessory":
            save["accessory"] = None if equipped else key
        elif cat == "Active":
            hotbar = (list(save.get("hotbar") or []) + [None] * 5)[:5]
            if equipped:
                self._set_hotbar(hotbar.index(key), None)
            elif None in hotbar:
                self._set_hotbar(hotbar.index(None), key)
            else:
                return
        else:
            return
        sound.play("level_up")

    def _toggle_left_hand(self, entry):
        """A light weapon or a wand goes into the left hand, next to a light one."""
        self.player._stop_move()
        fits = entry["cat"] in ("Weapon", "Shield") and toggle_off_hand(self.save, entry["key"])
        sound.play("level_up" if fits else "denied")

    # ── Input ────────────────────────────────────────────────────────────────
    def _handle_equip_events(self, events):
        for e in events:
            items = self._inv_items()
            if not items:
                return
            self.inv_cursor = max(0, min(self.inv_cursor, len(items) - 1))
            entry = items[self.inv_cursor]
            if e.type == pygame.MOUSEWHEEL:
                self._move_cursor(-e.y, len(items))
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3) and e.pos[0] > LEFT_W:
                row = (e.pos[1] - LIST_Y) // ROW_H
                if 0 <= row < VISIBLE and self.inv_scroll + row < len(items):
                    self.inv_cursor = self.inv_scroll + row
                    (self._toggle_entry if e.button == 1 else self._toggle_left_hand)(items[self.inv_cursor])
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_UP:
                    self._move_cursor(-1, len(items))
                elif e.key == pygame.K_DOWN:
                    self._move_cursor(1, len(items))
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):
                    self._toggle_entry(entry)
                elif e.key == pygame.K_f:
                    self._toggle_left_hand(entry)
                elif e.key in (pygame.K_0, pygame.K_KP0) and self._is_equipped(entry):
                    self._toggle_entry(entry)
                elif e.key in NUMBER_KEYS and entry["cat"] == "Active":
                    self._set_hotbar(NUMBER_KEYS[e.key], entry["key"])
                    sound.play("level_up")

    def _move_cursor(self, step, count):
        self.inv_cursor = max(0, min(count - 1, self.inv_cursor + step))
        self.inv_scroll = max(self.inv_cursor - VISIBLE + 1, min(self.inv_scroll, self.inv_cursor))

    # ── Drawing ──────────────────────────────────────────────────────────────
    def _menu_text(self, text, x, y, color=C_TEXT, font=None, right=False):
        img = (font or self.font_s).render(text, True, color)
        self.screen.blit(img, (x - img.get_width() if right else x, y))

    def _draw_equip_menu(self):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((8, 6, 4, 225))
        self.screen.blit(overlay, (0, 0))
        items = self._inv_items()
        self._move_cursor(0, max(1, len(items)))
        self._draw_character_panel()
        self._draw_inventory(items)
        if items:
            self._draw_entry_details(items[self.inv_cursor])
        self._menu_text("Enter: equip  F: left hand  1-5: hotbar  Tab: close",
                        LEFT_W + PAD + 6, SCREEN_H - 26, C_DIM)

    def _draw_character_panel(self):
        s, save = self.screen, self.save
        pygame.draw.rect(s, C_PANEL, (0, 0, LEFT_W, SCREEN_H))
        pygame.draw.line(s, C_BORDER, (LEFT_W, 0), (LEFT_W, SCREEN_H))
        self._menu_text("CHARACTER", PAD, PAD, C_GOLD)

        # The player himself, slowly looking around
        t     = pygame.time.get_ticks()
        angle = math.pi / 2 + math.sin(t * 0.0007) * 1.3
        pygame.draw.ellipse(s, (16, 13, 10), (LEFT_W // 2 - 52, 176, 104, 40))
        self.mirror.wear(save.get("armor"))
        self.mirror.update(t, 0, 0, 0, "idle", t / 230, math.cos(angle), math.sin(angle))
        s.blit(pygame.transform.scale(self.mirror.picture(), (320, 320)), (LEFT_W // 2 - 160, -10))

        def name(source, key): return source.get(key, {}).get("name", key) if key else None
        armor = save.get("armor") or {}
        slots = [(label, name(ARMOR, armor.get(slot))) for slot, label in SLOTS.items()]
        slots += [("Main", name(WEAPONS, save.get("main_hand", "sword"))),
                  ("Off", name({**SHIELDS, **WEAPONS}, save.get("off_hand"))),
                  ("Charm", name(ITEMS, save.get("accessory")))]
        for i, (label, value) in enumerate(slots):
            y = 236 + i * 34 + (8 if i >= len(SLOTS) else 0)
            box = (PAD, y, LEFT_W - PAD * 2, 29)
            pygame.draw.rect(s, C_SLOT, box, border_radius=4)
            pygame.draw.rect(s, C_BORDER, box, 1, border_radius=4)
            self._menu_text(label, PAD + 8, y + 6, C_DIM)
            self._menu_text(value or "-", PAD + 66, y + 6, C_GOLD if value else C_DIM)

        y = 460
        for piece in worn(save):
            for text, color in ((piece["effect"], C_GOOD), (piece["drawback"], C_BAD)):
                for line in wrap(self.font_s, text, LEFT_W - PAD * 2):
                    self._menu_text(line, PAD, y, color)
                    y += 17

    def _draw_inventory(self, items):
        s, x, right = self.screen, LEFT_W + PAD + 6, SCREEN_W - PAD
        self._menu_text("INVENTORY", x, PAD, C_GOLD)
        if len(items) > VISIBLE:
            self._menu_text(f"{self.inv_cursor + 1}/{len(items)}", right - 6, PAD, C_DIM, right=True)
        for i, entry in enumerate(items[self.inv_scroll:self.inv_scroll + VISIBLE]):
            y        = LIST_Y + i * ROW_H
            selected = i + self.inv_scroll == self.inv_cursor
            equipped = self._is_equipped(entry)
            if selected:
                pygame.draw.rect(s, C_SELECT, (x - 6, y, right - x + 6, ROW_H - 2), border_radius=3)
                pygame.draw.rect(s, C_GOLD, (x - 6, y, 2, ROW_H - 2))
            if equipped:
                pygame.draw.circle(s, C_GOLD, (x + 6, y + 13), 4)
            self._menu_text(entry["data"].get("name", entry["key"]), x + 18, y + 5,
                            C_TEXT if selected or equipped else C_DIM)
            label = entry["cat"]
            if label == "Active" and equipped:
                label = f"[{self.save['hotbar'].index(entry['key']) + 1}] {label}"
            if label == "Weapon" and self.save.get("off_hand") == entry["key"]:
                label = "Both hands" if self.save.get("main_hand") == entry["key"] else "Left hand"
            self._menu_text(label, right - 6, y + 5, CATEGORY_COLOR.get(entry["cat"], C_DIM), right=True)

    def _entry_lines(self, entry):
        """(text, color) lines describing an entry."""
        key, cat, d = entry["key"], entry["cat"], entry["data"]
        if key in ARMOR:
            return [(d["effect"], C_GOOD), (d["drawback"], C_BAD), ("", C_DIM), (d["lore"], C_DIM)]
        if key in RANGED_TEXT:
            left, right, both, dodge = RANGED_TEXT[key]
            return [(f"{d['class'].capitalize()}, damage {d['damage']:.0f}, stance damage {d['stance']}", C_TEXT), (f"Left: {left}", C_TEXT),
                    (f"Right: {right}", C_TEXT), (f"Right + left: {both}", C_TEXT), (f"Left after a dodge: {dodge}", C_TEXT)]
        if cat == "Weapon":
            right = "charged blow" if d.get("charged") else "dash and stab" if d.get("rush") else "block and parry"
            both  = {"spin": "whirlwind", "leap": "earthquake", "shadow": "shadow step"}.get(d.get("special", {}).get("anim"), "none")
            return [(f"{d['class'].capitalize()}, damage {d['damage']:.0f}, stance damage {d['stance']}", C_TEXT),
                    (f"Left: combo of {len(d['combo'])}" if len(d["combo"]) > 1 else "Left: stab", C_TEXT), (f"Right: {right}", C_TEXT),
                    ("With a second light weapon: a longer combo, right is a leap with four stabs. With a wand: a spellblade", C_GOOD)
                    if d["class"] == "light" else ("", C_DIM), (f"Right + left: {both}", C_TEXT)]
        if cat == "Shield":
            return [(f"Stops {d['block']['reduction']:.0%} of a blow, easier to parry", C_TEXT),
                    ("Right: block, then left: stab from behind it", C_TEXT),
                    ("Right + left together: special attack of your weapon", C_TEXT)]
        lines = [(line, C_DIM) for line in d.get("description", "").split("\n")
                 if "[Q" not in line and "charges" not in line]
        if cat == "Active":
            charges = self.save.get("item_charges", {}).get(key, d.get("charges", 1))
            lines.insert(0, (f"Charges {charges}", C_TEXT))
        return lines

    def _draw_entry_details(self, entry):
        x, right = LEFT_W + PAD + 6, SCREEN_W - PAD
        y = LIST_Y + VISIBLE * ROW_H + 8
        pygame.draw.line(self.screen, C_BORDER, (x - 6, y), (right, y))
        self._menu_text(entry["data"].get("name", entry["key"]), x, y + 12, C_GOLD, self.font_m)
        y += 44
        for text, color in self._entry_lines(entry):
            if not text:
                y += 6
            for line in wrap(self.font_s, text, right - x):
                self._menu_text(line, x, y, color)
                y += 19
