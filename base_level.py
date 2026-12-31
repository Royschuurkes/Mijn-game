# base_level.py - Shared level logic for all level types
# Subclass this and implement the abstract methods to create a new level.
import math, random, time, pygame
from constants import *
from entities import Player, Enemy, Boss, Arrow, STABS, normalize, angle_diff
from effects import Particle, ScreenShake, FreezeFrames, ParticleSystem, DamageNumberSystem, HitFlash, Blood
from level_manager import LevelManager, generate_floor_graph, OPPOSITE
from items import ITEMS, RARITY_COLOR, RARITY_NAME, pick_items
from armor import ARMOR, ARMOR_COLOR, armor_mod, chest_pool, owns_armor
from equip_menu import EquipMenu
from shots import ShotRules, draw_on_body
from weapons import MARK_DAMAGE, MARK_STANCE, reach
import graphics
import puppet
import sound

MAX_ATTACKERS = 2       # enemies that may attack at the same moment, the rest circles around


def pulse_color(base, highlight, t, speed=0.08):
    f = (math.sin(t * speed) + 1) / 2
    return tuple(int(base[i] + (highlight[i] - base[i]) * f) for i in range(3))


class BaseLevel(EquipMenu, ShotRules):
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
        self.dream_touched   = False
        self.late_events     = []       # clicks and keys pressed during a freeze frame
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

    def _draw_light(self, surface, cam_x, cam_y):
        """Level-specific lighting, drawn over the world. Override in subclass."""
        pass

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
            self.player.dodges          = self.player.dodge_max
            self.player.flinch_cooldown = 0

        self.arrows             = []
        self._clear_shots()
        self.shake              = ScreenShake()
        self.freeze             = FreezeFrames()
        self.particles          = ParticleSystem()
        self.damage_numbers     = DamageNumberSystem()
        self.flash              = HitFlash()
        self.bursts             = []
        self.scars              = []        # cracks in the ground
        self.blood              = Blood()
        self.dodge_trail_timer  = 0
        self.transition_timer   = 0
        self._pending_room      = None
        self.room_intro_timer   = 2 * FPS
        self.floor_portal_open  = False
        self.cam_zoom           = 1.0

        self.level_mgr.room_type = room["type"]

        self.enemies            = []
        self.boss               = None
        self.corpses            = []
        self.campfire_positions = []
        self.equip_menu_active  = False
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
        tilemap, trees, spawn_positions, get_tile = room["map_data"]
        self.tilemap         = tilemap
        self.trees           = trees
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

            if self.freeze.update():        # the world stands still, but keep what you press
                self.late_events += [e for e in events
                                     if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN)]
                self._draw()
                pygame.display.flip()
                continue

            self._update(self.late_events + events)
            self.late_events = []
            self._draw()
            pygame.display.flip()
            self.tick += 1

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
        self.corpses.append(enemy.corpse())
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
            armor_key = enemy.edef.get("loot_armor")
            if armor_key and not owns_armor(self.save, armor_key):
                self._drop_armor(armor_key, enemy.x + 26, enemy.y + 8)

    def _drop_armor(self, key, x, y):
        self.ground_items.append({"pos": (x, y), "key": key, "picked_up": False})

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
        if key in ARMOR:
            if not owns_armor(self.save, key):
                self.save.setdefault("inventory_armor", []).append(key)
            self.damage_numbers.add(sp.x, sp.y - 20, f"{ARMOR[key]['name']}  [Tab]",
                                    color_override=True, override_color=ARMOR_COLOR)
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
        if chest["type"] == "iron":
            # Skip armor that already lies somewhere on this floor
            lying = {gi["key"] for room in self.floor_graph.values()
                     for gi in room.get("ground_items", []) if not gi["picked_up"]}
            pool  = [k for k in chest_pool(self.save) if k not in lying]
            if pool:
                self._drop_armor(random.choice(pool), cx, cy + 26)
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

        sp.targets = self.enemies + ([self.boss] if self.boss else [])
        if not self.item_choice_active:
            sp.handle_events(events)
            sp.update(keys, mouse, int(self.cam_x), int(self.cam_y), self.is_blocked)
        block = sp.blocking

        if getattr(sp, 'dodge_burst_pending', False):
            sp.dodge_burst_pending = False
            self.particles.dodge_burst(sp.x, sp.y)

        self._update_nearby_ground_item()
        self._update_dodge_trail()
        self._update_sword_hits()
        self._update_shots()
        self._flying_bodies()
        self._update_enemies(block)
        self._update_arrows(block)
        self._update_boss(block)
        self._push_apart()
        self.blood.update()
        for e in self.enemies + ([self.boss] if self.boss else []):
            e.jolt.update()
            e.animate()
        self.corpses = [c for c in self.corpses if c.update(self.is_blocked)]
        self._check_room_clear()
        self._check_door_transition()
        self._check_fountain()
        self._check_item_pedestal()
        self._update_camera()

        self.cam_zoom += (1.0 - self.cam_zoom) * 0.15
        if self.cam_zoom - 1.0 < 0.004:
            self.cam_zoom = 1.0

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
        """Jump a little closer, then glide back."""
        self.cam_zoom = max(self.cam_zoom, strength)

    def _update_sword_hits(self):
        sp      = self.player
        sp.god_mode = self.god_mode
        targets = list(self.enemies)
        if self.boss and self.boss.state != "jump_air":     # out of reach while it is in the air
            targets.append(self.boss)

        if sp.dust:                         # kicks off or lands hard
            self.bursts.append(graphics.Rubble(sp.x - sp.fx * 8, sp.y - sp.fy * 8, int(12 * sp.dust), 0.5))
            self.shake.kick(-sp.fx, -sp.fy, 7 * sp.dust)
            sp.dust = 0
        wave = sp.move if sp.swing_timer and "wave" in sp.move else None
        if wave:
            far = reach(sp._striking(), wave)
            if sp.move_age == 0:
                self._gust(wave, far)
            self._sweep_arrows(far, wave["tolerance"])
        for hit in sp.sword_hits(targets):
            self._land_hit(*hit, sp.blow)
        if sp.landed:
            sp.landed = False
            self._quake(sp)
        if sp.slammed:
            sp.slammed = False
            self._ground_breaks(*sp.blast_spot(), sp.move["blast"], 0.6 + sp.power * 0.4)

    def _land_hit(self, target, damage, nx, ny, data, shot=None):
        """One blow lands on one target: damage, reaction, and everything you see and hear.
        shot: the arrow, spark or fire that did it, see shots.py. None = the weapon in his hand."""
        sp      = self.player
        swing   = sp.swing_timer > 0 and not shot
        heavy   = shot.heavy if shot else swing and sp.big_move
        magic   = shot and shot.kind not in ("arrow", "bolt", "rain") or "wave" in data
        ambush  = swing and sp.ambush
        crit    = target.broken or ambush
        if ambush and target is not self.boss:      # the bear only stops for a parry or a broken stance
            target.ambushed()
        damage *= target.damage_factor(heavy)
        impact, stance = shot.power if shot else sp.hit_power()
        marked  = target.marked and swing and sp.move.get("hand") == 1
        if marked:
            damage, stance = damage + MARK_DAMAGE, stance + MARK_STANCE
        if shot and not getattr(target, "aggro", True):     # whoever is shot from afar wakes the others
            for e in self.enemies:
                if e.group_id == target.group_id:
                    e.aggro, e.sleeping = True, False
        hitstop = data.get("hitstop", 2)
        dead    = target.take_damage_swing(damage * (20 if self.god_mode else 1), nx, ny, hitstop=hitstop,
                                           hit_squash=data.get("hit_squash"), impact=impact, stance=stance,
                                           knockback=data.get("knockback", 1.0))
        if sp.has_item("fire_damage") or sp.has_active_effect("fire_potion"):
            if not target.burning_timer > 0:
                target.burning_timer = 360
                target.burning_tick  = 120

        sp.gain_stance(stance * STANCE_PER_HIT)     # pressing on restores your defence

        angle    = math.degrees(math.atan2(ny, nx))
        reaction = target.last_reaction
        armored  = getattr(target, "edef", {}).get("armored")
        clank    = armored and reaction == "none" and not dead
        if armored and not magic:
            self.particles.sword_sparks(target.x, target.y, angle)
        self._jolt(target, nx, ny, impact, clank, dead, swing)
        if marked:
            self._burst_mark(target, nx, ny)
        if not magic and (clank or impact >= 2):            # steel lights up the dark for a moment
            self._light_flash(target.x, target.y, (96, 92, 70), 20 + 8 * min(4, int(impact)), 7)
        if magic:                           # no edge: it burns and throws
            if dead or impact >= 3:
                self.blood.spray(target.x, target.y, angle, impact, 60, 20)
        elif clank:                         # it bounces off the armor
            self.particles.sword_sparks(target.x, target.y, angle + 180)
            sound.play("armor_clank")
        else:
            blunt = not shot and (sp._weapon()["class"] == "two-handed" or "blunt" in data)
            stab  = shot or sp.move["anim"] in STABS
            if not blunt or "blunt" not in data or dead:        # a kick or the wood of a staff does not cut
                self._bleed(target, angle, impact, 14 if stab else 55 if blunt else 26, dead, swing)
            if not blunt and not shot:
                sound.play("hit_stab" if stab else "hit_blade")
            if blunt or ambush or impact >= 3:
                sound.play("hit_heavy")
        if swing and "loads" in data:       # the blow with the stock hooks the string
            sp.load()
        self.damage_numbers.add(target.x, target.y - 20, f"{int(damage)}!" if crit else damage,
                                color_override=crit, override_color=(255, 160, 60))

        is_boss = target is self.boss
        if dead:                            # the last blow counts double
            hitstop += 3
        self.freeze.start(max(hitstop, 5) if is_boss and not shot else hitstop)
        target.rattle = hitstop + 2
        big = impact >= 3
        cut = angle                         # the line follows the blade, not the push
        if swing and sp._side():
            cut = angle + sp._side() * (60 if sp.move["anim"] in ("rise", "cut") else 85)
        for turn in () if magic else (-45, 45) if swing and sp.move["anim"] == "cross" else (0,):
            self.bursts.append(graphics.Slice(target.x, target.y, cut + turn, 58 if big else 26 if impact < 2 else 42, heavy=big))
        self.shake.kick(nx, ny, 3 + 4 * impact if swing else 1 + 2 * impact if shot else 6)
        self.shake.start(data.get("shake_strength", 4), data.get("shake_duration", 8))
        if is_boss and not shot or (swing and sp._is_finisher()) or shot and shot.heavy and impact >= 3:
            self._camera_punch(1.06)
        if crit and heavy:
            self.bursts.append(graphics.Burst(target.x, target.y, 90, (255, 190, 90)))
        if reaction == "break" and not dead:
            self._stance_broken(target)
        if dead:
            self._award_exp(target)
            self._on_enemy_death(target)
            if is_boss:
                self.boss = None

    def _light_flash(self, x, y, color, radius=40, frames=8):
        """Short burst of light. A level with darkness shows it."""

    def _bleed(self, target, angle, impact, spread, dead, swing=True):
        """Blood flies the way the blow goes: a stab is a thin jet, a hammer makes a mess."""
        sp, force = self.player, impact + (0.6 if target.broken else 0)
        if swing and sp.swing_timer > 0 and sp._side(): # a sweep takes it along to the side
            angle += sp._side() * 35
        height = 34 if target is self.boss else 20
        for turn in (-40, 40) if swing and sp.move and sp.move["anim"] == "cross" else (0,):
            self.blood.spray(target.x, target.y, angle + turn, force, spread, height)
        if dead:                                        # and all around him
            self.blood.spray(target.x, target.y, angle, force + 1.5, 120, height)

    def _jolt(self, target, nx, ny, impact, clank, dead, swing=True):
        """Both bodies feel a blow: the one that is hit bends with it, and yours is stopped by it."""
        far = 3 if clank else (6, 11, 16, 20)[min(3, int(impact) - 1)] + (4 if dead else 0)
        far *= 0.6 if target is self.boss else 1.0
        target.jolt.kick(nx * far, ny * far)
        if swing and self.player.swing_timer > 0:
            back = (0.8 + 0.7 * impact) * (1.8 if clank else 1)
            self.player.body.push(-nx * back, -ny * back)

    def _ground_breaks(self, x, y, size, force):
        """A heavy weapon hits the earth: cracks, flying clods and a shock."""
        self.scars.append(graphics.Crack(x, y, size + 14))
        self.bursts.append(graphics.Rubble(x, y, int(8 + 12 * force), 0.7 + 0.5 * force))
        self.shake.start(int(8 + 7 * force), 14)

    SLAM_DAMAGE = 12        # launched into a tree or into another enemy

    def _flying_bodies(self):
        """Who is launched does damage: against a tree, or to everyone in the way."""
        for e in self.enemies:
            if not e.flying:
                continue
            ahead = (e.x + e.flinch_dx * 1.5, e.y + e.flinch_dy * 1.5)
            r     = e.radius
            tree  = any(self.is_blocked(int((ahead[0] + ox) // TILE), int((ahead[1] + oy) // TILE))
                        for ox in (-r, r) for oy in (-r, r))
            other = next((o for o in self.enemies if o is not e and not o.flying and not o.hyper_armor
                          and math.hypot(o.x - e.x, o.y - e.y) < e.radius + o.radius + 8), None)
            if not tree and not other:
                continue
            nx, ny = normalize(e.flinch_dx, e.flinch_dy)
            for v in (e, other):                        # both feel it, and both stop flying
                if v and v.hp > 0:
                    v.hp -= self.SLAM_DAMAGE
                    v.hit_flash, v.rattle = 6, 6
                    v.jolt.kick(nx * 12, ny * 12)
                    self.blood.spray(v.x, v.y, math.degrees(math.atan2(ny, nx)), 1.5, 70)
                    self.damage_numbers.add(v.x, v.y - 20, self.SLAM_DAMAGE)
            if other:
                other._cancel_attack()
                other._push("stagger", nx, ny)
                other.last_reaction = "stagger"
            e.flinch_dx, e.flinch_dy = -nx * 1.5, -ny * 1.5
            e.last_reaction = "slammed"
            self.bursts.append(graphics.Slice(e.x, e.y, math.degrees(math.atan2(ny, nx)) + 90, 30, heavy=True))
            self.bursts.append(graphics.Rubble(e.x, e.y, 6, 0.7))
            self.freeze.start(4)
            self.shake.start(7, 10)
            sound.play("slam")

    def _quake(self, sp):
        """The two-handed leap comes down."""
        self.bursts.append(graphics.Quake(sp.x, sp.y, sp.move["blast"]))
        self._ground_breaks(sp.x, sp.y, sp.move["blast"], 1.4)
        self._light_flash(sp.x, sp.y, (128, 112, 80), 72, 14)
        self.shake.start(16, 22)
        self._camera_punch(1.10)
        sound.play("quake")
        for _ in range(18):
            a, v = random.uniform(0, math.tau), random.uniform(2, 6)
            self.particles.particles.append(Particle(sp.x, sp.y, math.cos(a) * v, math.sin(a) * v,
                                                     (180, 160, 120), lifetime=25, radius=5, gravity=0.15))

    def _stance_broken(self, target):
        self.bursts.append(graphics.Burst(target.x, target.y, 120, (255, 226, 110)))
        self.freeze.start(10)
        self.shake.start(8, 14)
        self._camera_punch(1.08)
        sound.play("stance_break")

    def _update_enemies(self, block):
        sp   = self.player
        fh   = math.degrees(math.atan2(sp.fy, sp.fx))
        dead = []
        sight = armor_mod(self.save, "aggro")
        for e in self.enemies:
            e.aggro_range = e.edef["aggro_range"] * sight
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
            e.may_attack = e.attacking or sum(o.attacking for o in self.enemies) < MAX_ATTACKERS
            result = e.update(sp.x, sp.y, self.is_blocked, fh,
                              block, sp.flinch_cooldown)
            if e.hp <= 0:                       # burned, or smashed into something
                dead.append(e)
                continue
            if result is None:
                continue
            attack_type = result[0]
            if attack_type == "melee":
                _, ax, ay, dmg = result
                dist = math.hypot(sp.x - e.x, sp.y - e.y)
                if dist < e.edef.get("hit_range", e.radius + 28):
                    self._enemy_hits_player(e, ax, ay, dmg, block, is_arrow=False)
            elif attack_type == "arrow":
                _, ax, ay, adx, ady, admg = result
                self.arrows.append(Arrow(ax, ay, adx, ady, admg))
        for e in dead:
            if e in self.enemies:
                self._award_exp(e)
                self._on_enemy_death(e)

    def _push_apart(self):
        """Bodies are solid: you cannot stand inside an enemy. Dodges and leaps do pass through."""
        sp = self.player
        if sp.dodge_timer > 0 or sp.airborne or sp.shadowed:
            return
        for e in self.enemies + ([self.boss] if self.boss else []):
            if getattr(e, "wolf_state", "") == "dash" or getattr(e, "state", "") in ("charge", "jump_air"):
                continue
            dx, dy  = sp.x - e.x, sp.y - e.y
            dist    = math.hypot(dx, dy)
            overlap = sp.RADIUS + e.radius - 2 - dist
            if overlap <= 0:
                continue
            nx, ny = (dx / dist, dy / dist) if dist > 0 else (-sp.fx, -sp.fy)
            share  = 1.0 if e.radius > 16 else 0.5      # heavy enemies do not give way
            sp._move(nx * overlap * share, ny * overlap * share, self.is_blocked)
            e._move(-nx * overlap * (1 - share), -ny * overlap * (1 - share), self.is_blocked)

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
            sound.play("growl")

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
                self.boss.hit_kind = attack_type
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
                sound.play("quake")
                self._ground_breaks(ax, ay, land_r, 1.4)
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
                                            is_arrow=False, knockback=KNOCKBACK * 2.5, can_parry=False)

        if self.boss and self.boss.state == "stamp_active":
            sa = self.boss._atk["stamp"]
            for ring in self.boss.shockwave_rings:
                if ring.get("hit_player"):
                    continue
                dist = math.hypot(sp.x - ring["x"], sp.y - ring["y"])
                if dist < sa["max_radius"] and sp.flinch_cooldown <= 0:
                    dmg = sa["damage"] * self.boss.damage_mult
                    self._enemy_hits_player(self.boss, ring["x"], ring["y"], dmg,
                                            block, is_arrow=False, can_parry=False)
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
                if angle_to_arrow < 70 and self._guard(arrow.damage, arrow.x, arrow.y, can_parry=False):
                    pass
                elif sp.take_damage(arrow.damage, arrow.x, arrow.y):
                    self.blood.spray(sp.x, sp.y, math.degrees(math.atan2(arrow.dy, arrow.dx)), 1, 16)
                    self._player_got_hit(arrow.damage)
                to_remove.append(arrow)
        for arrow in to_remove:
            if arrow in self.arrows:
                self.arrows.remove(arrow)

    def _enemy_hits_player(self, enemy, from_x, from_y, damage, block,
                           is_arrow=False, knockback=KNOCKBACK, can_parry=True):
        sp = self.player
        # A quick tap is enough for a parry, you don't have to keep the button down
        if block or sp.parry_timer > 0:
            player_facing = math.degrees(math.atan2(sp.fy, sp.fx))
            attack_angle  = math.degrees(math.atan2(from_y - sp.y, from_x - sp.x))
            angle_to_hit  = abs(angle_diff(player_facing, attack_angle))
            if angle_to_hit < 75:
                result = self._guard(damage, from_x, from_y, can_parry)
                if result == "parry":
                    self._on_parry(enemy)
                if result:
                    return
        if self.save.get("accessory") == "edrics_chain":
            damage = damage * 0.85
        if sp.take_damage(damage, from_x, from_y, knockback):
            self.blood.spray(sp.x, sp.y, math.degrees(math.atan2(sp.y - from_y, sp.x - from_x)), 1.6, 34)
            self._player_got_hit(damage)

    def _guard(self, damage, from_x, from_y, can_parry):
        """A blow meets the player's guard. Returns what came of it, False without a guard."""
        sp = self.player
        if damage <= 0 or sp.flinch_cooldown > 0:
            return False
        reduction = (sp._block_stats() or {}).get("reduction", 0)
        result    = sp.handle_block(damage, from_x, from_y, can_parry)
        if result in ("block", "broken"):
            sound.play("block_wood" if sp._shield() else "block_metal")
            self.particles.sword_sparks(sp.x, sp.y, math.degrees(math.atan2(sp.y - from_y, sp.x - from_x)))
            self._chip_damage(damage * (1 - reduction), from_x, from_y)
        if result == "broken":
            self._stance_broken(sp)
        return result

    def _chip_damage(self, leak, from_x, from_y):
        """What still gets through a block."""
        sp = self.player
        if leak > 0 and sp.take_damage(leak, from_x, from_y, blocked=True):
            self.damage_numbers.add(sp.x, sp.y - 20, leak * armor_mod(self.save, "damage_taken"),
                                    is_player_damage=True)
            self.shake.start(4, 6)
            self.freeze.start(2)

    def _player_got_hit(self, damage):
        sp = self.player
        damage *= armor_mod(self.save, "damage_taken")
        self.damage_numbers.add(sp.x, sp.y - 20, damage, is_player_damage=True)
        self.shake.start(8, 14)
        self.freeze.start(4)
        self.flash.start(90)
        self._camera_punch(1.06)
        sound.play("player_hit")

    def _on_parry(self, enemy):
        sp      = self.player
        stagger = sp._block_stats()["stagger"]
        nx, ny  = normalize(enemy.x - sp.x, enemy.y - sp.y)
        broke   = enemy.parried(stagger, nx, ny)

        angle = math.degrees(math.atan2(-ny, -nx))
        self.particles.sword_sparks(sp.x, sp.y, angle)
        self.particles.sword_sparks(sp.x, sp.y, angle + 30)
        self.bursts.append(graphics.Burst(sp.x + nx * 22, sp.y + ny * 22, 70, (255, 250, 220)))
        self._light_flash(sp.x + nx * 22, sp.y + ny * 22, (144, 144, 128), 64, 14)
        self.shake.start(6, 10)
        self.freeze.start(8)
        self._camera_punch(1.06)
        sound.play("parry")
        if broke:
            self._stance_broken(enemy)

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

    load = 0.0              # milliseconds the last picture took

    def _draw(self):
        start  = time.perf_counter()
        ox, oy = self.shake.update()
        zoom   = self.cam_zoom
        cam_x  = int(self.cam_x) + ox
        cam_y  = int(self.cam_y) + oy

        if zoom != 1.0:
            if not hasattr(self, "zoom_surf"):
                self.zoom_surf = pygame.Surface((SCREEN_W, SCREEN_H)).convert()
            self._draw_world(self.zoom_surf, cam_x, cam_y)
            middle = pygame.Rect(0, 0, int(SCREEN_W / zoom), int(SCREEN_H / zoom))    # enlarge only what stays in view
            middle.center = (SCREEN_W // 2, SCREEN_H // 2)
            pygame.transform.scale(self.zoom_surf.subsurface(middle), (SCREEN_W, SCREEN_H), self.screen)
        else:
            self._draw_world(self.screen, cam_x, cam_y)
        self.load = (time.perf_counter() - start) * 1000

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

        surface.fill(C_BG)
        self._draw_tiles(surface, cam_x, cam_y)
        self._draw_rest_room_objects(surface, cam_x, cam_y)
        self._draw_npc_room_objects(surface, cam_x, cam_y)
        self._draw_ground_items(surface, cam_x, cam_y)
        self.particles.draw(surface, cam_x, cam_y)

        self.scars = [c for c in self.scars if c.draw(surface, cam_x, cam_y)]
        self.blood.draw_ground(surface, cam_x, cam_y, graphics.FEET)
        for corpse in self.corpses:
            corpse.draw(surface, cam_x, cam_y)
        if self.boss:
            self.boss.draw_ground_effects(surface, cam_x, cam_y)
        self._draw_shot_ground(surface, cam_x, cam_y)

        near = pygame.Rect(cam_x, cam_y, *surface.get_size()).inflate(180, 180)
        puppet.plan([e.body for e in self.enemies + [self.boss] * bool(self.boss) + self.corpses if near.collidepoint(e.x, e.y)], self.load)
        # Sorted by depth: whoever stands lower on screen is in front
        queue = self._tall_objects(surface, cam_x, cam_y)
        for e in self.enemies + ([self.boss] if self.boss else []):
            shift = 0
            if getattr(e, "rattle", 0) > 0:             # trembles under the blow, also while time stands still
                e.rattle -= 1
                shift = (3 if e.rattle % 2 else -3)
            queue.append((e.y + graphics.FEET, lambda e=e, shift=shift: e.draw(surface, cam_x + shift, cam_y)))
            if e.stuck or e.marked:
                queue.append((e.y + graphics.FEET + 0.1, lambda e=e, shift=shift: draw_on_body(surface, e, cam_x + shift, cam_y)))
        queue.append((sp.y + graphics.FEET, lambda: sp.draw(surface, cam_x, cam_y)))
        for _, draw in sorted(queue, key=lambda q: q[0]):
            draw()
        self.blood.draw_air(surface, cam_x, cam_y, graphics.FEET)
        for arrow in self.arrows:
            arrow.draw(surface, cam_x, cam_y)
        self._draw_shots(surface, cam_x, cam_y)
        self.bursts = [b for b in self.bursts if b.draw(surface, cam_x, cam_y)]

        self._draw_light(surface, cam_x, cam_y)
        if sp.alive:
            sp.draw_status(surface, cam_x, cam_y)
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

        # ── Hotbar (slots 1-5) ────────────────────────────────────────────────
        hotbar  = self.save.get("hotbar", [None] * 5)
        charges = self.save.get("item_charges", {})
        inv_items = self.save.get("items", [])
        slot_w, slot_h = 52, 36
        hb_x = 10
        hb_y = 34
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
            stance = self.boss.stance
            part   = (self.boss.state_timer / self.boss.bdef["broken_frames"] if self.boss.broken
                      else stance.value / stance.max)
            pygame.draw.rect(self.screen, (46, 40, 30), (bx, by + 23, bw, 6))
            pygame.draw.rect(self.screen, (255, 226, 110) if self.boss.broken else (196, 172, 120),
                             (bx, by + 23, int(bw * part), 6))
            bname = self.boss.bdef["name"]
            label = bname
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
