# lab.py - Combat lab: one clearing to practise and tune fights.  Start: python main.py --lab
# Change a number in weapons.py, enemy_defs.py, boss_defs.py or stance.py, restart, feel the difference.
import math, random, pygame
import graphics, sound
from constants import *
from entities import Enemy, Boss
from forest import ForestScene
from map_gen import generate_forest
from weapons import WEAPONS, equip_weapon

SPAWN_KEYS = {pygame.K_1: "wolf", pygame.K_2: "ranged", pygame.K_3: "melee",
              pygame.K_4: "iron_warden", pygame.K_5: "boss"}

HELP = [
    "1 wolf  2 archer  3 swordsman",
    "4 Iron Warden  5 bear  6 clear",
    "7 weapon  8 left hand  Tab gear",
    "9 slow motion  0 endless health",
    "P play every sound   H hide this",
    "",
    "Left          combo",
    "Right         block, parry on flash",
    "  (hammer)    hold: heavy blow",
    "Right + left  special attack",
    "  (light)     one slow stab",
    "TWO LIGHT WEAPONS: right = leaping",
    "  stab, right again = flurry",
    "Shift sprint  + left: lunge",
    "Space         dodge",
]
if NEW_ART:
    HELP += ["T  stranger / knight with cape"]
KNIGHT = {"head": "iron_helm", "body": "plate_armor", "cloak": "travel_cloak"}


SOUND_PAUSE = 62        # frames between two sounds when you play them all


class CombatLab(ForestScene):
    def __init__(self, screen, clock, save):
        self.slow, self.endless, self.show_help = False, False, True
        self.falls = 0
        self.info  = ""
        self.tour, self.tour_wait = [], 0       # sounds still to play, for P
        super().__init__(screen, clock, save)
        self.room_intro_timer = 0

    def _generate_floor(self, first=True):
        self.dream_touched = False
        self.start_pos = self.current_pos = (0, 0)
        room = {"type": "combat", "size": "medium", "cleared": True, "visited": True, "neighbors": {},
                "doors": set(), "enemy_config": [], "damage_mult": 1.0, "chest": None,
                "map_data": generate_forest(set(), clear_center=True)}
        self.floor_graph = {(0, 0): room}
        self._load_room((0, 0), first=first)

    def _spawn(self, kind):
        sp = self.player
        for _ in range(200):
            a, d = random.uniform(0, math.tau), random.randint(190, 300)
            x, y = sp.x + math.cos(a) * d, sp.y + math.sin(a) * d
            tx, ty = int(x // TILE), int(y // TILE)
            if not any(self.is_blocked(tx + i, ty + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                break
        else:
            x, y = self.map_w * TILE / 2, self.map_h * TILE / 2
        if kind == "boss":
            self.boss = Boss(x, y)
        else:
            e = Enemy(x, y, kind)
            e.aggro, e.sleeping = True, False
            e.attack_cooldown   = random.randint(30, 70)
            self.enemies.append(e)

    def _next_weapon(self):
        keys = list(WEAPONS)
        now  = self.save.get("main_hand", "sword")
        equip_weapon(self.save, keys[(keys.index(now) + 1) % len(keys)] if now in keys else keys[0])
        self.player._stop_move()

    def _next_off_hand(self):
        """Nothing, the shield, and with a light weapon also a second one."""
        light = [k for k, w in WEAPONS.items() if w["class"] == "light"]
        keys  = [None, "wooden_shield"] + (light if self.save.get("main_hand") in light else [])
        now   = self.save.get("off_hand")
        self.save["off_hand"] = keys[(keys.index(now) + 1) % len(keys)] if now in keys else None
        self.player._stop_move()

    def _handle_events(self, events):
        rest = []
        for e in events:
            if e.type != pygame.KEYDOWN or self.equip_menu_active:
                rest.append(e)
            elif e.key in SPAWN_KEYS:    self._spawn(SPAWN_KEYS[e.key])
            elif e.key == pygame.K_6:    self.enemies, self.boss, self.arrows = [], None, []
            elif e.key == pygame.K_7:    self._next_weapon()
            elif e.key == pygame.K_8:
                self._next_off_hand()
            elif e.key == pygame.K_9:    self.slow = not self.slow
            elif e.key == pygame.K_0:    self.endless = not self.endless
            elif e.key == pygame.K_p:    self._sound_tour()
            elif e.key == pygame.K_t and NEW_ART:
                self.save["armor"] = {} if self.save.get("armor") == KNIGHT else dict(KNIGHT)
                graphics.set_outfit(self.save["armor"])
                while graphics.preload_step():          # a short wait now, no hitches in the fight
                    pass
            elif e.key == pygame.K_h:    self.show_help = not self.show_help
            else:
                rest.append(e)
        return super()._handle_events(rest)

    def _sound_tour(self):
        """Play every sound twice in a row, with its name on screen. P again stops it."""
        self.tour = [] if self.tour else [name for name in sound.SOUNDS for _ in range(2)]
        self.tour_wait = 0
        self.info = ""

    def _update_tour(self):
        self.tour_wait -= 1
        if self.tour_wait <= 0:
            name = self.tour.pop(0)
            sound.play(name)
            self.info      = f"SOUND  {name}"
            self.tour_wait = SOUND_PAUSE * (2 if name in ("boss_death", "phase2", "quake") else 1)

    def _land_hit(self, target, damage, nx, ny, data):
        hp, stance = target.hp, target.stance.value
        super()._land_hit(target, damage, nx, ny, data)
        self.info = f"{hp - target.hp:.0f} damage   stance -{stance - target.stance.value:.0f}   {target.last_reaction}"

    def _update(self, events):
        if self.slow:
            self.clock.tick(FPS // 3)
        super()._update(events)
        if self.tour:
            self._update_tour()
        sp = self.player
        if self.endless:
            sp.hp = sp.hp_max
        elif not sp.alive:                  # get back up instead of the death screen
            self.falls += 1
            sp.hp      = sp.hp_max
            sp.flinch_cooldown = 120
            self.flash.start(200)

    def _draw_hud(self):
        super()._draw_hud()
        weapon = WEAPONS[self.save.get("main_hand", "sword")]["name"]
        second = self.player._off_weapon()
        shield = f" + {second['name']}" if second else " + shield" if self.player._shield() else ""
        lines  = [weapon + shield, f"Falls: {self.falls}", self.info]
        if NEW_ART:
            lines.append(f"{self.clock.get_fps():.0f} fps")
        lines += [name for name, on in (("SLOW MOTION", self.slow), ("ENDLESS HEALTH", self.endless)) if on]
        for i, text in enumerate(lines):
            self.screen.blit(self.font_s.render(text, True, (232, 214, 170)), (10, 78 + i * 17))
        if self.show_help:
            box = pygame.Surface((334, len(HELP) * 17 + 12), pygame.SRCALPHA)
            box.fill((14, 18, 26, 150))
            for i, text in enumerate(HELP):
                box.blit(self.font_s.render(text, True, (206, 212, 220)), (8, 6 + i * 17))
            self.screen.blit(box, (SCREEN_W - box.get_width() - 10, 30))
