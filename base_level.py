# base_level.py - Shared level logic for all level types
# Subclass this and implement the abstract methods to create a new level.
import math, random, pygame
from constants import *
from entities import Player, Enemy, Boss, Arrow, normalize, angle_diff
from effects import ScreenShake, FreezeFrames, ParticleSystem, DamageNumberSystem, HitFlash
from level_manager import LevelManager, generate_floor_graph, OPPOSITE
from items import ITEMS, RARITY_COLOR, RARITY_NAME, pick_items
import sound


def pulse_color(base, highlight, t, speed=0.08):
    f = (math.sin(t * speed) + 1) / 2
    return tuple(int(base[i] + (highlight[i] - base[i]) * f) for i in range(3))


class BaseLevel:
    """Base class for all levels. Override the abstract methods for level-specific behavior."""

    def __init__(self, screen, clock, save):
        self.screen    = screen
        self.clock     = clock
        self.save      = save
        self.level_mgr = LevelManager()
        self.font_s    = pygame.font.SysFont("monospace", 15)
        self.font_m    = pygame.font.SysFont("monospace", 22)
        self.font_g    = pygame.font.SysFont("monospace", 52, bold=True)
        self.tick      = 0
        self.god_mode  = False
        self.player    = None
        self.cam_zoom        = 1.0
        self.cam_zoom_target = 1.0
        self.dream_touched   = False
        self._generate_floor(first=True)

    # ═════════════════════════════════════════════════════════════════════════
    #  ABSTRACT — subclass MUST implement these
    # ═════════════════════════════════════════════════════════════════════════

    def _generate_floor(self, first=True):
        """Generate the floor graph and load the first room."""
        raise NotImplementedError

    def _spawn_group(self, e_type, count, hp_mult, damage_mult):
        """Spawn a group of enemies using level-specific placement logic."""
        raise NotImplementedError

    def is_blocked(self, tx, ty):
        """Return True if tile (tx, ty) blocks movement."""
        raise NotImplementedError

    def _draw_tiles(self, surface, cam_x, cam_y):
        """Draw the level-specific terrain tiles."""
        raise NotImplementedError

    def _draw_decorations(self, surface, cam_x, cam_y):
        """Draw level-specific decorations (trees, campfires, etc.)."""
        raise NotImplementedError

    def _draw_rest_room_objects(self, surface, cam_x, cam_y):
        """Draw fountain, item pedestal, floor portal, etc."""
        raise NotImplementedError

    def _on_enemy_death(self, enemy):
        """Handle enemy death with level-specific particles and effects."""
        raise NotImplementedError

    def _draw_npc_room_objects(self, surface, cam_x, cam_y):
        """Draw NPC room cage, entity and interaction prompts. Override in subclass."""
        pass

    def _draw_ground_items(self, surface, cam_x, cam_y):
        """Draw ground item pickups. Override in subclass for level-specific visuals."""
        pass

    # ═════════════════════════════════════════════════════════════════════════
    #  ROOM LOADING — mostly generic, calls abstract _generate_floor
    # ═════════════════════════════════════════════════════════════════════════

    def _load_room(self, grid_pos, direction=None, first=False):
        self.current_pos = grid_pos
        room = self.floor_graph[grid_pos]
        room["visited"] = True
        self._unpack_map_data(room)

        if direction is None:
            entry = "W" if "W" in self._spawn_positions else list(self._spawn_positions.keys())[0]
        else:
            entry = OPPOSITE[direction]
            if entry not in self._spawn_positions:
                entry = list(self._spawn_positions.keys())[0]
        stx, sty = self._spawn_positions[entry]
        sp_x = stx * TILE + TILE // 2
        sp_y = sty * TILE + TILE // 2

        if first:
            self.player = Player(sp_x, sp_y, self.save)
            self.cam_x  = float(sp_x - SCREEN_W / 2)
            self.cam_y  = float(sp_y - SCREEN_H / 2)
        else:
            self.player.x = float(sp_x)
            self.player.y = float(sp_y)
            self.player.dodge_timer     = 0
            self.player.dodge_cooldown  = 0
            self.player.flinch_cooldown = 0

        self.arrows             = []
        self.shake              = ScreenShake()
        self.freeze             = FreezeFrames()
        self.particles          = ParticleSystem()
        self.damage_numbers     = DamageNumberSystem()
        self.flash              = HitFlash()
        self.dodge_trail_timer  = 0
        self.transition_timer   = 0
        self._pending_room      = None
        self.room_intro_timer   = 2 * FPS
        self.floor_portal_open  = False
        self.cam_zoom           = 1.0
        self.cam_zoom_target    = 1.0

        self.level_mgr.room_type = room["type"]

        self.enemies            = []
        self.boss               = None
        self.campfire_positions = []
        self.equip_menu_active  = False
        self.equip_cursor       = 0
        self.inv_cursor         = 0
        self.inv_scroll         = 0
        self.rest_message_timer  = 0
        self.nearby_ground_item  = None
        self.nearby_chest        = False
        self.chest               = None
        self.dialogue            = None
        self.npc_cage_pos        = None

        if not room["cleared"]:
            for group in room["enemy_config"]:
                e_type, count, hp_mult = group
                if e_type == "boss":
                    cx = self.map_w // 2 * TILE + TILE // 2
                    cy = self.map_h // 2 * TILE + TILE // 2
                    self.boss = Boss(cx, cy, damage_mult=hp_mult)
                else:
                    self._spawn_group(e_type, count, hp_mult, room["damage_mult"])
        else:
            self.floor_portal_open = (room["type"] == "boss")

        self.fountain_pos       = None
        self.fountain_used      = False
        self.item_pedestal_pos  = None
        self.item_choice_active = False
        self.item_choices       = []

        # Campfire and ground items — initialised once per rest room, persisted in room dict
        if room["type"] == "rest" and "campfire_initialized" not in room:
            room["campfire_initialized"] = True
            room["campfire_pos"]         = None
            room["campfire_used"]        = False
            room["ground_items"]         = []
            if random.random() < 0.22:
                room["abandoned_campsite"] = True
                cx = self.map_w // 2 * TILE + TILE // 2
                cy = self.map_h // 2 * TILE + TILE // 2
                room["campfire_pos"] = (cx, cy)
                # Always drop a small pile of gold
                gold = random.randint(5, 20)
                angle = random.uniform(0, math.pi * 2)
                dist  = random.randint(50, 90)
                room["ground_items"].append({
                    "pos":    (cx + math.cos(angle) * dist, cy + math.sin(angle) * dist),
                    "key":    "gold_bag",
                    "amount": gold,
                    "picked_up": False,
                })
                # Occasionally also a potion (floor item budget)
                if self.level_mgr.claim_floor_item():
                    pool  = ["health_potion", "fire_potion"]
                    angle2 = random.uniform(0, math.pi * 2)
                    dist2  = random.randint(60, 110)
                    room["ground_items"].append({
                        "pos":       (cx + math.cos(angle2) * dist2, cy + math.sin(angle2) * dist2),
                        "key":       random.choice(pool),
                        "picked_up": False,
                    })
            else:
                room["abandoned_campsite"] = False

        if room["type"] == "rest":
            self.rest_campfire_pos  = room.get("campfire_pos")
            self.rest_campfire_used = room.get("campfire_used", False)
        else:
            self.rest_campfire_pos  = None
            self.rest_campfire_used = False

        # Ground items persist per room for all room types
        if "ground_items" not in room:
            room["ground_items"] = []
        self.ground_items = room["ground_items"]

        # Chest — spawns once in combat rooms
        if room["type"] == "combat" and "chest" not in room:
            roll = random.random()
            if roll < 0.08:
                chest_type = "iron"
            elif roll < 0.28:
                chest_type = "wooden"
            else:
                chest_type = None
            if chest_type:
                cx = self.map_w // 2 * TILE + TILE // 2
                cy = self.map_h // 2 * TILE + TILE // 2
                angle = random.uniform(0, math.pi * 2)
                dist  = random.randint(70, 130)
                room["chest"] = {
                    "type":   chest_type,
                    "pos":    (int(cx + math.cos(angle) * dist),
                               int(cy + math.sin(angle) * dist)),
                    "opened": False,
                }
            else:
                room["chest"] = None
        self.chest = room.get("chest")

        if room["type"] == "npc":
            cx = self.map_w // 2 * TILE + TILE // 2
            cy = self.map_h // 2 * TILE + TILE // 2
            self.npc_cage_pos = (cx, cy)

    def _unpack_map_data(self, room):
        """Unpack map data from room dict. Override for different map formats."""
        tilemap, trees, palette_map, spawn_positions, get_tile = room["map_data"]
        self.tilemap         = tilemap
        self.trees           = trees
        self.palette_map     = palette_map
        self._spawn_positions = spawn_positions
        self.get_tile        = get_tile
        # Derive map dimensions from actual tilemap (supports variable room sizes)
        self.map_h = len(tilemap)
        self.map_w = len(tilemap[0]) if self.map_h > 0 else 26

    # ═════════════════════════════════════════════════════════════════════════
    #  MAIN LOOP
    # ═════════════════════════════════════════════════════════════════════════

    def run(self):
        while True:
            self.clock.tick(FPS)
            events = pygame.event.get()
            result = self._handle_events(events)
            if result:
                return result

            if self.freeze.update():
                self._draw()
                pygame.display.flip()
                continue

            self._update(events)
            self._draw()
            pygame.display.flip()
            self.tick += 1
            sound.update()

    # ═════════════════════════════════════════════════════════════════════════
    #  INPUT
    # ═════════════════════════════════════════════════════════════════════════

    def _handle_events(self, events):
        for e in events:
            if e.type == pygame.QUIT:
                return "quit"
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    if self.equip_menu_active:
                        self.equip_menu_active = False
                    else:
                        return "quit"
                _HOTBAR_KEYS = {
                    pygame.K_1: 0, pygame.K_KP1: 0,
                    pygame.K_2: 1, pygame.K_KP2: 1,
                    pygame.K_3: 2, pygame.K_KP3: 2,
                    pygame.K_4: 3, pygame.K_KP4: 3,
                    pygame.K_5: 4, pygame.K_KP5: 4,
                }
                if (e.key in _HOTBAR_KEYS and not self.equip_menu_active
                        and not (self.dialogue
                                 and self.dialogue.get("showing_choices"))):
                    self._use_hotbar_slot(_HOTBAR_KEYS[e.key])
                if e.key == pygame.K_f:
                    if self.dialogue:
                        self._advance_dialogue()
                    else:
                        self._handle_f_key()
                if e.key == pygame.K_g:
                    self.god_mode = not self.god_mode
                if e.key == pygame.K_TAB:
                    self.equip_menu_active = not self.equip_menu_active
                    self.inv_cursor = 0
                    self.inv_scroll = 0

        # Dialogue choice keys (1/2)
        if self.dialogue and self.dialogue.get("showing_choices"):
            for e in events:
                if e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_1, pygame.K_KP1):
                        self._handle_dialogue_choice(0)
                    elif e.key in (pygame.K_2, pygame.K_KP2):
                        self._handle_dialogue_choice(1)
            return None

        if self.equip_menu_active:
            self._handle_equip_events(events)
            return None

        if self.item_choice_active:
            for e in events:
                if e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_1, pygame.K_KP1) and len(self.item_choices) >= 1:
                        self._take_item(self.item_choices[0])
                    elif e.key in (pygame.K_2, pygame.K_KP2) and len(self.item_choices) >= 2:
                        self._take_item(self.item_choices[1])
                    elif e.key in (pygame.K_3, pygame.K_KP3) and len(self.item_choices) >= 3:
                        self._take_item(self.item_choices[2])
        return None

    def _use_hotbar_slot(self, n):
        hotbar = self.save.get("hotbar", [None] * 5)
        if n >= len(hotbar) or hotbar[n] is None:
            return
        key   = hotbar[n]
        items = self.save.get("items", [])
        if key not in items:
            return
        charges = self.save.get("item_charges", {})
        effects = self.save.get("active_effects", {})
        item    = ITEMS[key]
        c       = charges.get(key, item.get("charges", 1))
        if c <= 0:
            return
        if key == "invis_potion":
            effects["invis"] = item["duration"]
        elif key == "fire_potion":
            effects["fire_potion"] = item["duration"]
        elif key == "health_potion":
            heal = item.get("heal", 35)
            self.player.hp = min(self.player.hp_max, self.player.hp + heal)
            self.damage_numbers.add(self.player.x, self.player.y - 20,
                                    f"+{heal}", color_override=True,
                                    override_color=(80, 255, 120))
            sound.play("fountain")
        charges[key] = c - 1
        self.save["item_charges"]   = charges
        self.save["active_effects"] = effects

    def _take_item(self, key):
        item    = ITEMS[key]
        items   = self.save.setdefault("items", [])
        charges = self.save.setdefault("item_charges", {})
        if item["type"] == "passive":
            if key not in items:
                items.append(key)
        else:
            if key not in items:
                items.append(key)
            charges[key] = item.get("charges", 1)
        self.item_choice_active = False
        self.item_choices       = []
        room = self.floor_graph[self.current_pos]
        room["item_taken"] = True
        self.item_pedestal_pos = None
        sound.play("level_up")

    def _handle_campfire_action(self):
        room = self.floor_graph[self.current_pos]
        if room["type"] != "rest":
            return
        sp = self.player
        if not sp.alive:
            return
        # Ground item pickup takes priority
        if self.nearby_ground_item is not None:
            self._pickup_ground_item(self.nearby_ground_item)
            return
        if self.rest_campfire_pos is None:
            self.rest_campfire_pos = (sp.x, sp.y)
            room["campfire_pos"]   = self.rest_campfire_pos
            sound.play("level_up")
        elif not self.rest_campfire_used:
            dist = math.hypot(sp.x - self.rest_campfire_pos[0],
                              sp.y - self.rest_campfire_pos[1])
            if dist < 60:
                heal = sp.hp_max - sp.hp
                sp.hp = sp.hp_max
                self.rest_campfire_used = True
                room["campfire_used"]   = True
                self.rest_message_timer = 180
                self.dream_touched      = True
                if heal > 0:
                    self.damage_numbers.add(sp.x, sp.y - 20, f"+{int(heal)}",
                                            color_override=True, override_color=(80, 255, 120))
                sound.play("fountain")

    def _award_exp(self, enemy):
        from effects import DamageNumber
        # ── EXP ────────────────────────────────────────────────────────
        exp = getattr(enemy, "exp_value", 10)
        if self.dream_touched:
            exp = max(1, exp // 2)
        self.save["exp"] = self.save.get("exp", 0) + exp
        kl = (140, 120, 50) if self.dream_touched else (200, 170, 60)
        self.damage_numbers.numbers.append(
            DamageNumber(enemy.x, enemy.y - 42, f"+{exp} XP", kl, large=False))
        # ── GOLD ───────────────────────────────────────────────────────
        gold = 0
        if enemy.type == "boss":
            lo, hi = enemy.bdef.get("gold_range", (30, 60))
            gold = random.randint(lo, hi)
        elif hasattr(enemy, "edef"):
            chance = enemy.edef.get("gold_chance", 0)
            if chance > 0 and random.random() < chance:
                lo, hi = enemy.edef.get("gold_range", (3, 8))
                gold = random.randint(lo, hi)
        if gold > 0:
            self.ground_items.append({
                "pos":       (enemy.x + random.randint(-12, 12), enemy.y + random.randint(-12, 12)),
                "key":       "gold_bag",
                "amount":    gold,
                "picked_up": False,
            })
        # ── LOOT ITEM (e.g. Rusted Key) ────────────────────────────────
        if hasattr(enemy, "edef"):
            loot_key = enemy.edef.get("loot_item")
            if loot_key:
                self.ground_items.append({
                    "pos":       (enemy.x, enemy.y),
                    "key":       loot_key,
                    "picked_up": False,
                })

    def _handle_f_key(self):
        room = self.floor_graph[self.current_pos]
        if self.nearby_chest:
            self._open_chest()
            return
        if self.nearby_ground_item is not None:
            self._pickup_ground_item(self.nearby_ground_item)
            return
        if room["type"] == "npc":
            self._handle_npc_interaction(room)
            return
        self._handle_campfire_action()

    def _handle_npc_interaction(self, room):
        """Override in subclass for NPC-specific dialogue and actions."""
        pass

    def _start_dialogue(self, speaker, lines, choices=None):
        self.dialogue = {
            "speaker":         speaker,
            "lines":           lines,
            "line_idx":        0,
            "char_pos":        0,
            "char_tick":       0,
            "choices":         choices,
            "showing_choices": False,
        }

    def _advance_dialogue(self):
        d = self.dialogue
        if not d or d["showing_choices"]:
            return
        line = d["lines"][d["line_idx"]]
        if d["char_pos"] < len(line):
            d["char_pos"] = len(line)
            return
        if d["line_idx"] < len(d["lines"]) - 1:
            d["line_idx"] += 1
            d["char_pos"] = 0
            d["char_tick"] = 0
        else:
            if d["choices"]:
                d["showing_choices"] = True
            else:
                self.dialogue = None

    def _update_dialogue(self):
        d = self.dialogue
        if not d or d["showing_choices"]:
            return
        line = d["lines"][d["line_idx"]]
        if d["char_pos"] < len(line):
            d["char_tick"] += 1
            if d["char_tick"] >= 2:
                d["char_tick"] = 0
                d["char_pos"] += 1

    def _handle_dialogue_choice(self, idx):
        d = self.dialogue
        if not d or not d.get("showing_choices"):
            return
        choices = d.get("choices", [])
        if idx < len(choices):
            action = choices[idx].get("action")
            self.dialogue = None
            if callable(action):
                action()

    def _draw_dialogue(self):
        d = self.dialogue
        if not d:
            return
        bx, by = 20, SCREEN_H - 130
        bw, bh = SCREEN_W - 40, 110
        bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
        bg.fill((10, 10, 15, 215))
        self.screen.blit(bg, (bx, by))
        pygame.draw.rect(self.screen, (100, 90, 70), (bx, by, bw, bh), 2)
        t = self.font_m.render(d["speaker"], True, (220, 185, 100))
        self.screen.blit(t, (bx + 12, by + 8))
        if not d["showing_choices"]:
            line    = d["lines"][d["line_idx"]]
            visible = line[:d["char_pos"]]
            t = self.font_s.render(visible, True, (220, 215, 200))
            self.screen.blit(t, (bx + 12, by + 36))
            typing_done = (d["char_pos"] >= len(line))
            if not typing_done:
                prompt = "[F] Skip"
            elif d["line_idx"] < len(d["lines"]) - 1:
                prompt = "[F] Continue"
            else:
                prompt = "[F] Continue" if d.get("choices") else "[F] Done"
            pt = self.font_s.render(prompt, True, (140, 130, 110))
            self.screen.blit(pt, (bx + bw - pt.get_width() - 12, by + bh - 22))
        else:
            colors = [(220, 200, 120), (180, 100, 80)]
            for i, ch in enumerate(d.get("choices", [])):
                kl = colors[i] if i < len(colors) else (180, 180, 180)
                t  = self.font_s.render(f"[{i + 1}]  {ch['text']}", True, kl)
                self.screen.blit(t, (bx + 12, by + 36 + i * 28))

    def _pickup_ground_item(self, ground_item):
        ground_item["picked_up"] = True
        self.nearby_ground_item  = None
        key = ground_item["key"]
        sp  = self.player
        if key == "gold_bag":
            amount = ground_item.get("amount", 1)
            self.save["gold"] = self.save.get("gold", 0) + amount
            from effects import DamageNumber
            self.damage_numbers.numbers.append(
                DamageNumber(sp.x, sp.y - 20, f"+{amount}g", (220, 185, 55), large=False))
            sound.play("level_up")
            return
        item    = ITEMS[key]
        items   = self.save.setdefault("items", [])
        charges = self.save.setdefault("item_charges", {})
        if key not in items:
            items.append(key)
            charges[key] = item.get("charges", 1)
        else:
            charges[key] = charges.get(key, 0) + item.get("charges", 1)
        self.damage_numbers.add(sp.x, sp.y - 20, item["name"],
                                color_override=True, override_color=item["color"])
        sound.play("level_up")

    def _open_chest(self):
        chest = self.chest
        chest["opened"]   = True
        self.nearby_chest = False
        cx, cy = chest["pos"]
        lo, hi = (15, 30) if chest["type"] == "wooden" else (40, 80)
        gold   = random.randint(lo, hi)
        self.ground_items.append({
            "pos":       (cx + random.randint(-15, 15), cy + random.randint(-10, 10)),
            "key":       "gold_bag",
            "amount":    gold,
            "picked_up": False,
        })
        if chest["type"] == "iron" and self.level_mgr.claim_floor_item():
            from items import pick_items
            candidates = pick_items(1, self.save.get("items", []))
            if candidates:
                self.ground_items.append({
                    "pos":       (cx + random.randint(-20, 20), cy + random.randint(-15, 15)),
                    "key":       candidates[0],
                    "picked_up": False,
                })
        sound.play("level_up")

    def _update_nearby_ground_item(self):
        sp   = self.player
        best = None
        best_dist = 55
        for gi in self.ground_items:
            if gi["picked_up"]:
                continue
            dist = math.hypot(sp.x - gi["pos"][0], sp.y - gi["pos"][1])
            if dist < best_dist:
                best_dist = dist
                best      = gi
        self.nearby_ground_item = best

        self.nearby_chest = (
            self.chest is not None
            and not self.chest["opened"]
            and math.hypot(sp.x - self.chest["pos"][0],
                           sp.y - self.chest["pos"][1]) < 55
        )

    # ── Equipment menu ───────────────────────────────────────────────────────

    def _inv_items(self):
        """Flat list of all inventory entries for the new equipment screen."""
        from weapons import WEAPONS, SHIELDS
        result = []
        for k in self.save.get("inventory_weapons", ["sword"]):
            result.append({"key": k, "cat": "Weapon", "data": WEAPONS.get(k, {})})
        for k in self.save.get("inventory_shields", []):
            result.append({"key": k, "cat": "Shield", "data": SHIELDS.get(k, {})})
        for k in self.save.get("items", []):
            if k in ITEMS:
                t = ITEMS[k]["type"]
                result.append({"key": k, "cat": t.title(), "data": ITEMS[k]})
        return result

    def _inv_equip_selected(self, slot):
        """Equip the currently highlighted item into the given slot (0=main, 1=off)."""
        items = self._inv_items()
        if not items:
            return
        self.inv_cursor = max(0, min(self.inv_cursor, len(items) - 1))
        entry = items[self.inv_cursor]
        cat   = entry["cat"]
        key   = entry["key"]
        if slot == 0 and cat == "Weapon":
            self.save["main_hand"] = key
            sound.play("level_up")
        elif slot == 1 and cat == "Shield":
            self.save["off_hand"] = key
            sound.play("level_up")
        elif slot == 0 and cat == "Active":
            active = [k for k in self.save.get("items", [])
                      if ITEMS[k]["type"] == "active"]
            if key in active:
                self.save["active_item_slot"] = active.index(key)
                sound.play("level_up")

    def _handle_equip_events(self, events):
        _SLOT_KEYS = {
            pygame.K_1: 0, pygame.K_KP1: 0,
            pygame.K_2: 1, pygame.K_KP2: 1,
            pygame.K_3: 2, pygame.K_KP3: 2,
            pygame.K_4: 3, pygame.K_KP4: 3,
            pygame.K_5: 4, pygame.K_KP5: 4,
        }
        items   = self._inv_items()
        n       = len(items)
        visible = 10
        for e in events:
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_UP:
                self.inv_cursor = max(0, self.inv_cursor - 1)
            elif e.key == pygame.K_DOWN:
                self.inv_cursor = min(max(0, n - 1), self.inv_cursor + 1)
            elif e.key in _SLOT_KEYS:
                slot_n = _SLOT_KEYS[e.key]
                if items and self.inv_cursor < len(items):
                    entry = items[self.inv_cursor]
                    if entry["cat"] == "Active":
                        hotbar = self.save.setdefault("hotbar", [None] * 5)
                        while len(hotbar) < 5:
                            hotbar.append(None)
                        hotbar[slot_n] = entry["key"]
                        sound.play("level_up")
                    elif entry["cat"] == "Weapon" and slot_n == 0:
                        self._inv_equip_selected(0)
                    elif entry["cat"] == "Shield" and slot_n == 1:
                        self._inv_equip_selected(1)
            elif e.key == pygame.K_e:
                if items and self.inv_cursor < len(items):
                    entry = items[self.inv_cursor]
                    if entry["cat"] == "Accessory":
                        self.save["accessory"] = entry["key"]
                        sound.play("level_up")
            elif e.key in (pygame.K_0, pygame.K_KP0):
                if items and self.inv_cursor < len(items):
                    cat = items[self.inv_cursor]["cat"]
                    if cat == "Weapon":
                        self.save["main_hand"] = None
                    elif cat == "Shield":
                        self.save["off_hand"] = None
                    elif cat == "Accessory":
                        self.save["accessory"] = None
                    else:
                        self.save["off_hand"] = None
                else:
                    self.save["off_hand"] = None
                sound.play("level_up")
            # Scroll to keep cursor visible
            if self.inv_cursor < self.inv_scroll:
                self.inv_scroll = self.inv_cursor
            elif self.inv_cursor >= self.inv_scroll + visible:
                self.inv_scroll = self.inv_cursor - visible + 1

    def _draw_equip_menu(self):
        from weapons import get_weapon, get_shield, combo_length

        # ── Full-screen dark overlay ──────────────────────────────────────────
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((8, 6, 4, 210))
        self.screen.blit(overlay, (0, 0))

        C_BG      = (18, 15, 12)
        C_PANEL   = (26, 22, 17)
        C_BORDER  = (55, 48, 36)
        C_SLOT    = (35, 30, 22)
        C_TEXT    = (220, 210, 185)
        C_DIM     = (110, 100, 80)
        C_GOLD    = (220, 185, 80)
        C_SEL     = (50, 44, 32)
        C_BODY    = (80, 68, 50)

        LEFT_W  = 230
        DIVIDER = LEFT_W + 8
        PAD     = 14

        # ── Left panel background ─────────────────────────────────────────────
        pygame.draw.rect(self.screen, C_PANEL, (0, 0, LEFT_W, SCREEN_H))
        pygame.draw.line(self.screen, C_BORDER, (LEFT_W, 0), (LEFT_W, SCREEN_H), 1)

        # "CHARACTER" header
        ht = self.font_s.render("CHARACTER", True, C_GOLD)
        self.screen.blit(ht, (LEFT_W // 2 - ht.get_width() // 2, PAD))

        # ── Character silhouette ──────────────────────────────────────────────
        cx = LEFT_W // 2
        fig_y = 70
        # Head
        pygame.draw.circle(self.screen, C_BODY, (cx, fig_y + 16), 14)
        pygame.draw.circle(self.screen, C_BORDER, (cx, fig_y + 16), 14, 1)
        # Body
        pygame.draw.rect(self.screen, C_BODY,
                         (cx - 18, fig_y + 32, 36, 44), border_radius=5)
        pygame.draw.rect(self.screen, C_BORDER,
                         (cx - 18, fig_y + 32, 36, 44), 1, border_radius=5)
        # Arms
        pygame.draw.rect(self.screen, C_BODY, (cx - 30, fig_y + 34, 12, 30), border_radius=3)
        pygame.draw.rect(self.screen, C_BODY, (cx + 18, fig_y + 34, 12, 30), border_radius=3)
        # Legs
        pygame.draw.rect(self.screen, C_BODY, (cx - 15, fig_y + 78, 12, 26), border_radius=3)
        pygame.draw.rect(self.screen, C_BODY, (cx + 3,  fig_y + 78, 12, 26), border_radius=3)

        # ── Equipment slots ───────────────────────────────────────────────────
        main_hand  = self.save.get("main_hand", "sword")
        off_hand   = self.save.get("off_hand")
        accessory  = self.save.get("accessory")

        def draw_slot(label, value, sy, hint):
            lt = self.font_s.render(label, True, C_DIM)
            self.screen.blit(lt, (PAD, sy))
            box_y = sy + 14
            pygame.draw.rect(self.screen, C_SLOT,
                             (PAD, box_y, LEFT_W - PAD * 2, 30), border_radius=4)
            pygame.draw.rect(self.screen, C_BORDER,
                             (PAD, box_y, LEFT_W - PAD * 2, 30), 1, border_radius=4)
            name_t = self.font_s.render(value or "—", True,
                                        C_GOLD if value else C_DIM)
            self.screen.blit(name_t, (PAD + 6, box_y + 7))
            kt = self.font_s.render(hint, True, (80, 75, 60))
            self.screen.blit(kt, (LEFT_W - PAD - kt.get_width(), box_y + 7))

        from weapons import WEAPONS, SHIELDS
        mh_name = WEAPONS.get(main_hand, {}).get("name", main_hand) if main_hand else None
        oh_name = SHIELDS.get(off_hand,  {}).get("name", off_hand)  if off_hand  else None
        ac_name = ITEMS.get(accessory,   {}).get("name", accessory) if accessory else None

        draw_slot("Main Hand",  mh_name, 192, "[1]")
        draw_slot("Off Hand",   oh_name, 254, "[2]")
        draw_slot("Accessory",  ac_name, 316, "[E]")

        # ── Right panel ───────────────────────────────────────────────────────
        rx      = DIVIDER + PAD
        rw      = SCREEN_W - rx - PAD
        inv_hdr = self.font_s.render("INVENTORY", True, C_GOLD)
        self.screen.blit(inv_hdr, (rx, PAD))

        items    = self._inv_items()
        visible  = 10
        row_h    = 28
        list_y   = 36
        stat_h   = 150
        list_h   = SCREEN_H - list_y - stat_h - 8

        # Clamp cursor
        if items:
            self.inv_cursor = max(0, min(self.inv_cursor, len(items) - 1))

        # Scroll
        if self.inv_cursor < self.inv_scroll:
            self.inv_scroll = self.inv_cursor
        elif self.inv_cursor >= self.inv_scroll + visible:
            self.inv_scroll = self.inv_cursor - visible + 1

        CAT_COLORS = {
            "Weapon": (180, 140, 80),
            "Shield": (100, 150, 200),
            "Active": (160, 220, 120),
            "Passive": (180, 130, 200),
        }

        for i, entry in enumerate(items[self.inv_scroll: self.inv_scroll + visible]):
            real_i  = i + self.inv_scroll
            ry      = list_y + i * row_h
            is_sel  = (real_i == self.inv_cursor)
            bg      = C_SEL if is_sel else C_PANEL
            pygame.draw.rect(self.screen, bg,
                             (rx - 4, ry, rw + 4, row_h - 2), border_radius=3)
            if is_sel:
                pygame.draw.rect(self.screen, C_GOLD,
                                 (rx - 4, ry, 2, row_h - 2))

            name_t = self.font_s.render(entry["data"].get("name", entry["key"]),
                                        True, C_TEXT if is_sel else C_DIM)
            self.screen.blit(name_t, (rx + 6, ry + 6))

            cat_kl = CAT_COLORS.get(entry["cat"], C_DIM)
            ct     = self.font_s.render(entry["cat"], True, cat_kl)
            self.screen.blit(ct, (rx + rw - ct.get_width() - 4, ry + 6))
            # Hotbar slot badge for active items
            if entry["cat"] == "Active":
                hb = self.save.get("hotbar", [])
                for si, hk in enumerate(hb):
                    if hk == entry["key"]:
                        bt = self.font_s.render(f"[{si+1}]", True, C_GOLD)
                        self.screen.blit(bt, (rx + rw - ct.get_width() - bt.get_width() - 10, ry + 6))
                        break

        # Divider between list and stats
        sep_y = list_y + visible * row_h + 4
        pygame.draw.line(self.screen, C_BORDER,
                         (rx - 4, sep_y), (SCREEN_W - PAD, sep_y), 1)

        # ── Stat block for selected item ──────────────────────────────────────
        sy = sep_y + 10
        if items:
            entry = items[self.inv_cursor]
            key   = entry["key"]
            cat   = entry["cat"]
            data  = entry["data"]

            name_t = self.font_m.render(data.get("name", key), True, C_GOLD)
            self.screen.blit(name_t, (rx, sy))
            sy += 22

            stats = []
            if cat == "Weapon":
                w = get_weapon(key)
                stats = [
                    f"Damage: {w['damage']:.0f}",
                    f"Reach: {w['reach']}    Combo: {combo_length(w)} hits",
                    f"Stamina: {w['stamina_cost']}",
                ]
                if w.get("can_block"):
                    stats.append(f"Block: {w['block_stamina']:.0f} stam  "
                                 f"Parry: {w['parry_window']}f")
            elif cat == "Shield":
                s = get_shield(key)
                if s:
                    stats = [
                        f"Block stamina: {s['stamina_cost']:.0f}",
                        f"Parry window: {s['parry_window']}f",
                    ]
            else:
                charges = self.save.get("item_charges", {})
                c = charges.get(key, data.get("charges", 1))
                stats = [f"Charges: {c}"]
                for line in data.get("description", "").split("\n"):
                    if line.strip():
                        stats.append(line.strip())

            for line in stats:
                lt = self.font_s.render(line, True, C_DIM)
                self.screen.blit(lt, (rx, sy))
                sy += 18

        # ── Key hints ─────────────────────────────────────────────────────────
        hints = "[↑↓] Navigate    [1] Main / Hotbar1    [2] Off Hand / Hotbar2    [3-5] Hotbar3-5    [E] Equip Accessory    [0] Unequip    [Tab/Esc] Close"
        ht2   = self.font_s.render(hints, True, (70, 65, 52))
        self.screen.blit(ht2, (rx, SCREEN_H - 18))

    # ═════════════════════════════════════════════════════════════════════════
    #  UPDATE
    # ═════════════════════════════════════════════════════════════════════════

    def _update(self, events):
        sp = self.player
        if not sp.alive:
            return

        if self.equip_menu_active:
            return

        if self.dialogue:
            self._update_dialogue()
            self.particles.update()
            self.damage_numbers.update()
            self.shake.update()
            return

        if self.transition_timer > 0:
            self.transition_timer -= 1
            if self.transition_timer == 0 and self._pending_room:
                direction, next_pos = self._pending_room
                self._pending_room  = None
                self._load_room(next_pos, direction=direction)
            return

        keys  = pygame.key.get_pressed()
        mouse = pygame.mouse.get_pos()
        block = (pygame.mouse.get_pressed()[2]
                 and sp._can_block()
                 and not sp.shield_broken
                 and sp.dodge_timer == 0
                 and sp.flinch_timer == 0)

        if not self.item_choice_active:
            sp.handle_events(events, block)
            sp.update(keys, mouse, int(self.cam_x), int(self.cam_y),
                      self.is_blocked, None, block)

        if getattr(sp, 'dodge_burst_pending', False):
            sp.dodge_burst_pending = False
            self.particles.dodge_burst(sp.x, sp.y)

        self._update_nearby_ground_item()
        self._update_dodge_trail()
        self._update_sword_hits()
        self._update_enemies(block)
        self._update_arrows(block)
        self._update_boss(block)
        self._check_room_clear()
        self._check_door_transition()
        self._check_fountain()
        self._check_item_pedestal()
        self._update_camera()

        self.cam_zoom += (self.cam_zoom_target - self.cam_zoom) * 0.15
        if abs(self.cam_zoom - 1.0) < 0.001:
            self.cam_zoom        = 1.0
            self.cam_zoom_target = 1.0

        if self.rest_message_timer > 0:
            self.rest_message_timer -= 1

        self.particles.update()
        self.damage_numbers.update()
        self.shake.update()

    def _update_dodge_trail(self):
        sp = self.player
        if sp.dodge_timer > 0:
            self.dodge_trail_timer -= 1
            if self.dodge_trail_timer <= 0:
                self.dodge_trail_timer = 3
                self.particles.dodge_trail(sp.x, sp.y)

    def _camera_punch(self, strength=1.06):
        self.cam_zoom_target = strength

    def _update_sword_hits(self):
        sp      = self.player
        sp.god_mode = self.god_mode
        targets = self.enemies + ([self.boss] if self.boss else [])
        dmg_mult = 20 if self.god_mode else 1

        # Charge hit detection
        if sp.charge_timer > 0:
            for target, damage, kb_nx, kb_ny in sp.charge_hits(targets):
                fire = sp.has_item("fire_damage") or sp.has_active_effect("fire_potion")
                dead = target.take_damage_swing(damage * dmg_mult, kb_nx, kb_ny)
                if fire and not getattr(target, 'burning_timer', 0) > 0:
                    target.burning_timer = 360
                    target.burning_tick  = 120
                angle = math.degrees(math.atan2(kb_ny, kb_nx))
                self.particles.sword_sparks(target.x, target.y, angle)
                self.particles.blood_splatter(target.x, target.y, angle)
                self.damage_numbers.add(target.x, target.y - 20, damage)
                self.freeze.start(3)
                self.shake.start(6, 10)
                self._camera_punch(1.05)
                sound.play("sword_hit")
                if dead:
                    self._award_exp(target)
                    self._on_enemy_death(target)
                    if target is self.boss:
                        self.boss = None
            return

        # Normal swing hit detection
        hits = sp.sword_hits(targets)

        from weapons import combo_step_data as _csd
        cur_swing = _csd(sp._weapon(), max(1, sp.combo_step))["swing_frames"] if sp.combo_step > 0 else 10
        if not hits and sp.combo_timer > 0 and sp.combo_timer == cur_swing - 1:
            sound.play("sword_miss")

        from weapons import is_finisher as _is_fin, combo_step_data as _csd2
        step_data = _csd2(sp._weapon(), max(1, sp.combo_step))
        hs = step_data.get("hitstop", 2)
        ss = step_data.get("shake_strength", 4)
        sd = step_data.get("shake_duration", 8)
        h_sq = step_data.get("hit_squash")

        for target, damage, kb_nx, kb_ny in hits:
            fire = sp.has_item("fire_damage") or sp.has_active_effect("fire_potion")
            dead = target.take_damage_swing(damage * dmg_mult, kb_nx, kb_ny, hitstop=hs, hit_squash=h_sq)
            if fire and not getattr(target, 'burning_timer', 0) > 0:
                target.burning_timer = 360
                target.burning_tick  = 120
            angle = math.degrees(math.atan2(kb_ny, kb_nx))
            self.particles.sword_sparks(target.x, target.y, angle)
            self.particles.blood_splatter(target.x, target.y, angle)
            self.damage_numbers.add(target.x, target.y - 20, damage)

            hit_is_finisher = (_is_fin(sp._weapon(), sp.combo_step) and not sp.is_dash_strike)
            is_boss_target  = target.type == "boss"

            if is_boss_target:
                self.freeze.start(max(hs, 6))
                self.shake.start(max(ss, 7), sd)
                self._camera_punch(1.05)
            else:
                self.freeze.start(hs)
                self.shake.start(ss, sd)
            if hit_is_finisher:
                self._camera_punch(1.07)

            sound.play("sword_hit")
            if dead:
                self._award_exp(target)
                self._on_enemy_death(target)
                if target is self.boss:
                    self.boss = None

    def _update_enemies(self, block):
        sp   = self.player
        fh   = math.degrees(math.atan2(sp.fy, sp.fx))
        dead = []
        # Group aggro — if one wakes, wake all in same group
        newly_aggroed = set()
        for e in self.enemies:
            if not e.aggro:
                dist = math.hypot(sp.x - e.x, sp.y - e.y)
                if dist < e.aggro_range or e.flinch_timer > 0:
                    newly_aggroed.add(e.group_id)
        if newly_aggroed:
            for e in self.enemies:
                if e.group_id in newly_aggroed and not e.aggro:
                    e.aggro    = True
                    e.sleeping = False
        for e in self.enemies:
            e.apply_separation(self.enemies)
            result = e.update(sp.x, sp.y, self.is_blocked, fh,
                              block, sp.flinch_cooldown)
            if result is None:
                continue
            attack_type = result[0]
            if attack_type == "melee":
                _, ax, ay, dmg = result
                dist = math.hypot(sp.x - e.x, sp.y - e.y)
                if dist < e.radius + 28:
                    self._enemy_hits_player(e, ax, ay, dmg, block, is_arrow=False)
            elif attack_type == "arrow":
                _, ax, ay, adx, ady, admg = result
                self.arrows.append(Arrow(ax, ay, adx, ady, admg))
            if e.hp <= 0:
                dead.append(e)
        for e in dead:
            if e in self.enemies:
                self._award_exp(e)
                self._on_enemy_death(e)

    def _update_boss(self, block):
        if not self.boss:
            return
        sp     = self.player
        fh     = math.degrees(math.atan2(sp.fy, sp.fx))
        result, phase2_trigger = self.boss.update(
            sp.x, sp.y, self.is_blocked, fh, block, sp.flinch_cooldown)

        if phase2_trigger:
            self.shake.start(14, 25)
            self.freeze.start(8)
            self._camera_punch(1.10)
            sound.play("phase2")
            for _ in range(30):
                angle = random.uniform(0, math.pi * 2)
                speed = random.uniform(2, 6)
                import effects as _fx
                self.particles.particles.append(
                    _fx.Particle(
                        self.boss.x, self.boss.y,
                        math.cos(angle) * speed, math.sin(angle) * speed,
                        (200, 40, 20), lifetime=40, radius=6, gravity=0.05))

        if (self.boss and self.boss.state == "charge_windup"
                and not getattr(self.boss, '_charge_warned', False)):
            self.boss._charge_warned = True
            self.shake.start(5, 8)
            self.flash.start(40)
            sound.play("finisher_charge")

        if self.boss and self.boss.state != "charge_windup":
            if hasattr(self.boss, '_charge_warned'):
                self.boss._charge_warned = False

        # Jump attack — lock target to player position at windup start
        if (self.boss and self.boss.state == "jump_windup"
                and not getattr(self.boss, '_jump_targeted', False)):
            self.boss._jump_targeted = True
            self.boss.jump_target_x = sp.x
            self.boss.jump_target_y = sp.y
            self.boss.jump_origin_x = self.boss.x
            self.boss.jump_origin_y = self.boss.y
            self.shake.start(4, 6)

        if self.boss and self.boss.state not in ("jump_windup", "jump_air", "jump_land"):
            self.boss._jump_targeted = False

        if result:
            attack_type = result[0]
            if attack_type in ("melee", "charge"):
                _, ax, ay, dmg = result
                dist = math.hypot(sp.x - self.boss.x, sp.y - self.boss.y)
                hit_range = (self.boss._atk["melee"]["reach"]
                             if attack_type == "melee"
                             else self.boss.radius + 40)
                if dist < hit_range:
                    self._enemy_hits_player(self.boss, ax, ay, dmg, block,
                                            is_arrow=False,
                                            knockback=KNOCKBACK * (2.0 if attack_type == "charge" else 1.0))
            elif attack_type == "jump_land":
                _, ax, ay, dmg = result
                land_r = self.boss._atk["jump"]["land_radius"]
                dist   = math.hypot(sp.x - ax, sp.y - ay)
                # Screen shake + camera punch on landing
                self.shake.start(16, 22)
                self._camera_punch(1.12)
                sound.play("boss_death")  # heavy impact sound
                # Dust particles at landing
                import effects as _fx
                for _ in range(20):
                    angle = random.uniform(0, math.pi * 2)
                    speed = random.uniform(2, 6)
                    self.particles.particles.append(
                        _fx.Particle(ax, ay,
                                     math.cos(angle) * speed, math.sin(angle) * speed,
                                     (180, 160, 120), lifetime=25, radius=5, gravity=0.15))
                if dist < land_r and sp.flinch_cooldown <= 0:
                    self._enemy_hits_player(self.boss, ax, ay, dmg, block,
                                            is_arrow=False, knockback=KNOCKBACK * 2.5)

        if self.boss and self.boss.state == "stamp_active":
            sa = self.boss._atk["stamp"]
            for ring in self.boss.shockwave_rings:
                if ring.get("hit_player"):
                    continue
                dist = math.hypot(sp.x - ring["x"], sp.y - ring["y"])
                if dist < sa["max_radius"] and sp.flinch_cooldown <= 0:
                    dmg = sa["damage"] * self.boss.damage_mult
                    self._enemy_hits_player(self.boss, ring["x"], ring["y"], dmg,
                                            block, is_arrow=False)
                    ring["hit_player"] = True

        if self.boss and self.boss.hp <= 0:
            self._award_exp(self.boss)
            self._on_enemy_death(self.boss)
            self.boss = None

    def _update_arrows(self, block):
        sp        = self.player
        to_remove = []
        for arrow in self.arrows:
            hit_wall = arrow.update(self.is_blocked)
            if hit_wall:
                to_remove.append(arrow)
                continue
            dist = math.hypot(sp.x - arrow.x, sp.y - arrow.y)
            if dist < 18:
                arrow_source  = math.degrees(math.atan2(-arrow.dy, -arrow.dx))
                player_facing = math.degrees(math.atan2(sp.fy, sp.fx))
                angle_to_arrow = abs(angle_diff(player_facing, arrow_source))
                if block and sp._can_block() and angle_to_arrow < 70 and not sp.shield_broken:
                    shield = sp._shield()
                    arrow_stam = shield.get("stamina_cost_arrow", STAMINA_SHIELD_ARROW) if shield else STAMINA_SHIELD_ARROW
                    result = sp.handle_block(arrow.x, arrow.y, arrow_stam, can_parry=False)
                    if result:
                        sound.play("shield_block")
                        self.particles.sword_sparks(sp.x, sp.y, arrow_source)
                        leak = arrow.damage * BLOCK_DAMAGE_THROUGH
                        if leak > 0 and sp.take_damage(leak, arrow.x, arrow.y):
                            self._player_got_hit(leak)
                    else:
                        if sp.take_damage(arrow.damage, arrow.x, arrow.y):
                            self._player_got_hit(arrow.damage)
                else:
                    if sp.take_damage(arrow.damage, arrow.x, arrow.y):
                        self._player_got_hit(arrow.damage)
                to_remove.append(arrow)
        for arrow in to_remove:
            if arrow in self.arrows:
                self.arrows.remove(arrow)

    def _enemy_hits_player(self, enemy, from_x, from_y, damage, block,
                           is_arrow=False, knockback=None):
        sp = self.player
        if block and sp._can_block() and not sp.shield_broken:
            player_facing = math.degrees(math.atan2(sp.fy, sp.fx))
            attack_angle  = math.degrees(math.atan2(from_y - sp.y, from_x - sp.x))
            angle_to_hit  = abs(angle_diff(player_facing, attack_angle))
            if angle_to_hit < 75:
                is_boss = hasattr(enemy, 'bdef')
                result = sp.handle_block(from_x, from_y, can_parry=not is_boss)
                if result == "parry":
                    self._on_parry(enemy)
                    return
                elif result == "block":
                    sound.play("shield_block")
                    self.particles.sword_sparks(sp.x, sp.y,
                        math.degrees(math.atan2(sp.y - from_y, sp.x - from_x)))
                    leak = damage * BLOCK_DAMAGE_THROUGH
                    if leak > 0 and sp.take_damage(leak, from_x, from_y):
                        self._player_got_hit(leak)
                    return
        if self.save.get("accessory") == "edrics_chain":
            damage = damage * 0.85
        if knockback is not None:
            knx, kny = normalize(sp.x - from_x, sp.y - from_y)
            sp.flinch_dx = knx * knockback
            sp.flinch_dy = kny * knockback
        if sp.take_damage(damage, from_x, from_y):
            self._player_got_hit(damage)

    def _player_got_hit(self, damage):
        sp = self.player
        self.damage_numbers.add(sp.x, sp.y - 20, damage, is_player_damage=True)
        self.shake.start(8, 14)
        self.freeze.start(4)
        self.flash.start(90)
        self._camera_punch(1.06)
        sound.play("player_hit")

    def _on_parry(self, enemy):
        sp      = self.player
        stats   = sp._block_stats()
        stagger = stats[3] if stats else 60

        knx, kny = normalize(enemy.x - sp.x, enemy.y - sp.y)
        kb = KNOCKBACK * getattr(enemy, 'edef', {}).get("kb_mult", 1.0)
        enemy.flinch_timer = stagger
        enemy.flinch_dx    = knx * kb
        enemy.flinch_dy    = kny * kb

        if hasattr(enemy, 'wolf_state') and enemy.wolf_state in ("dash", "windup"):
            enemy.wolf_state = "recovery"
            enemy.wolf_timer = 40

        angle = math.degrees(math.atan2(sp.y - enemy.y, sp.x - enemy.x))
        self.particles.sword_sparks(sp.x, sp.y, angle)
        self.particles.sword_sparks(sp.x, sp.y, angle + 30)
        self.shake.start(5, 10)
        self.freeze.start(6)
        self._camera_punch(1.05)
        sound.play("shield_block")

    def _check_room_clear(self):
        room = self.floor_graph[self.current_pos]
        if room["cleared"]:
            return
        if not self.enemies and self.boss is None:
            room["cleared"] = True
            if room["type"] == "boss":
                self.floor_portal_open = True
                sound.play("level_up")
            self.shake.start(4, 10)

    def _check_door_transition(self):
        if self.transition_timer > 0 or self._pending_room:
            return
        room = self.floor_graph[self.current_pos]
        if not room["cleared"]:
            return

        sp        = self.player
        tx        = int(sp.x // TILE)
        ty        = int(sp.y // TILE)
        neighbors = room["neighbors"]

        trigger = None
        if "W" in neighbors and tx <= 1:
            trigger = ("W", neighbors["W"])
        elif "E" in neighbors and tx >= self.map_w - 2:
            trigger = ("E", neighbors["E"])
        elif "N" in neighbors and ty <= 1:
            trigger = ("N", neighbors["N"])
        elif "S" in neighbors and ty >= self.map_h - 2:
            trigger = ("S", neighbors["S"])

        if trigger:
            self.transition_timer = 18
            self._pending_room    = trigger

        if self.floor_portal_open and room["type"] == "boss":
            cx = self.map_w // 2 * TILE + TILE // 2
            cy = self.map_h // 2 * TILE + TILE // 2
            if math.hypot(sp.x - cx, sp.y - cy) < 48:
                self.level_mgr.next_floor()
                self.save["highest_floor"] = max(
                    self.save.get("highest_floor", 0), self.level_mgr.floor_num - 1)
                save_game(self.save)
                self._generate_floor(first=False)

    def _check_fountain(self):
        if not self.fountain_pos or self.fountain_used:
            return
        sp   = self.player
        dist = math.hypot(sp.x - self.fountain_pos[0], sp.y - self.fountain_pos[1])
        if dist < 40:
            heal = min(40, sp.hp_max - sp.hp)
            if heal > 0:
                sp.hp += heal
                self.damage_numbers.add(sp.x, sp.y - 20, f"+{int(heal)}",
                                        color_override=True, override_color=(80, 255, 120))
                sound.play("fountain")
            self.fountain_used = True
            self.floor_graph[self.current_pos]["fountain_used"] = True

    def _check_item_pedestal(self):
        if not self.item_pedestal_pos or self.item_choice_active:
            return
        sp   = self.player
        dist = math.hypot(sp.x - self.item_pedestal_pos[0],
                          sp.y - self.item_pedestal_pos[1])
        if dist < 50:
            self.item_choices       = pick_items(3, self.save.get("items", []),
                                                 self.save.get("item_charges", {}))
            self.item_choice_active = True

    def _update_camera(self):
        sp       = self.player
        target_x = sp.x - SCREEN_W / 2
        target_y = sp.y - SCREEN_H / 2
        max_cx   = self.map_w * TILE - SCREEN_W
        max_cy   = self.map_h * TILE - SCREEN_H
        target_x = max(0, min(target_x, max_cx))
        target_y = max(0, min(target_y, max_cy))
        self.cam_x += (target_x - self.cam_x) * 0.12
        self.cam_y += (target_y - self.cam_y) * 0.12

    # ═════════════════════════════════════════════════════════════════════════
    #  DRAWING
    # ═════════════════════════════════════════════════════════════════════════

    def _draw(self):
        ox, oy = self.shake.update()
        zoom   = self.cam_zoom
        cam_x  = int(self.cam_x) + ox
        cam_y  = int(self.cam_y) + oy

        if zoom != 1.0:
            render_surf = pygame.Surface((SCREEN_W, SCREEN_H))
            self._draw_world(render_surf, cam_x, cam_y)
            scaled_w = int(SCREEN_W * zoom)
            scaled_h = int(SCREEN_H * zoom)
            scaled   = pygame.transform.scale(render_surf, (scaled_w, scaled_h))
            bx = (SCREEN_W - scaled_w) // 2
            by = (SCREEN_H - scaled_h) // 2
            self.screen.fill((0, 0, 0))
            self.screen.blit(scaled, (bx, by))
        else:
            self._draw_world(self.screen, cam_x, cam_y)

        self._draw_hud()
        self._draw_minimap()
        if self.equip_menu_active:
            self._draw_equip_menu()
        if self.item_choice_active:
            self._draw_item_choice()
        if self.room_intro_timer > 0:
            self._draw_room_intro()
            self.room_intro_timer -= 1
        if not self.player.alive:
            self._draw_death_screen()
        self._draw_dialogue()

    def _draw_world(self, surface, cam_x, cam_y):
        sp    = self.player
        block = (pygame.mouse.get_pressed()[2]
                 and sp._can_block()
                 and not sp.shield_broken
                 and sp.dodge_timer == 0
                 and sp.flinch_timer == 0)

        surface.fill(C_BG)
        self._draw_tiles(surface, cam_x, cam_y)
        self._draw_rest_room_objects(surface, cam_x, cam_y)
        self._draw_npc_room_objects(surface, cam_x, cam_y)
        self._draw_ground_items(surface, cam_x, cam_y)
        self.particles.draw(surface, cam_x, cam_y)

        for e in self.enemies:
            e.draw(surface, cam_x, cam_y)
        if self.boss:
            self.boss.draw(surface, cam_x, cam_y)
        for arrow in self.arrows:
            arrow.draw(surface, cam_x, cam_y)
        sp.draw(surface, cam_x, cam_y, block)

        self._draw_decorations(surface, cam_x, cam_y)
        self.damage_numbers.draw(surface, cam_x, cam_y)
        self.flash.draw(surface)

    def _draw_hud(self):
        sp = self.player

        hp_w = 180
        hp_r = max(0, sp.hp / sp.hp_max)
        pygame.draw.rect(self.screen, (60, 20, 20),  (10, 10, hp_w, 18))
        pygame.draw.rect(self.screen, (220, 60, 60), (10, 10, int(hp_w * hp_r), 18))
        pygame.draw.rect(self.screen, (255, 120, 120), (10, 10, hp_w, 18), 1)
        t = self.font_s.render(f"HP  {int(sp.hp)}/{int(sp.hp_max)}", True, (255, 200, 200))
        self.screen.blit(t, (14, 12))

        st_w  = 180
        st_r  = max(0, sp.stamina / sp.stamina_max)
        st_kl = (255, 200, 50) if sp.shield_broken else (80, 200, 120)
        pygame.draw.rect(self.screen, (20, 50, 30),   (10, 32, st_w, 12))
        pygame.draw.rect(self.screen, st_kl,           (10, 32, int(st_w * st_r), 12))
        pygame.draw.rect(self.screen, (120, 220, 160), (10, 32, st_w, 12), 1)
        if sp.shield_broken:
            t = self.font_s.render("SHIELD BROKEN", True, (255, 120, 50))
            self.screen.blit(t, (14, 34))

        # ── Hotbar (slots 1-5) ────────────────────────────────────────────────
        hotbar  = self.save.get("hotbar", [None] * 5)
        charges = self.save.get("item_charges", {})
        inv_items = self.save.get("items", [])
        slot_w, slot_h = 52, 36
        hb_x = 10
        hb_y = 50
        for i in range(5):
            key  = hotbar[i] if i < len(hotbar) else None
            sx   = hb_x + i * (slot_w + 4)
            item = ITEMS.get(key) if key and key in inv_items else None
            bg   = (40, 35, 25) if item else (25, 22, 16)
            pygame.draw.rect(self.screen, bg, (sx, hb_y, slot_w, slot_h),
                             border_radius=4)
            border = item["color"] if item else (55, 50, 38)
            pygame.draw.rect(self.screen, border, (sx, hb_y, slot_w, slot_h),
                             1, border_radius=4)
            # Slot number
            nt = self.font_s.render(str(i + 1), True, (90, 82, 62))
            self.screen.blit(nt, (sx + 3, hb_y + 2))
            if item:
                c    = charges.get(key, item.get("charges", 1))
                name = item["name"][:7]
                kt   = self.font_s.render(name, True, item["color"])
                ct   = self.font_s.render(f"x{c}", True,
                                          (255, 100, 80) if c == 0 else (200, 190, 160))
                self.screen.blit(kt, (sx + slot_w // 2 - kt.get_width() // 2, hb_y + 10))
                self.screen.blit(ct, (sx + slot_w // 2 - ct.get_width() // 2, hb_y + 22))

        step = sp.combo_step
        weapon = sp._weapon()
        from weapons import combo_length as _cl
        n_combo = _cl(weapon)
        if step > 0 or sp.finisher_windup > 0:
            dots = []
            for i in range(1, n_combo + 1):
                if i < step:
                    dots.append("\u25cf")
                elif i == step and sp.finisher_windup > 0:
                    dots.append("\u25ce")
                elif i == step:
                    dots.append("\u25c9")
                else:
                    dots.append("\u25cb" if sp.combo_window > 0 else "\u00b7")
            kl = (255, 220, 100) if sp.combo_window > 0 else (120, 100, 60)
            t  = self.font_m.render("  ".join(dots), True, kl)
            self.screen.blit(t, (SCREEN_W // 2 - t.get_width() // 2, SCREEN_H - 38))

        if self.god_mode:
            t = self.font_s.render("★ GOD MODE", True, (255, 215, 0))
            self.screen.blit(t, (SCREEN_W - t.get_width() - 10, 10))

        if sp.has_active_effect("invis"):
            t = self.font_s.render("\u25cf INVULNERABLE", True, (100, 200, 255))
            self.screen.blit(t, (SCREEN_W - t.get_width() - 10, 10 if not self.god_mode else 28))

        room          = self.floor_graph[self.current_pos]
        combat_rooms  = [p for p, r in self.floor_graph.items() if r["type"] == "combat"]
        visited_combat = sum(1 for p in combat_rooms if self.floor_graph[p]["visited"])
        label = self.level_mgr.description(visited_combat, len(combat_rooms))
        t = self.font_s.render(label, True, (180, 200, 180))
        self.screen.blit(t, (SCREEN_W - t.get_width() - 10, SCREEN_H - 24))

        if self.boss:
            bw    = 400
            bx    = SCREEN_W // 2 - bw // 2
            by    = SCREEN_H - 52
            ratio = max(0, self.boss.hp / self.boss.hp_max)
            kl_b  = (220, 60, 60)
            pygame.draw.rect(self.screen, (50, 20, 20), (bx, by, bw, 20))
            pygame.draw.rect(self.screen, kl_b,         (bx, by, int(bw * ratio), 20))
            pygame.draw.rect(self.screen, (200, 160, 120), (bx, by, bw, 20), 2)
            bname = self.boss.bdef["name"]
            label = f"\u2620  {bname}  \u2620"
            t = self.font_s.render(label, True, (220, 180, 120))
            self.screen.blit(t, (SCREEN_W // 2 - t.get_width() // 2, by - 18))

        items_passive = [k for k in inv_items if ITEMS[k]["type"] == "passive"]
        for i, key in enumerate(items_passive):
            item = ITEMS[key]
            t    = self.font_s.render(f"\u25cf {item['name']}", True, item["color"])
            self.screen.blit(t, (SCREEN_W - t.get_width() - 10, 30 + i * 18))

        if self.rest_message_timer > 0:
            alpha = min(255, self.rest_message_timer * 8)
            t = self.font_m.render("Rested.", True, (160, 220, 140))
            t.set_alpha(alpha)
            self.screen.blit(t, (SCREEN_W // 2 - t.get_width() // 2, SCREEN_H // 2 - 80))

        exp_val  = self.save.get("exp", 0)
        gold_val = self.save.get("gold", 0)
        t = self.font_s.render(f"XP  {exp_val:,}", True, (190, 160, 55))
        self.screen.blit(t, (10, SCREEN_H - 42))
        t = self.font_s.render(f"G   {gold_val:,}", True, (220, 185, 55))
        self.screen.blit(t, (10, SCREEN_H - 24))

        if self.dream_touched:
            t = self.font_s.render("\u25c6 Dream-touched  \u2013 lessons do not hold", True, (120, 100, 155))
            self.screen.blit(t, (10, SCREEN_H - 60))

    def _draw_minimap(self):
        room_size = 10; gap = 3; padding = 8
        positions = list(self.floor_graph.keys())
        if not positions:
            return
        min_gx = min(p[0] for p in positions); max_gx = max(p[0] for p in positions)
        min_gy = min(p[1] for p in positions); max_gy = max(p[1] for p in positions)
        cols  = max_gx - min_gx + 1; rows = max_gy - min_gy + 1
        map_w = cols * (room_size + gap) - gap + padding * 2
        map_h = rows * (room_size + gap) - gap + padding * 2
        ox    = SCREEN_W - map_w - 10
        oy    = SCREEN_H - map_h - 40

        bg = pygame.Surface((map_w, map_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 120))
        self.screen.blit(bg, (ox, oy))

        for pos, room in self.floor_graph.items():
            gx, gy = pos
            rx = ox + padding + (gx - min_gx) * (room_size + gap)
            ry = oy + padding + (gy - min_gy) * (room_size + gap)
            if not room["visited"]:
                pygame.draw.rect(self.screen, (50, 50, 50),
                                 (rx, ry, room_size, room_size))
                continue
            if room["type"] == "boss":       kl = (220, 60, 60)
            elif room["type"] == "rest":     kl = (60, 180, 120)
            elif room["cleared"]:            kl = (80, 120, 80)
            else:                            kl = (160, 160, 80)
            pygame.draw.rect(self.screen, kl, (rx, ry, room_size, room_size))
            if pos == self.current_pos:
                pygame.draw.rect(self.screen, (255, 255, 255),
                                 (rx, ry, room_size, room_size), 2)

    def _draw_item_choice(self):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))

        t = self.font_m.render("Choose an item  [1 / 2 / 3]", True, (220, 200, 120))
        self.screen.blit(t, (SCREEN_W // 2 - t.get_width() // 2, 80))

        card_w, card_h = 200, 220
        total_w = len(self.item_choices) * (card_w + 20) - 20
        start_x = SCREEN_W // 2 - total_w // 2

        for i, key in enumerate(self.item_choices):
            item = ITEMS[key]
            cx   = start_x + i * (card_w + 20)
            cy   = SCREEN_H // 2 - card_h // 2

            pygame.draw.rect(self.screen, (40, 35, 30),
                             (cx, cy, card_w, card_h), border_radius=8)
            pygame.draw.rect(self.screen, item["color"],
                             (cx, cy, card_w, card_h), 2, border_radius=8)

            rarity_kl = RARITY_COLOR.get(item["rarity"], (160, 160, 160))
            rt = self.font_s.render(RARITY_NAME.get(item["rarity"], ""), True, rarity_kl)
            self.screen.blit(rt, (cx + card_w // 2 - rt.get_width() // 2, cy + 10))

            pygame.draw.circle(self.screen, item["color"],
                               (cx + card_w // 2, cy + 70), 28)
            pygame.draw.circle(self.screen, item["color_dim"],
                               (cx + card_w // 2, cy + 70), 28, 3)

            nt = self.font_m.render(item["name"], True, (240, 230, 210))
            self.screen.blit(nt, (cx + card_w // 2 - nt.get_width() // 2, cy + 108))

            for j, line in enumerate(item["description"].split("\n")):
                dt = self.font_s.render(line, True, (180, 170, 150))
                self.screen.blit(dt, (cx + card_w // 2 - dt.get_width() // 2,
                                      cy + 138 + j * 18))

            ht = self.font_m.render(f"[{i+1}]", True, (220, 200, 100))
            self.screen.blit(ht, (cx + card_w // 2 - ht.get_width() // 2,
                                  cy + card_h - 30))

    def _draw_room_intro(self):
        alpha = min(255, self.room_intro_timer * 6)
        room  = self.floor_graph[self.current_pos]
        if room["type"] == "boss":
            text = "\u2694  BOSS  \u2694"; kl = (255, 80, 40)
        elif room["type"] == "rest":
            text = "Rest Room";      kl = (80, 200, 140)
        else:
            text = self.level_mgr.description(); kl = (200, 200, 160)
        t = self.font_g.render(text, True, kl)
        t.set_alpha(alpha)
        self.screen.blit(t, (SCREEN_W // 2 - t.get_width() // 2, SCREEN_H // 2 - 40))

    def _draw_death_screen(self):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))
        t1 = self.font_g.render("You have fallen...", True, (220, 60, 60))
        t2 = self.font_m.render("Press R to restart",
                                True, (180, 140, 140))
        self.screen.blit(t1, (SCREEN_W // 2 - t1.get_width() // 2, SCREEN_H // 2 - 60))
        self.screen.blit(t2, (SCREEN_W // 2 - t2.get_width() // 2, SCREEN_H // 2 + 10))
        keys = pygame.key.get_pressed()
        if keys[pygame.K_r]:
            # Consumables (active items) persist through death; passive items are lost
            self.dream_touched = False
            kept = [k for k in self.save.get("items", []) if ITEMS[k]["type"] in ("active", "accessory")]
            self.save["items"]        = kept
            self.save["item_charges"] = {k: v for k, v in
                                         self.save.get("item_charges", {}).items()
                                         if k in kept}
            self.save["active_effects"] = {"invis": 0, "fire_potion": 0}
            save_game(self.save)
            self.level_mgr = LevelManager()
            self.player    = None
            self._generate_floor(first=True)
