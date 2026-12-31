# entities.py - Player, Enemy, Boss, Arrow
import math, random
from functools import partial
import pygame
from constants import *
from weapons import get_weapon, get_shield, off_weapon, pair, reach, GUARD_STAB
from stance import Stance, reaction, REACTIONS, UNSHAKEABLE, BROKEN_DAMAGE, BROKEN_DAMAGE_HEAVY
from enemy_defs import get_enemy
from boss_defs import get_boss
from armor import armor_mod, armor_add
from character import ANIMS, COILS, SLASH
import graphics
import puppet
from effects import Jolt
from shots import Shot, Zone, ARCANE, WITCH
import sound


GLINT_LEAD = 20         # frames between the parry flash and the blow: time to see it and react


def normalize(x, y):
    l = math.hypot(x, y)
    return (x / l, y / l) if l else (0.0, 0.0)


def angle_diff(a, b):
    d = (b - a) % 360
    if d > 180: d -= 360
    return d


def ease_out(t):
    return 1 - (1 - t) ** 2


def ease_in_out(t):
    return t * t * (3 - 2 * t)


def swing_ease(t):
    """Fast through the middle and still moving at the end, so the follow-through takes over smoothly."""
    return t * (0.8 + t * (0.9 - 0.7 * t))


def lerp(a, b, t):
    return a + (b - a) * t


SIDE = {"sweep_right": 1, "spin": 1, "sweep_left": -1, "rise": -1, "cut": 1}     # which way the blade travels
TILT = {"rise": 1, "cut": -1}                               # diagonal: the blade climbs or falls along the way


STABS = ("stab", "stabl", "thrust", "pounce", "poke")                # with the point

# Where a bow, crossbow, wand or staff points: (angle, pitch) before the shot, and as it goes off
POINT = {"shoot": ((0, 90), (0, 90)), "loft": ((0, 142), (0, 142)), "hop": ((0, 82), (0, 100)), "kick": ((30, 60), (40, 50)),
         "aim": ((0, 0), (-4, 16)), "bash": ((-20, 50), (-160, 10)), "poke": ((20, 60), (0, 6)),
         "cast": ((45, 100), (-4, 6)), "castl": ((-45, 100), (4, 6)), "gust": ((-80, 30), (40, 8)), "gustl": ((80, 30), (-40, 8)),
         "invoke": ((0, 92), (0, 24)), "hurl": ((24, 122), (-6, 28)), "plant": ((0, 90), (0, 92))}


def power_ease(t):
    """A blow with weight: it has to get going, then whips through and is still moving at the end."""
    return t * (0.2 + t * (2.1 - 1.3 * t))


# ══════════════════════════════════════════════════════════════════════════════
#  PLAYER
# ══════════════════════════════════════════════════════════════════════════════

class Player:
    RADIUS        = 13
    ATTACK_BUFFER = 14      # a click this many frames too early still counts
    DODGE_BUFFER  = 9
    BLOCK_BUFFER  = 8
    OPENER        = 10      # frames after a dodge in which a click still gives a lunge
    TOGETHER      = 10      # left and right within this many frames count as pressed together
    CHARGE_MIN    = 8       # shortest charge
    CHARGE_WAIT   = 50      # frames you can hold a full charge
    COMBO_KEEP    = 48      # frames after a swing starts before the combo begins again
    PARRY_RETRY   = 26      # frames before another parry: mashing does not work
    COIL          = 25      # degrees the blade is drawn back further during a windup
    FOLLOW        = 9       # frames a swing runs on after it can no longer hit, only for show
    FOLLOW_ARC    = 42      # ... and how many degrees further
    SETTLE        = 8       # frames to come back to rest after that
    CRANK         = 3       # how much faster a crossbow loads when you click
    PERFECT       = 13      # frames after the flash in which a drawn bow gives a perfect shot
    AIM_CONE      = 45      # your step adapts to enemies this many degrees around your aim

    def __init__(self, x, y, save):
        self.x = float(x); self.y = float(y)
        self.fx = 0.0; self.fy = -1.0
        self.save   = save
        self.hp     = get_max_hp(save)
        self.hp_max = get_max_hp(save)

        # Dodge slots: used one at a time, they come back when you stop dodging for a moment
        self.dodges              = self.dodge_max
        self.dodge_refill        = 0        # frames until the next slot returns
        self.dodge_timer         = 0
        self.dodge_cooldown      = 0
        self.dodge_dx            = 0.0
        self.dodge_dy            = 0.0
        self.dodge_burst_pending = False
        self.no_dodge_flash      = 0        # you tried to dodge without a slot

        # Your own stance: blocking wears it down, landing blows restores it
        self.stance     = Stance(PLAYER_STANCE, delay=STANCE_DELAY, regen=STANCE_REGEN)
        self.stun_timer = 0                 # stance broken: helpless for a moment

        self.sprinting  = False

        # Damage / flinch
        self.flinch_timer    = 0
        self.flinch_cooldown = 0
        self.flinch_dx       = 0.0
        self.flinch_dy       = 0.0
        self.hit_flash_timer = 0

        # The move being made. It goes: charging or windup -> swing -> recover
        self.move         = None            # move data from weapons.py
        self.kind         = "combo"         # "combo", "guard" (stab from behind a block), "charged", "special", "lunge",
                                            # or "rush"
        self.queue        = []              # moves that follow by themselves: the rest of a rush
        self.combo_step   = 0               # last combo hit made, 0 = start again
        self.combo_keep   = 0
        self.charging     = 0               # frames charged so far
        self.power        = 0.0             # 0..1, how far the move was charged
        self.windup       = 0
        self.swing_timer  = 0
        self.swing_total  = 0
        self.move_age     = 99              # frames since the swing started
        self.recover      = 0               # frames until the next move can start
        self.step_in      = 0.0             # forward speed of the current swing
        self.chained      = False           # this move follows straight on another one
        self.arc_from     = 0.0             # angle where the current sweep started
        self.targets      = []              # everything you can hit, set by the level
        self.blades       = {1: [18.0, -38.0, 1.0], -1: [-18.0, -38.0, 1.0]}     # angle and pitch each weapon is shown at, and how even
        self.vx = self.vy = 0.0             # walking speed, follows the keys smoothly
        self.hit_ids      = set()
        self.turns        = 1               # whirlwind: how many, and which one we are in
        self._turn        = 0
        self.landed       = False           # an earthquake just landed, the level shows it
        self.slammed      = False           # an overhead blow just hit the ground
        self.fly_speed    = 0.0             # forward speed of a lunge
        self.opener       = 0               # frames left in which a click gives a lunge
        self.dust         = 0.0             # how hard he kicks off or lands, the level shows it
        self.ghosts       = []              # where he just was, shown behind a lunge
        self.leap_dx      = 0.0
        self.leap_dy      = 0.0
        self.prey         = None            # shadow step: the enemy he slips through
        self.prey_side    = (0.0, 0.0)      # ... and where he comes out, compared to it
        self.caught       = False           # ... it was just attacking
        self.is_blocked   = lambda tx, ty: False
        self.fired        = []              # shots and zones that just left, the level takes them over
        self.perfect      = False           # let go exactly on the flash
        self.loaded       = True            # crossbow: a bolt is ready ...
        self.reload       = 0               # ... or this many frames of loading are done
        self.cranking     = False           # ... faster, because you clicked

        # Input. A press that comes slightly too early is remembered for a few frames
        self.attack_buffer  = 0
        self.dodge_buffer   = 0
        self.block_buffer   = 0
        self.special_buffer = 0
        self.left_held      = False
        self.right_held     = False
        self.pressed        = {1: -99, 3: -99}      # tick of the last press of each button
        self.blocking       = False
        self.parry_timer    = 0
        self.parry_cooldown = 0

        # Facing: locked during a swing
        self.lock_fx = 0.0; self.lock_fy = 1.0
        self.facing_locked = False
        self.aim_x, self.aim_y = 0.0, 1.0   # where the mouse points, also while locked
        self.aim_dist = 0.0

        self.scale_x = 1.0; self.scale_y = 1.0      # squash & stretch
        self.move_dx = 0.0; self.move_dy = 0.0      # walking direction
        self.tick = 0

        # Sprite animation
        self.body       = puppet.Stranger()
        self.anim_state = "idle"
        self.anim_tick  = 0

    # ── Properties ────────────────────────────────────────────────────────────
    @property
    def alive(self): return self.hp > 0

    @property
    def stunned(self): return self.stun_timer > 0

    @property
    def airborne(self):
        return self.swing_timer > 0 and self.move["anim"] == "leap"

    @property
    def slipping(self):
        """On his way through an enemy: only a shadow."""
        return self.swing_timer > 0 and self.move["anim"] == "shadow"

    @property
    def shadowed(self):
        """Nothing can hit him during a shadow step, until the stab comes out."""
        return self.slipping or bool(self.windup and "backstab" in self.move)

    @property
    def ambush(self):
        """This is a stab in the back of someone who was attacking."""
        return bool(self.move and "backstab" in self.move and self.power)

    @property
    def dodge_max(self):
        return DODGE_SLOTS + armor_add(self.save, "dodge_slots")

    # ── Equipment helpers ────────────────────────────────────────────────────
    def _weapon(self):
        return get_weapon(self.save.get("main_hand", "sword"))

    def _shield(self):
        if self._weapon().get("two_handed"):
            return None
        return get_shield(self.save.get("off_hand"))

    def _off_weapon(self):
        """The weapon in the left hand, None without one."""
        return off_weapon(self.save)

    def _striking(self):
        """The weapon behind the current move. With both at once their damage and stance add up."""
        main, off = self._weapon(), self._off_weapon()
        hand = self.move.get("hand", 1) if self.move and off else 1
        if hand:
            return main if hand > 0 else off
        return {**main, "stance": main["stance"] + off["stance"], **{k: max(main[k], off[k]) for k in ("length", "impact")}}

    def _pair(self):
        """What the two weapons do together, None with only one."""
        off = self._off_weapon()
        return pair(off) if off else None

    def _combo(self):
        return (self._pair() or self._weapon())["combo"]

    def _block_stats(self):
        """Block data of the shield, otherwise of the weapon. None = cannot block."""
        if self._off_weapon():
            return None
        return (self._shield() or self._weapon()).get("block")

    def _special(self):
        """Special attack of the weapon. A shield only changes the right button, never this."""
        return self._weapon().get("special")

    @property
    def big_move(self):
        """A charged or special attack, or a lunge."""
        return self.kind in ("charged", "special") or self.jumps

    @property
    def jumps(self):
        """An attack that flies forward."""
        return bool(self.move and "distance" in self.move and self.move["anim"] != "leap")

    def _is_finisher(self):
        """The big blows: end of the combo, charged and special attacks."""
        steps = len(self._combo())
        return self.big_move or (steps > 1 and self.combo_step >= steps)

    def has_item(self, key):
        return key in self.save.get("items", [])

    def has_active_effect(self, key):
        return self.save.get("active_effects", {}).get(key, 0) > 0

    # ── Moves ─────────────────────────────────────────────────────────────────
    def _ready(self):
        """Free to start a new move."""
        return not (self.swing_timer or self.windup or self.charging or self.recover
                    or self.dodge_timer or self.flinch_timer or self.stun_timer)

    def _can_cancel(self):
        """Early enough in a swing you are committed to it; after that a dodge or block breaks it off."""
        return self.move is None or self.move_age >= self.move.get("commit", 3)

    def _stop_move(self):
        """Drop whatever attack is going on."""
        self.move        = None
        self.kind        = "combo"
        self.charging    = self.windup = self.swing_timer = self.recover = 0
        self.combo_step  = self.combo_keep = 0
        self.queue       = []
        self.step_in     = 0.0
        self.move_age    = 99
        self.facing_locked = False

    def _begin(self, move, kind, step=0, power=0.0, perfect=False):
        """Start a move: straight into the swing, or first its windup."""
        self.perfect = perfect
        self.chained = self._follow_age() < self.FOLLOW + self.SETTLE       # straight out of another blow
        flowing = SIDE.get(move["anim"], 0) * self._side() < 0 and self._follow_age() < self.FOLLOW + 4
        start   = self._follow_angle() if flowing else move.get("arc", 0) / 2
        self.move, self.kind, self.power = move, kind, power
        self.combo_step = step
        self.charging   = 0
        self.windup     = move.get("windup", 0)
        # A sweep starts where the previous one ended, or where the windup drew the blade back to
        self.arc_from   = move["arc"] / 2 + move.get("coil", self.COIL) if self.windup else start
        if self.windup and move["anim"] == "thrust" and kind == "combo":
            self.step_in = self.SWAY_BACK           # leans back, then throws himself forward
        if self.windup:
            self.combo_keep = self.COMBO_KEEP
            if "start" in move or self._is_finisher() and "series" not in move and not self.queue:
                sound.play(move.get("start", "inhale"))
        else:
            self._swing()

    def _begin_charge(self, move, kind):
        self.move, self.kind = move, kind
        self.charging   = 1
        self.combo_step = 0
        sound.play(move.get("start", "inhale"))

    def _swing(self):
        """The active part of a move, aimed at the mouse."""
        m = self.move
        turns = m.get("spins", 1)
        self.swing_timer = self.swing_total = m["swing_frames"] * turns
        self.turns       = turns
        self.windup      = 0
        self.move_age    = 0
        # A combo step can be followed up during its own swing; big blows recover afterwards
        self.recover     = m["cooldown"] + (self.swing_total if self._is_finisher() else 0)
        if self._off_weapon():
            self.recover += self._striking().get("slow", 0)
        self.combo_keep  = self.COMBO_KEEP
        self.hit_ids     = set()
        self._turn       = 0
        self.fx, self.fy = self.lock_fx, self.lock_fy = self.aim_x, self.aim_y
        self.step_in     = self._step_length(m) * (1 - self.STEP_DRAG)
        self.facing_locked = True
        if m["anim"] == "leap":
            far = min(m["distance"], max(0.0, self.aim_dist)) / self.swing_total
            self.leap_dx, self.leap_dy = self.aim_x * far, self.aim_y * far
            self.step_in = 0.0
        if m["anim"] == "shadow":
            self._slip()
        if self.jumps:
            n = self._flight()
            self.fly_speed = self._step_length(m) * (1 - self.LUNGE_DRAG) / (1 - self.LUNGE_DRAG ** n)
            self.step_in   = 0.0
            self.dust      = 0.6
            if m.get("back"):
                self.fly_speed = -m["distance"] * (1 - self.LUNGE_DRAG) / (1 - self.LUNGE_DRAG ** n)
            if m["anim"] in STABS:
                sound.play("thrust")
        if "recoil" in m:
            self.step_in = -m["recoil"] * (0.4 + 0.6 * self.power if self.kind == "draw" else 1)
        if "shot" in m or "zone" in m:
            self._fire(m)
        if "sound" in m:
            sound.play("bow_shot" if self.kind == "draw" and self.power < 0.7 else m["sound"])
        elif m["anim"] == "shadow":
            sound.play("dodge")
        elif "backstab" in m:
            sound.play("thrust")
        elif self.big_move or self._weapon()["impact"] >= 3:
            sound.play("swing_heavy")
        else:
            sound.play({"thrust": "thrust", "stab": "stab", "stabl": "stab", "poke": "stab"}.get(m["anim"], "swing"))

    # ── Shooting and casting ──────────────────────────────────────────────────
    def _fire(self, m):
        """The arrow, spark or fire leaves, aimed at the mouse. The level moves it from here."""
        damage, (impact, stance) = self._blow_damage(), self.hit_power()
        heavy = self.kind in ("charged", "special", "lunge") or self.perfect
        if "zone" in m:
            spec = m["zone"]
            x, y, radius = self._zone_spot(spec, self.power)
            self.fired.append(Zone(x, y, spec, radius, m, damage, (impact, stance), heavy))
            return
        spec  = m["shot"]
        aim   = math.degrees(math.atan2(self.aim_y, self.aim_x))
        count = spec.get("count", 1)
        far   = 38 if self._weapon().get("style") == "staff" else self.MUZZLE
        part  = self.power if self.kind == "draw" else 1        # a bow that is hardly drawn does not carry far
        spec  = {**spec, "speed": spec["speed"] * lerp(0.55, 1, part), "range": spec["range"] * lerp(0.4, 1, part)}
        if spec.get("to_aim"):
            spec["range"] = max(40, min(spec["range"], self.aim_dist - far))
        x, y = self.x + self.aim_x * far, self.y + self.aim_y * far
        if self.is_blocked(int(x // TILE), int(y // TILE)):     # his nose against a tree
            x, y = self.x, self.y
        for i in range(count):
            angle = aim + (i - (count - 1) / 2) * spec.get("spread", 0) + random.uniform(-1, 1) * spec.get("sway", 0)
            self.fired.append(Shot(x, y, angle, spec, m, damage, (impact, stance), heavy, self.perfect))
        if self._weapon().get("reload"):
            self.loaded, self.reload = False, 0

    MUZZLE = 20             # a shot starts this far in front of him

    def _zone_spot(self, spec, power):
        """(x, y, radius) of the spot that he points at."""
        far = min(spec["range"], self.aim_dist)
        return self.x + self.aim_x * far, self.y + self.aim_y * far, lerp(spec["radius"], spec.get("grow", spec["radius"]), power)

    def aiming_at(self):
        """(x, y, radius, ready) of the ring on the ground while he is busy with a zone, or None."""
        if not (self.move and "zone" in self.move and (self.charging or self.windup)):
            return None
        part = min(1.0, self.charging / self.move["charge"]) if self.charging else 0.0
        return *self._zone_spot(self.move["zone"], part), part >= 1

    def load(self):
        """The next bolt is ready."""
        if not self.loaded:
            self.loaded, self.reload, self.cranking = True, 0, False
            sound.play("crossbow_load")

    def _update_reload(self):
        full = self._weapon().get("reload")
        if full and not self.loaded and not (self.swing_timer or self.windup or self.stunned or self.flinch_timer):
            self.reload += self.CRANK if self.cranking else 1
            if self.reload >= full:
                self.load()

    def light(self):
        """What glows in his hands: (x, y, radius, colour), for the light of the forest."""
        style = [w.get("style") for w in (self._weapon(), self._off_weapon()) if w]
        big   = bool(self.move and (self.windup or self.charging) and ("zone" in self.move or "shot" in self.move))
        if "staff" in style: return [(self.x + self.fx * 14, self.y - 26, 15 if big else 10, (30, 128, 112) if big else (18, 80, 70))]
        if "wand" in style:  return [(self.x + self.fx * 18, self.y - 14, 12 if big else 7, (74, 54, 132))]
        return []

    def _slip(self):
        """Choose whom to slip through, and where to come out: behind it, or beside it when a tree is in the way."""
        m   = self.move
        aim = math.degrees(math.atan2(self.aim_y, self.aim_x))
        def rating(v):                              # close by and right where you aim
            dx, dy = v.x - self.x, v.y - self.y
            return math.hypot(dx, dy) / m["range"] + abs(angle_diff(aim, math.degrees(math.atan2(dy, dx)))) / self.AIM_CONE
        def fits(v):
            dx, dy = v.x - self.x, v.y - self.y
            return (math.hypot(dx, dy) - v.radius < m["range"] and getattr(v, "state", "") != "jump_air"
                    and abs(angle_diff(aim, math.degrees(math.atan2(dy, dx)))) < self.AIM_CONE)
        self.step_in = 0.0
        self.prey    = min(filter(fits, self.targets), key=rating, default=None)
        self.caught  = bool(self.prey and self.prey.attacking)
        self.dodge_burst_pending = True
        if not self.prey:
            self.leap_dx, self.leap_dy = (v * m["free"] / self.swing_total for v in (self.aim_x, self.aim_y))
            return
        v    = self.prey
        way  = math.atan2(v.y - self.y, v.x - self.x)
        far  = v.radius + self.RADIUS + 14
        self.lock_fx, self.lock_fy = self.fx, self.fy = math.cos(way), math.sin(way)
        self.prey_side = (self.x - v.x, self.y - v.y)       # no room anywhere: he stays where he is
        for turn in (0, 30, -30, 60, -60, 90, -90):
            side = math.cos(way + math.radians(turn)) * far, math.sin(way + math.radians(turn)) * far
            if self._free(v.x + side[0], v.y + side[1]):
                self.prey_side = side
                break

    SWAY_BACK = -1.6        # speed of the small step back before a thrust
    STEP_DRAG = 0.78        # how much speed of a step is left every frame
    LUNGE_DRAG = 0.88       # a lunge starts at full speed and slows down in the air

    def _flight(self):
        """Frames of a lunge in the air. An overhead blow lands halfway its swing, a thrust later."""
        return self.swing_total // 2 if self.move["anim"] == "overhead" else int(self.swing_total * 0.75)

    @property
    def lunging(self):
        return self.jumps and self.swing_timer > self.swing_total - self._flight()

    @property
    def rooted(self):
        """Still getting up after an earthquake or a lunge."""
        return self.big_move and self.kind != "charged" and self.recover > 0 and not self._can_cancel()

    def _lift(self):
        """How high he is off the ground."""
        if self.airborne:
            part = 1 - self.swing_timer / self.swing_total
        elif self.lunging:
            part = (self.swing_total - self.swing_timer) / self._flight()
        else:
            return 0
        return int(math.sin(part * math.pi) * self.move["height"])

    def _step_length(self, m):
        """Pixels to step out: just far enough to reach what you aim at, never through it."""
        step   = m.get("step", self._weapon()["step"]) if not self.jumps else m["distance"]
        length = reach(self._striking(), m)
        ahead  = self.move_dx * self.aim_x + self.move_dy * self.aim_y
        aim    = math.degrees(math.atan2(self.aim_y, self.aim_x))
        gaps   = [math.hypot(v.x - self.x, v.y - self.y) - v.radius for v in self.targets
                  if abs(angle_diff(aim, math.degrees(math.atan2(v.y - self.y, v.x - self.x)))) < self.AIM_CONE]
        if ahead < -0.3 and not self.jumps:   # walking backwards: you want to keep your distance
            step *= 0.25
        elif gaps and min(gaps) < length + max(60, step):
            step = min(step, max(4, min(gaps) - 0.62 * length))
        elif ahead < 0.3 and not self.jumps:     # no enemy and not walking forward
            step *= 0.5
        return step

    def _try_attack(self):
        """Next combo hit, or a lunge right after a dodge. True when something started."""
        if not self._ready():
            return False
        weapon = self._weapon()
        if self.opener:                                 # the dodge was the run-up
            self.opener = 0
            self._stop_move()
            self._begin(weapon["lunge"], "lunge")
            return True
        if self.right_held and self._block_stats():     # behind your guard: no combo
            self._begin(weapon.get("guard") or ({**GUARD_STAB, "anim": "poke"} if self._shield() else GUARD_STAB), "guard")
            return True
        if weapon.get("reload") and not self.loaded:    # empty: this click pulls the string back
            fresh, self.cranking = not self.cranking, True
            soon = weapon["reload"] - self.reload < self.CRANK * 8
            return fresh and not soon                   # the next one, or one that is hardly too early, is remembered
        if "draw" in weapon:
            self._begin_charge(weapon["draw"], "draw")
            return True
        combo = self._combo()
        step  = self.combo_step % len(combo) + 1
        self._begin(combo[step - 1], "combo", step)
        return True

    def _rush(self):
        """What a right click does without anything to block with: a list of moves, or None."""
        if self._off_weapon():
            return self._pair()["rush"]
        return None if self._shield() else self._weapon().get("rush")

    def _try_rush(self):
        """A dash with a stab at the end, or a whole series with two weapons."""
        if self.charging and self.kind == "draw":       # somebody is too close: forget that arrow
            self._stop_move()
        if not self._ready():
            return False
        self._stop_move()
        self.sprinting = False
        self.queue     = list(self._rush())
        self._begin(self.queue.pop(0), "rush")
        return True

    def _try_special(self):
        """Right and left together. A swing that only just started turns into it."""
        move = self._special()
        if not move:
            return False
        fresh = (self.kind in ("combo", "rush") and not self.dodge_timer and not self.hit_ids
                 and (self.windup or (self.swing_timer and self.move_age <= self.TOGETHER)))
        charging = self.charging and (self.kind == "charged" or self.kind == "draw" and self.charging <= self.TOGETHER)
        if self.flinch_timer or self.stun_timer or not (self._ready() or fresh or charging):
            return False
        slip = move["anim"] == "shadow"
        if slip and not self._spend_dodge():
            self.special_buffer = 0
            return False
        self._stop_move()
        self.blocking = False
        if slip:
            self.queue = [{**move["stab"], **self._pair()["backstab"]} if self._off_weapon() else move["stab"]]
        base = {k: v for k, v in move.items() if k != "series"}
        self.queue += [{**base, **changes} for changes in move.get("series", ())]
        if "charge" in move:
            self._begin_charge(move, "special")
        else:
            self._begin(move, "special")
        return True

    def _update_charge(self):
        """Hold to charge, let go to strike. Right button for a charged attack, left for a bow or a special."""
        if not self.charging:
            weapon = self._weapon()
            if self.right_held != self.left_held and self._ready():
                kind = "charged" if self.right_held else "draw"
                if kind in weapon:
                    self._begin_charge(weapon[kind], kind)
            return
        full = self.move["charge"]
        held = self.right_held if self.kind == "charged" else self.left_held
        self.charging += 1
        if self.charging == full:
            sound.play("glint")
        wait = 99999 if self.kind == "draw" else self.CHARGE_WAIT          # an archer can wait for his moment
        if (not held and self.charging >= self.CHARGE_MIN) or self.charging > full + wait:
            sharp = "perfect" in self.move and full <= self.charging <= full + self.PERFECT
            self._begin(self.move, self.kind, power=min(1.0, self.charging / full), perfect=sharp)

    @property
    def flashing(self):
        """Fully charged. With a bow only for a moment: now!"""
        if not self.charging or self.charging < self.move["charge"]:
            return False
        return "perfect" not in self.move or self.charging <= self.move["charge"] + self.PERFECT

    def _spend_dodge(self):
        """Use a dodge slot. False when there is none left."""
        if self.dodges <= 0:
            if not self.no_dodge_flash:
                sound.play("denied")
            self.no_dodge_flash = 24
            return False
        self.dodges      -= 1
        self.dodge_refill = DODGE_WAIT + DODGE_REFILL
        return True

    def _try_dodge(self):
        """Dodge in the walking direction."""
        if self.dodge_timer or self.dodge_cooldown or self.flinch_timer or self.stun_timer:
            return False
        if not self._can_cancel():
            return False
        if not self._spend_dodge():
            self.dodge_buffer = 0
            return False
        speed  = DODGE_SPEED * armor_mod(self.save, "dodge_speed")
        bx, by = self.move_dx, self.move_dy
        if math.hypot(bx, by) < 0.1:
            bx, by = self.fx, self.fy
        self._stop_move()
        self.blocking       = False
        self.dodge_dx       = bx * speed
        self.dodge_dy       = by * speed
        self.dodge_timer    = DODGE_FRAMES
        self.opener         = DODGE_FRAMES + self.OPENER
        self.dodge_cooldown = DODGE_CD
        self.scale_x = 1.4; self.scale_y = 0.7
        self.dodge_burst_pending = True
        sound.play("dodge")
        if self._weapon().get("reload"):
            self.load()                                 # in one movement
        return True

    def gain_dodge(self):
        self.dodges = min(self.dodge_max, self.dodges + 1)

    def gain_stance(self, amount):
        if not self.stunned:
            self.stance.value = min(self.stance.max, self.stance.value + amount * armor_mod(self.save, "stance_gain"))

    # ── Input ─────────────────────────────────────────────────────────────────
    def handle_events(self, events):
        pressed = pygame.mouse.get_pressed()
        self.left_held, self.right_held = bool(pressed[0]), bool(pressed[2])
        for e in events:
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                self.dodge_buffer = self.DODGE_BUFFER
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
                self.pressed[e.button] = self.tick
                other    = self.right_held if e.button == 1 else self.left_held
                together = abs(self.pressed[1] - self.pressed[3]) <= self.TOGETHER
                if other and self._special() and (together or self._weapon().get("charged")):
                    self.special_buffer = self.ATTACK_BUFFER
                    self.attack_buffer  = self.block_buffer = 0
                elif e.button == 1:
                    self.attack_buffer = self.ATTACK_BUFFER
                else:
                    self.block_buffer = self.ATTACK_BUFFER if self._rush() else self.BLOCK_BUFFER

        for name, action in (("dodge_buffer", self._try_dodge), ("special_buffer", self._try_special),
                             ("attack_buffer", self._try_attack), ("block_buffer", self._press_block)):
            if getattr(self, name) > 0:
                setattr(self, name, getattr(self, name) - 1)
                if action():
                    setattr(self, name, 0)
        self._update_charge()
        poking = self.kind == "guard" and self._shield()        # the shield stays up while you stab beside it
        self.blocking = bool(self.right_held and self._block_stats()
                             and (poking or not self.swing_timer and not self.windup)
                             and not self.charging and not self.dodge_timer and not self.rooted
                             and not self.flinch_timer and not self.stun_timer)

    def _press_block(self):
        """A fresh right click: raises your guard, breaks off a swing, and may be a parry."""
        if self._rush():
            return self._try_rush()
        stats = self._block_stats()
        if not stats:
            return True
        if self.dodge_timer or self.flinch_timer or self.stun_timer or not self._can_cancel():
            return False
        if self.swing_timer or self.windup:
            self._stop_move()
        if stats["parry"] and self.parry_cooldown == 0:
            self.parry_timer    = stats["parry"]
            self.parry_cooldown = self.PARRY_RETRY
        return True

    def _move(self, dx, dy, is_blocked):
        self.is_blocked = is_blocked
        if self._free(self.x + dx, self.y): self.x += dx
        if self._free(self.x, self.y + dy): self.y += dy

    def _free(self, x, y):
        r = self.RADIUS
        return not any(self.is_blocked(int((x + ox) // TILE), int((y + oy) // TILE)) for ox in (-r, r) for oy in (-r, r))

    # ── Per-frame update ──────────────────────────────────────────────────────
    @property
    def striding(self):
        """Shoots or casts while his legs just keep walking."""
        return bool(self.move and "walk" in self.move and (self.windup or self.charging or self.swing_timer or self.recover))

    def _speed(self):
        if self.striding:                  return PLAYER_SPEED * self.move["walk"]
        if self.windup and self.jumps:     return PLAYER_SPEED        # keeps his momentum
        if self.windup or self.charging:   return PLAYER_SPEED * 0.45
        if self.swing_timer:               return PLAYER_SPEED * self.move.get("move", 0.35)
        if self.rooted:                    return 0.0
        if self.recover:                   return PLAYER_SPEED * 0.8
        if self.blocking:                  return PLAYER_SPEED * 0.6
        if self.sprinting:
            bonus = 1.15 if self.has_item("marathon_runner") else 1.0
            return PLAYER_SPEED * SPRINT_SPEED * bonus * armor_mod(self.save, "sprint_speed")
        return PLAYER_SPEED

    def update(self, keys, mouse_pos, cam_x, cam_y, is_blocked):
        self.tick += 1

        # Facing follows the mouse
        dmx = mouse_pos[0] + cam_x - self.x
        dmy = mouse_pos[1] + cam_y - self.y
        self.aim_dist = math.hypot(dmx, dmy)
        if self.aim_dist > 5:
            self.aim_x, self.aim_y = normalize(dmx, dmy)
        if self.windup and "backstab" in self.move and self.prey:      # turns around to it, wherever the mouse is
            self.aim_x, self.aim_y = normalize(self.prey.x - self.x, self.prey.y - self.y)
        if self.facing_locked:
            self.fx, self.fy = self.lock_fx, self.lock_fy
        elif not self.stunned:
            self.fx, self.fy = self.aim_x, self.aim_y

        # WASD
        mx = bool(keys[pygame.K_d]) - bool(keys[pygame.K_a])
        my = bool(keys[pygame.K_s]) - bool(keys[pygame.K_w])
        mx, my = normalize(mx, my)
        self.move_dx = mx; self.move_dy = my
        self.sprinting = bool(keys[pygame.K_LSHIFT] and (mx or my) and self._ready() and not self.blocking)

        # Movement
        if self.flinch_timer > 0 or self.stunned:
            dx, dy = self.flinch_dx, self.flinch_dy
            self.flinch_dx *= 0.8; self.flinch_dy *= 0.8
        elif self.dodge_timer > 0:
            dx, dy = self.dodge_dx, self.dodge_dy
        elif self.airborne or self.slipping or (self.shadowed and self.prey):
            if self.shadowed and self.prey:         # keeps up with it while it moves
                left = max(1, self.swing_timer)
                self.caught  = self.caught or self.prey.attacking
                self.leap_dx = (self.prey.x + self.prey_side[0] - self.x) / left
                self.leap_dy = (self.prey.y + self.prey_side[1] - self.y) / left
            dx, dy = self.leap_dx, self.leap_dy
        elif self.lunging:
            dx, dy = self.fx * self.fly_speed, self.fy * self.fly_speed
            self.fly_speed *= self.LUNGE_DRAG
        else:
            # Swings carry you forward, so you stay on top of what you hit
            speed   = self._speed()
            self.vx = lerp(self.vx, mx * speed, 0.45)
            self.vy = lerp(self.vy, my * speed, 0.45)
            dx, dy  = self.vx + self.fx * self.step_in, self.vy + self.fy * self.step_in
            self.step_in = self.step_in * self.STEP_DRAG if abs(self.step_in) > 0.05 else 0.0
        self._move(dx, dy, is_blocked)

        # Squash/stretch
        self.scale_x = lerp(self.scale_x, 1.0, 0.18)
        self.scale_y = lerp(self.scale_y, 1.0, 0.18)
        if self.flinch_timer == FLINCH_PLAYER:
            self.scale_x = 0.6; self.scale_y = 1.5

        # Timers
        for attr in ("dodge_timer", "dodge_cooldown", "flinch_timer", "flinch_cooldown", "hit_flash_timer",
                     "parry_cooldown", "parry_timer", "no_dodge_flash", "recover", "opener"):
            if getattr(self, attr) > 0:
                setattr(self, attr, getattr(self, attr) - 1)
        for eff, left in self.save.get("active_effects", {}).items():
            if left > 0:
                self.save["active_effects"][eff] = left - 1

        # Dodge slots come back one by one
        self.dodges = min(self.dodges, self.dodge_max)
        if self.dodges < self.dodge_max:
            self.dodge_refill -= armor_mod(self.save, "dodge_refill")
            if self.dodge_refill <= 0:
                self.dodges      += 1
                self.dodge_refill = DODGE_REFILL

        # Stance recovers by itself, but not behind a raised guard
        if self.stunned:
            self.stun_timer -= 1
            if self.stun_timer == 0:
                self.stance.reset()
        elif not self.blocking:
            self.stance.update()

        self._update_reload()

        # The current move
        self.move_age += 1
        if self.windup > 0:
            self.windup -= 1
            if self.windup == 0:
                self._swing()
        elif self.swing_timer > 0:
            flying = self.lunging
            self.swing_timer -= 1
            if flying and not self.lunging:         # comes down and slides on for a bit
                self.step_in = -2.4 if self.move.get("back") else 2.4
                self.dust    = 1.0
            if self.swing_timer == self.swing_total // 2 and self.move["anim"] == "overhead":
                self.slammed = True
                sound.play("slam")
            if self.swing_timer == 0 and self.move["anim"] == "leap":
                self.scale_x, self.scale_y = 1.6, 0.5
            if self.swing_timer == 0 and self.queue:
                move = self.queue.pop(0)
                self._begin(move, self.kind, power=float(self.caught and "backstab" in move))
        if self.swing_timer == 0:
            self.facing_locked = self.rooted
        if self.combo_keep > 0 and not self.windup:
            self.combo_keep -= 1
            if self.combo_keep == 0:
                self.combo_step = 0

    # ── Damage / block ────────────────────────────────────────────────────────
    def _hyper_armor(self):
        """Some heavy moves cannot be interrupted."""
        return bool((self.swing_timer or self.windup) and self.move.get("hyper_armor"))

    def take_damage(self, damage, from_x, from_y, knockback=KNOCKBACK, blocked=False):
        if self.dodge_timer > 0 or self.flinch_cooldown > 0 or self.airborne or self.shadowed: return False
        if self.has_active_effect("invis"): return False
        if getattr(self, "god_mode", False): return False
        self.hp = max(0, self.hp - damage * armor_mod(self.save, "damage_taken"))
        if blocked:                             # chip damage: you keep standing
            self.flinch_cooldown = 12
            return True
        self.hit_flash_timer = 8
        self.flinch_cooldown = FLINCH_CD_PLAYER
        knx, kny = normalize(self.x - from_x, self.y - from_y)
        self.body.push(knx * 5, kny * 4)
        if self._hyper_armor():
            return True
        self._stop_move()
        self.attack_buffer = self.dodge_buffer = self.special_buffer = 0
        self.flinch_timer = FLINCH_PLAYER
        self.flinch_dx    = knx * knockback
        self.flinch_dy    = kny * knockback
        return True

    def handle_block(self, damage, from_x, from_y, can_parry=True):
        """A blow meets your guard. Returns "parry", "block", "broken" or False (no guard up)."""
        stats = self._block_stats()
        if not stats:
            return False
        if can_parry and self.parry_timer > 0:
            self.parry_timer = self.parry_cooldown = 0
            self.gain_dodge()
            self.gain_stance(PARRY_STANCE)
            self.scale_x = 1.3; self.scale_y = 0.7
            return "parry"
        if not self.blocking:
            return False
        knx, kny = normalize(self.x - from_x, self.y - from_y)
        if self.stance.hit(damage * stats["stance_cost"] * armor_mod(self.save, "block_stance")):
            self._stop_move()
            self.stun_timer = PLAYER_STUN
            self.blocking   = False
            self.flinch_dx  = knx * KNOCKBACK; self.flinch_dy = kny * KNOCKBACK
            self.scale_x = 1.6; self.scale_y = 0.5
            return "broken"
        self.step_in = -2.5                     # pushed back a little
        self.scale_x = 0.85; self.scale_y = 1.2
        return "block"

    # ── Hit detection: exactly what the weapon touches ────────────────────────
    def _heading(self):
        """(angle of the blade, 0..1 how far the swing is)."""
        m    = self.move
        fh   = math.degrees(math.atan2(self.fy, self.fx))
        prog = 1.0 - self.swing_timer / max(1, self.swing_total)
        if m["anim"] == "spin":
            return fh + 360 * self.turns * prog + lerp(-self.SPIN_FROM, 60, prog), prog
        if m["anim"] in SIDE:
            travelled = (power_ease if m["anim"] in TILT else swing_ease)(prog)
            return fh + self._side() * lerp(-self.arc_from, m["arc"] / 2, travelled), travelled
        return fh, ease_in_out(prog)

    SPIN_FROM = 100         # a whirlwind starts with the blade this far back

    def _side(self):
        """1: the blade goes left to right, -1: right to left, 0: not a sweep."""
        return SIDE.get(self.move["anim"], 0) if self.move else 0

    def _pitch(self, rel):
        """How steep the blade stands during a sweep, at an angle relative to where he faces."""
        return 12 + 42 * TILT[self.move["anim"]] * self._side() * rel / 90 if self.move["anim"] in TILT else 0

    def _sheet(self):
        """Animation of the current sweep."""
        if self.move["anim"] in TILT:
            return self.move["anim"]
        return "slashl" if self._side() < 0 else "slashr2" if self._weapon().get("two_handed") else "slashr"

    def _follow_age(self):
        """Frames since the last swing ended, 99 when there was none."""
        return self.move_age - self.swing_total if self.move and not self.swing_timer else 99

    def _follow_angle(self):
        """How far past the middle the blade has run on after a sweep."""
        half = 60 if self.move["anim"] == "spin" else self.move["arc"] / 2
        return half + self.FOLLOW_ARC * ease_out(min(1.0, max(0, self._follow_age()) / self.FOLLOW))

    def _damage(self):
        hand   = self.move.get("hand", 1) if self._off_weapon() else 1
        damage = 0
        if hand >= 0: damage += self._weapon()["damage"] + get_bonus_damage(self.save)
        if hand <= 0: damage += self._off_weapon()["damage"] + get_bonus_damage(self.save, "off_hand")
        if self.has_item("fire_damage") or self.has_active_effect("fire_potion"):
            damage *= 1.25
        if self.has_item("berserker"):
            damage *= 1.0 + max(0.0, 1.0 - self.hp / self.hp_max) * 0.8
        return damage

    def _blow_damage(self):
        """Damage of the current move."""
        m      = self.move
        damage = self._damage() * m["damage_mult"] * lerp(1.0, m.get("power", (1, 1))[0], self.power)
        if self.perfect:
            damage *= m["perfect"]["damage"]
        if self._is_finisher() and self.has_item("combo_master"):
            damage *= 1.5
        return damage

    def sword_hits(self, targets):
        """Targets touched for the first time by this swing: (target, damage, direction x, y)."""
        if self.swing_timer <= 0 or self.slipping or "shot" in self.move or "zone" in self.move:
            return []
        m      = self.move
        length = reach(self._striking(), m)
        head, prog = self._heading()
        if m["anim"] == "cross":                    # each blade hits, one after the other
            if prog < 0.4:
                return []
            if prog > 0.6 and not self._turn:
                self.hit_ids, self._turn = set(), 1
        damage = self._blow_damage()

        if m["anim"] == "spin":                 # every turn can hit again
            turn = int(prog * self.turns)
            if turn != self._turn:
                self.hit_ids = set()
                if 0 < turn < self.turns:
                    sound.play("swing_heavy")
            self._turn = turn

        hits = []
        if m.get("blast"):                      # lands somewhere and hits everything around that spot
            leap = m["anim"] == "leap"
            if self.swing_timer > (1 if leap else self.swing_total // 2):
                return []
            bx, by = self.blast_spot()
            if leap:
                self.landed = True
            for v in targets:
                if v.id not in self.hit_ids and math.hypot(v.x - bx, v.y - by) < m["blast"] + v.radius:
                    hits.append(v)
        else:
            for v in targets:
                dvx, dvy = v.x - self.x, v.y - self.y
                if v.id not in self.hit_ids and math.hypot(dvx, dvy) < length + v.radius:
                    if abs(angle_diff(head, math.degrees(math.atan2(dvy, dvx)))) < m["tolerance"]:
                        hits.append(v)
        self.hit_ids.update(v.id for v in hits)
        return [(v, damage, *normalize(v.x - self.x, v.y - self.y)) for v in hits]

    @property
    def blow(self):
        """The move as it lands. In a cross cut only the second blade throws them back."""
        return {**self.move, "knockback": self.move["push"]} if self._turn and "push" in self.move else self.move

    def blast_spot(self):
        """Where an overhead blow comes down."""
        if self.move["anim"] == "leap":
            return self.x, self.y
        far = reach(self._weapon()) - 10
        return self.x + self.fx * far, self.y + self.fy * far

    def hit_power(self):
        """(impact, stance damage) of the current attack, see stance.py."""
        weapon = self._striking()
        m = self.move
        stance = weapon["stance"] * m.get("stance_mult", 1.0) * lerp(1.0, m.get("power", (1, 1))[1], self.power)
        impact = weapon["impact"] + m.get("impact_bonus", 0)
        if self.kind == "draw":             # a full draw hits like a sword, on the flash like a hammer
            impact += (self.power > 0.7) + (m["perfect"]["impact"] if self.perfect else 0)
        return impact, stance

    # ── Drawing ───────────────────────────────────────────────────────────────
    def _pose(self):
        """What to show: (animation, frame, facing x, y, blade angle, blade pitch, exact).
        The angle is relative to where he faces. Pitch: 0 = level, 90 = straight up, 132 = over
        the head, below 0 = pointing down. exact: show it like this, otherwise glide towards it."""
        moving = math.hypot(self.move_dx, self.move_dy) > 0.1
        weapon = self._weapon()
        two    = weapon.get("two_handed", False)
        fx, fy = self.fx, self.fy
        m      = self.move
        slash  = self._sheet() if m else None
        anim   = m["anim"] if m else None
        after  = self._follow_age()
        follow = 6 if moving else self.FOLLOW
        if self.jumps and m:                         # stays down in the lunge until he can get up
            follow = max(follow, m["commit"] - self.swing_total)

        if not self.alive:                           state = "death"
        elif self.windup or self.charging:           state = "windup"
        elif self.swing_timer:                       state = "swing"
        elif self.stunned or self.flinch_timer:      state = "hurt"
        elif self.dodge_timer:                       state = "dash"
        elif self.blocking:                          state = "block"
        elif anim == "leap" and self.recover:        state = "smash"
        elif after < follow:                         state = "follow"
        elif after < follow + self.SETTLE and not moving: state = "settle"
        else:                                        state = "walk" if moving else "idle"
        self.anim_tick  = self.anim_tick + 1 if state == self.anim_state else 0
        self.anim_state = state
        t = self.anim_tick

        if state == "death":  return "death", min(5, t / 6), fx, fy, None, 0, True
        if state == "hurt":   return "hurt", 0, fx, fy, 70, -25 if self.stunned else 20, False
        if state == "dash":   return "dash", min(1, t / 5), fx, fy, 165, 5, False
        if state == "smash":  return "smash", 0, fx, fy, 0, -12, True
        if state == "block" and self._shield(): return "guard", 0, fx, fy, 8, -4, False
        if state == "block":  return "block", 0, fx, fy, -80, 38, False
        if state == "windup":
            shake = math.sin(self.tick * 1.9) * 4 if self.charging and self.charging >= m["charge"] else 0
            if anim in POINT and (anim != "poke" or "shot" in m):
                part  = self._drawn()                # a bow opens as far as it is drawn
                index = part * (COILS[anim] - 1) if anim in ("shoot", "loft", "hop") else min(COILS[anim] - 1, t / 3)
                return anim, index, fx, fy, *POINT[anim][0], False
            if anim in ("overhead", "leap"): return "chop", min(1, t / 3), fx, fy, shake, 132, False
            if anim in COILS:                        # straight out of another blow he skips the first frame
                index = min(COILS[anim] - 1, t / 3 + (self.chained and t > 0))
                return anim, index, fx, fy, *(self._cross(0) if anim == "cross" else (0, 0)), False
            back = -self._side() * (self.SPIN_FROM if anim == "spin" else self.arc_from)
            if anim in TILT:
                index = graphics.slash_spot(back, self._side()) if self.chained or t > 1 else SLASH + 2
            else:
                index = graphics.slash_spot(back * min(1, (t + 2) / 4), self._side())
            return slash, index, fx, fy, back + shake, self._pitch(back), False
        if state == "swing":
            if anim == "shadow": return "dash", 1, fx, fy, 165, 5, False
            head, prog = self._heading()
            if anim in ("overhead", "leap"):         # an overhead blow lands halfway, a leap at the very end
                down = min(1.0, prog * 2) if anim == "overhead" else max(0.0, prog - 0.7) / 0.3
                index = 1 + (down / 0.7 * 2 if down < 0.7 else 2 + (down - 0.7) / 0.3)
                return "chop", index, fx, fy, 0, lerp(132, -8, down ** 1.5), True
            if anim == "cross":
                return anim, 1 + self._cross_time(prog) * 3, fx, fy, *self._cross(prog), True
            if anim == "pounce":                     # flies stretched out, lands on his front foot
                return anim, 4 if not self.lunging else 2 + min(1, prog * 5), fx, fy, 0, 0, True
            if anim in COILS:
                point = (0, 0)
                if anim in POINT and (anim != "poke" or "shot" in m):
                    point = (lerp(a, b, min(1, prog * 5)) for a, b in zip(*POINT[anim]))
                index = min(1, prog * 7) + (not self.lunging) if anim == "hop" else min(2, prog * (5 if anim == "aim" else 7))
                return anim, COILS[anim] + index, fx, fy, *point, True
            if anim == "spin":                       # the whole body turns along
                rel  = lerp(-self.SPIN_FROM, 60, prog)
                turn = math.radians(head - rel)
                return slash, graphics.slash_spot(rel, 1), math.cos(turn), math.sin(turn), rel, 0, True
            rel = head - math.degrees(math.atan2(fy, fx))
            return slash, graphics.slash_spot(rel, self._side()), fx, fy, rel, self._pitch(rel), True
        if state == "follow":
            if self._side():
                rel = self._side() * self._follow_angle()
                return slash, graphics.slash_spot(rel, self._side()), fx, fy, rel, self._pitch(rel), True
            if anim in ("stab", "stabl", "poke"):            # out and straight back again
                return anim, COILS[anim] + max(0, 2 - after / 2), fx, fy, 0, 0, True
            if anim in POINT:
                return anim, COILS[anim] + 2, fx, fy, *POINT[anim][1], False
            if anim in COILS:
                return anim, COILS[anim] + 2, fx, fy, *(self._cross(1) if anim == "cross" else (0, 0)), True
            return ("chop", 4, fx, fy, 0, -8, True)
        # Carried at rest: a big weapon over the shoulder, a small one low at your side
        rest = weapon.get("rest") or ((5, 108) if two else (18, -38))
        if weapon.get("reload") and state in ("settle", "walk", "idle"):
            if not self.loaded:                      # bends down, hooks the string and pulls it up
                return "load", min(3, self.reload / weapon["reload"] * 3.4), fx, fy, 0, -42, False
            return "carry", 0, fx, fy, *rest, False
        if state == "settle":
            sheet = slash if self._side() else anim if anim in COILS else "chop"
            first = SLASH if self._side() else len(ANIMS[sheet]) - 2
            return (sheet, first + min(1, (after - follow) * 2 / self.SETTLE), fx, fy, *rest, False)
        return ("idle", t / 14, fx, fy, *rest, False)

    def _cross_time(self, prog):
        """How far both blades are in a cross cut: slow, then through all at once."""
        return min(1.0, power_ease(min(1.0, prog * 1.25)))

    def _cross(self, prog):
        """(angle, pitch) of the right blade in a cross cut; the left one mirrors it."""
        t = self._cross_time(prog)
        return lerp(-75, 88, t), lerp(62, -16, t)

    def _drawn(self):
        """How far the string of a bow is pulled back, 0..1."""
        m = self.move
        if not m or not (self.windup or self.charging):
            return 0.0
        part = min(1.0, self.charging / m["charge"]) if self.charging else 1 - (self.windup - 1) / max(1, m["windup"])
        return ease_out(part)

    def _blade_angles(self, yaw, pitch, exact):
        """What each hand does with its weapon: side -> (angle, pitch, exact)."""
        if self._weapon().get("style") == "bow":     # in his left hand
            return {-1: (yaw, pitch, exact)}
        busy = self.move and self.anim_state in ("windup", "swing", "follow", "settle")
        hand = self.move.get("hand", 1) if busy and self._off_weapon() else 0 if not busy else 1
        if hand == 0:                                # both do the same, mirrored
            return {1: (yaw, pitch, exact), -1: (-yaw, pitch, exact)}
        ready = (150, -10, False) if self.kind == "lunge" and self.jumps else (24, 12, False)      # the other one waits its turn
        return {hand: (yaw, pitch, exact), -hand: (-hand * ready[0], *ready[1:])}

    def _hand(self, side):
        """Where a hand is on screen, compared to the player: (x, y, depth)."""
        x, y, depth = self.body.hand(side)
        wide, high  = (1 + (v - 1) * graphics.SQUASH for v in (self.scale_x, self.scale_y))
        return x * wide, graphics.FEET + y * high, depth

    def _shine(self, side):
        """Where the gleam on a weapon is, 0 = hilt, 1 = tip, None = nowhere. It races along with a blow,
        gathers before a big one, and now and then slides over a weapon at rest."""
        if self.swing_timer:
            return 1 - self.swing_timer / self.swing_total
        if self.windup and self._is_finisher():
            return 1 - self.windup / max(1, self.move.get("windup", 1))
        t = (self.tick + (70 if side < 0 else 0)) % 190
        return t / 24 if t < 24 else None

    def draw(self, surface, cam_x, cam_y):
        sx, sy = int(self.x - cam_x), int(self.y - cam_y)
        shield = self._shield()
        off    = self._off_weapon()
        anim, spot, fx, fy, yaw, pitch, exact = self._pose()
        lift   = self._lift()
        moving = (self.anim_state in ("walk", "block") or self.striding) and math.hypot(self.move_dx, self.move_dy) > 0.1
        style  = self._weapon().get("style")
        both   = shield or off or style in ("bow", "crossbow")
        clock  = self.tick if self.alive else self.tick + 1 + self.anim_tick        # he still falls when time is up
        self.body.wear(self.save.get("armor"))
        self.body.update(clock, self.x, self.y, lift, anim, spot, fx, fy, exact, moving, self.sprinting,
                         held=(1, -1) if both else (1,))

        glow = None
        if self.alive and self.hit_flash_timer > 0 and (self.hit_flash_timer // 2) % 2 == 0:
            glow = graphics.WHITE_FLASH
        elif self.stunned and (self.stun_timer // 4) % 2 == 0:
            glow = (110, 80, 0)

        graphics.draw_shadow(surface, sx, sy, 17 if lift < 20 else 13, self.body.shadow, lift)

        full   = self.flashing
        parts  = []                                  # (depth, draw): behind or in front of the body
        size   = (self.scale_x, self.scale_y)
        tip    = None
        fist   = "steel" if (self.save.get("armor") or {}).get("body") == "plate_armor" else "skin"
        angles = self._blade_angles(yaw, pitch, exact) if yaw is not None else {}
        main   = -1 if style == "bow" else 1
        for side, weapon, key in ((-main, off, self.save.get("off_hand")), (main, self._weapon(), self.save.get("main_hand", "sword"))):
            if not weapon or side not in angles:
                continue
            yaw, pitch, exact = angles[side]
            blade = self.blades[side]                # between two poses a weapon glides along
            speed = 1.0 if exact else 0.4
            blade[0] += angle_diff(blade[0], yaw) * speed
            blade[1] += (pitch - blade[1]) * speed
            blade[2] += ((0.0 if exact else 1.0) - blade[2]) * speed
            yaw, pitch = math.degrees(math.atan2(fy, fx)) + blade[0], blade[1]
            hx, hy, depth = self._hand(side)
            grip   = (sx + hx, sy + hy - lift)
            tip    = graphics.blade_tip(grip, yaw, pitch, weapon["length"], blade[2])
            if weapon.get("style"):
                depth, draw, tip = self._ranged_parts(surface, weapon, key, yaw, pitch, grip, tip, depth, fist, full, (sx, sy - lift))
                parts.append((depth, draw))
                continue
            depth += math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)) * 5
            gold   = full or self.ambush and bool(self.windup or self.swing_timer)
            parts.append((depth, partial(graphics.draw_held, surface, key, grip, tip, fist, golden=gold, shine=self._shine(side))))
        if shield and yaw is not None:
            hx, hy, depth = self._hand(-1)
            parts.append((depth + (3 if self.blocking else 0), lambda: graphics.draw_shield(
                surface, int(sx + hx), int(sy + hy - lift + 8), shield["color"], shield["color_rim"],
                math.degrees(math.atan2(fy, fx)) - (0 if self.blocking else 35))))

        image = self.body.picture()
        if self.lunging:
            self.ghosts.append([self.x, self.y - lift, image, 130, False])
        if self.slipping:
            self.ghosts.append([self.x, self.y, image, 200, True])
        for ghost in self.ghosts:
            graphics.draw_ghost(surface, ghost[2], ghost[0] - cam_x, ghost[1] - cam_y, ghost[3], ghost[4])
            ghost[3] -= 28 if ghost[4] else 13
        self.ghosts = [g for g in self.ghosts if g[3] > 0]

        if self.slipping:                            # nothing but a shadow
            return
        for depth, draw in parts:
            if depth < 0: draw()
        graphics.draw_sprite(surface, image, sx, sy - lift, *size, glow)
        for depth, draw in sorted((p for p in parts if p[0] >= 0), key=lambda p: p[0]):
            draw()

        if self.alive and (self.swing_timer or self._follow_age() < self.TRAIL):
            self._draw_trail(surface, sx, sy)
        elif full and tip:
            graphics.draw_glint(surface, *tip, 0.4 + 0.15 * math.sin(self.tick * 0.5))
        if self.stunned:
            graphics.draw_stars(surface, sx, sy - 40, 15)

    def _ranged_parts(self, surface, weapon, key, yaw, pitch, grip, tip, depth, fist, gold, spot):
        """How to show a bow, crossbow, wand or staff: (depth, draw function, where it flashes)."""
        style = weapon["style"]
        lean  = math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)) * 5
        busy  = self.windup or self.charging
        if style == "bow":
            string = None
            if busy and self.move["anim"] in ("shoot", "loft", "hop"):
                x, y, _ = self._hand(1)
                string  = (spot[0] + x, spot[1] + y)
            tip = graphics.blade_tip(grip, math.degrees(math.atan2(self.fy, self.fx)), 0, 14)
            return depth + 2, partial(graphics.draw_bow, surface, grip, (self.fx, self.fy), yaw, pitch, weapon["length"], string, fist, gold), tip
        if style == "crossbow":
            wound = 1.0 if self.loaded else min(1.0, max(0.0, self.reload / weapon["reload"] - 0.45) * 3)
            return depth + lean + 2, partial(graphics.draw_crossbow, surface, grip, tip, yaw, wound, self.loaded, fist), tip
        glow = 0.0
        if busy and ("shot" in self.move or "zone" in self.move or "wave" in self.move):
            glow = self._drawn()
        elif self.swing_timer:
            glow = self.swing_timer / self.swing_total
        draw = graphics.draw_staff if style == "staff" else graphics.draw_wand
        return depth + lean, partial(draw, surface, grip, tip, WITCH if style == "staff" else ARCANE, glow, self.tick, fist), tip

    TRAIL = 5               # frames the streak of a swing takes to fade

    def _draw_trail(self, surface, sx, sy):
        m      = self.move
        if "shot" in m or "zone" in m or m["anim"] in POINT:
            return
        length = reach(self._striking(), m)
        heavy  = self._is_finisher() or self._weapon()["impact"] >= 3
        fh     = math.degrees(math.atan2(self.fy, self.fx))
        if self.swing_timer:
            (head, prog), fade = self._heading(), 1.0
        else:
            head, prog = fh + self._side() * self._follow_angle(), 1.0
            fade = 1 - (self._follow_age() + 1) / (self.TRAIL + 1)
        if self._side():
            back  = self.SPIN_FROM if m["anim"] == "spin" else self.arc_from
            start = head - self._side() * min(130, back + m["arc"] / 2) * fade if not self.swing_timer else fh - self._side() * back
            if m["anim"] == "spin":
                graphics.draw_slash(surface, sx, sy, start, head, length, fade, heavy=heavy)
            else:
                graphics.draw_ribbon(surface, self._blade_path(sx, sy, start - fh, head - fh), fade, heavy, WITCH if m.get("fire") else None)
        elif m["anim"] == "cross":
            for side in (-1, 1):
                graphics.draw_ribbon(surface, self._cross_path(sx, sy, side, prog), fade, True)
        elif m["anim"] in COILS and self.swing_timer:
            hand  = m.get("hand", 1)                 # with two weapons the streak is beside the middle
            sides = (-hand,) if hand else (-1, 1)
            for side in sides if self._off_weapon() else (0,):
                ox, oy = self.fy * side * 7, -self.fx * side * 7 * 0.74
                graphics.draw_stab(surface, sx + ox, sy + oy - self._lift(), self.fx, self.fy, length, prog)
        elif m["anim"] == "overhead" and 0.5 <= prog and self.swing_timer:
            bx, by = self.blast_spot()
            graphics.draw_shockwave(surface, int(sx + bx - self.x), int(sy + by - self.y),
                                    m["blast"] * min(1.0, 0.5 + (prog - 0.5) * 2), int(230 * (1.2 - prog)))

    def _cross_path(self, sx, sy, side, prog):
        """(hand, tip) of one weapon along the last part of a cross cut."""
        path   = []
        fh     = math.degrees(math.atan2(self.fy, self.fx))
        length = (self._weapon() if side > 0 else self._off_weapon() or self._weapon())["length"]
        for i in range(15):
            p    = lerp(max(0.0, prog - 0.6), prog, i / 14)
            x, y, _ = self.body.hand_at("cross", 1 + self._cross_time(p) * 3, side)
            grip = (sx + x, sy + graphics.FEET + y)
            yaw, pitch = self._cross(p)
            path.append((grip, graphics.blade_tip(grip, fh + side * yaw, pitch, length)))
        return path

    def _blade_path(self, sx, sy, start, end):
        """(hand, tip) of the weapon at 15 moments of the sweep between two angles: the streak follows it exactly."""
        path = []
        fh   = math.degrees(math.atan2(self.fy, self.fx))
        start = end - max(-150, min(150, end - start))
        for i in range(15):
            rel  = lerp(start, end, i / 14)
            x, y, _ = self.body.hand_at(self._sheet(), graphics.slash_spot(rel, self._side()), 1)
            grip = (sx + x, sy + graphics.FEET + y)
            path.append((grip, graphics.blade_tip(grip, fh + rel, self._pitch(rel), self._weapon()["length"])))
        return path

    def draw_status(self, surface, cam_x, cam_y):
        """Dodge slots and stance, right under your feet where you are looking anyway."""
        sx, sy = int(self.x - cam_x), int(self.y - cam_y) + graphics.FEET + 10
        n = self.dodge_max
        for i in range(n):
            x    = sx - n * 6 + i * 12
            red  = self.no_dodge_flash and (self.no_dodge_flash // 4) % 2 == 0
            edge = (220, 60, 50) if red else (14, 12, 24)
            pygame.draw.rect(surface, edge, (x, sy, 12, 6))
            pygame.draw.rect(surface, (44, 54, 72), (x + 2, sy + 2, 8, 2))
            if i < self.dodges:
                pygame.draw.rect(surface, (150, 214, 255), (x + 2, sy + 2, 8, 2))
            elif i == self.dodges:                   # the slot that is coming back
                part = 1 - min(1.0, self.dodge_refill / DODGE_REFILL)
                pygame.draw.rect(surface, (86, 124, 164), (x + 2, sy + 2, int(8 * part), 2))
        if self.stunned or self.blocking or self.stance.value < self.stance.max:
            part = 0.0 if self.stunned else self.stance.value / self.stance.max
            color = (255, 226, 110) if part > 0.35 else (255, 120, 60)
            pygame.draw.rect(surface, (14, 12, 24), (sx - 22, sy + 8, 44, 6))
            pygame.draw.rect(surface, color, (sx - 20, sy + 10, int(40 * part), 2))
        loading = self._weapon().get("reload") and not self.loaded
        if self.charging or loading:
            part = min(1.0, self.charging / self.move["charge"]) if self.charging else self.reload / self._weapon()["reload"]
            pygame.draw.rect(surface, (14, 12, 24), (sx - 22, sy + 15, 44, 6))
            pygame.draw.rect(surface, (255, 246, 190) if part >= 1 else (232, 160, 70),
                             (sx - 20, sy + 17, int(40 * part), 2))
            if self.charging and "perfect" in self.move and part >= 1 and not self.flashing:       # too late for a perfect shot
                pygame.draw.rect(surface, (232, 160, 70), (sx - 20, sy + 17, 40, 2))


# ══════════════════════════════════════════════════════════════════════════════
#  ENEMY
# ══════════════════════════════════════════════════════════════════════════════

class Enemy:
    marked = 0              # frames that the mark of a spellblade still glows on it
    stuck  = ()             # arrows in its body, see shots.py
    _uid = 0

    @classmethod
    def new_id(cls):
        cls._uid += 1
        return cls._uid

    def __init__(self, x, y, enemy_type, hp_multiplier=1.0, damage_multiplier=1.0):
        self.x    = float(x); self.y = float(y)
        self.type = enemy_type
        self.id   = Enemy.new_id()
        self.damage_mult = damage_multiplier
        self.edef = get_enemy(enemy_type)

        self.hp_max    = ENEMY_BASE_HP * hp_multiplier * self.edef["hp_mult"]
        self.exp_value = int(self.edef.get("exp", 10) * hp_multiplier)
        self.radius = self.edef["radius"]
        self.speed  = ENEMY_SPEED * self.edef["speed_mult"]

        self.hp = self.hp_max
        self.fx = 0.0; self.fy = 1.0
        self.anim_timer      = 0
        self.attack_cooldown = 0
        self.flinch_timer    = 0
        self.flinch_dx       = 0.0; self.flinch_dy = 0.0
        self.windup_timer    = 0
        self.windup_dx       = 0.0; self.windup_dy = 0.0
        self.scale_x         = 1.0; self.scale_y   = 1.0
        self.hit_stop        = 0
        self.hit_flash       = 0
        self.jolt            = Jolt()       # how far the last blow bent the body
        self.last_reaction   = "none"
        self.stance          = Stance(self.edef["stance"])
        self.broken_timer    = 0            # stance broken: helpless for this long
        self.pressure        = 0            # blows in a row that held it, each one holds shorter
        self.pressure_wait   = 0            # frames until that is forgotten
        self.defiant         = 0            # had enough: frames in which blows no longer hold it
        self.may_attack      = True         # the level lets only a few enemies attack at once
        self.glint           = 0            # flash that says: this can be parried
        self.lunge_dx        = 0.0; self.lunge_dy = 0.0
        self.strafe          = random.choice((-1, 1))
        self.body            = puppet.Creature(self.SPRITES.get(enemy_type, "swordsman"), math.pi / 2)
        self.still           = 9            # ticks since it last took a step

        # Wolf state machine
        self.wolf_state      = "afstand"
        self.wolf_timer      = 0
        self.wolf_dash_dx    = 0.0; self.wolf_dash_dy   = 0.0
        self.wolf_dash_dir_x = 0.0; self.wolf_dash_dir_y = 0.0
        self.wolf_glow       = 0.0
        self.wolf_hit_player = False
        # Randomise initial cooldown so wolves in a pack don't all charge simultaneously
        if self.edef.get("ai") == "wolf":
            self.attack_cooldown = random.randint(0, self.edef.get("recovery_frames", 100))

        # Ranged state
        self.aim_timer   = 0
        self.aim_dx      = 0.0; self.aim_dy = 0.0
        self.salvo_count = 0
        self.salvo_timer = 0

        # Aggro
        self.aggro        = False
        self.aggro_range  = self.edef["aggro_range"]
        self.group_id     = 0
        self.patrol_angle = random.uniform(0, math.pi * 2)
        self.patrol_timer = random.randint(0, 120)
        # Wolves sleep until aggroed; other enemies patrol
        self.sleeping     = (self.edef["ai"] == "wolf")

        # Burning DoT
        self.burning_timer = 0
        self.burning_tick  = 0

    # ── Damage ────────────────────────────────────────────────────────────────
    PARRY_STANCE = 45       # stance damage of a parry

    @property
    def broken(self): return self.broken_timer > 0

    @property
    def hyper_armor(self):
        """A leaping wolf cannot be stopped, only dodged or parried."""
        return self.edef["ai"] == "wolf" and self.wolf_state in ("windup", "dash")

    # Nobody stays in your combo forever: after a few blows an enemy tears itself loose and strikes back.
    # Parry that blow, or break its stance before it has had enough: then it is yours for a while.
    HOLD            = (1.0, 0.85, 0.7)      # how long the 1st, 2nd and 3rd blow hold it
    PRESSURE_FORGET = 90
    DEFIANT_TIME    = 110

    def _calm_down(self):
        self.pressure = self.pressure_wait = self.defiant = 0

    @property
    def flying(self):
        """Launched by a heavy blow and still fast enough to do damage."""
        return self.last_reaction == "launch" and self.flinch_timer > 0 and math.hypot(self.flinch_dx, self.flinch_dy) > 4

    def _under_pressure(self, weight):
        """Another blow that held this enemy. A hitch weighs less than a real stagger."""
        self.flinch_timer  = int(self.flinch_timer * self.HOLD[min(int(self.pressure), len(self.HOLD) - 1)])
        self.pressure     += weight
        self.pressure_wait = self.PRESSURE_FORGET
        if self.pressure >= len(self.HOLD):
            self.defiant         = self.DEFIANT_TIME
            self.attack_cooldown = 0

    @property
    def attacking(self):
        if self.broken or self.flinch_timer > 0:
            return False
        if self.edef["ai"] == "wolf":
            return self.wolf_state in ("windup", "dash")
        return self.windup_timer > 0 or self.anim_timer > 0 or self.aim_timer > 0 or self.salvo_timer > 0

    def damage_factor(self, heavy):
        if not self.broken:
            return 1.0
        return BROKEN_DAMAGE_HEAVY if heavy else BROKEN_DAMAGE

    def _cancel_attack(self):
        self.windup_timer = self.anim_timer = self.aim_timer = 0
        self.salvo_timer  = self.salvo_count = 0
        self.lunge_dx     = self.lunge_dy = 0.0
        if self.edef["ai"] == "wolf" and self.wolf_state in ("windup", "dash"):
            self.wolf_state = "recovery"
            self.wolf_timer = 40
            self.attack_cooldown = max(self.attack_cooldown, 60)

    def ambushed(self):
        """Stabbed in the back during an attack: it breaks off, whatever it was."""
        self._cancel_attack()
        self._calm_down()

    def _push(self, kind, nx, ny, frames=None):
        time, speed = REACTIONS[kind]
        speed *= self.edef["kb_mult"]
        self.flinch_timer = max(self.flinch_timer, frames or time)
        self.flinch_dx, self.flinch_dy = nx * speed, ny * speed

    def _break(self, nx, ny):
        """Stance gone: wide open for a while."""
        self._cancel_attack()
        self._calm_down()
        self._push("stagger", nx, ny)
        self.flinch_timer  = 0
        self.broken_timer  = self.edef["broken_frames"]
        self.last_reaction = "break"

    def take_damage_swing(self, damage, kb_nx, kb_ny, hitstop=5, hit_squash=None, impact=2, stance=0, knockback=1.0):
        """Take a blow. How it is received ends up in last_reaction. Returns True when it kills."""
        self.hp       -= damage
        self.hit_stop  = hitstop
        self.hit_flash = 6
        armored = self.hyper_armor
        kind    = reaction(impact, UNSHAKEABLE if armored or self.defiant else self.edef["poise"])
        self.last_reaction = kind
        if self.broken:
            self.flinch_dx, self.flinch_dy = kb_nx * 1.2, kb_ny * 1.2
        else:
            if kind in ("stagger", "launch"):
                self._cancel_attack()
            if kind != "none":
                self._push(kind, kb_nx, kb_ny)
                self.flinch_dx *= knockback; self.flinch_dy *= knockback
            if not armored and not self.defiant and self.stance.hit(stance):
                self._break(kb_nx, kb_ny)
            elif kind != "none":
                self._under_pressure(0.35 if kind == "hitch" else 1)
        if self.hp <= 0:                    # the body flies as far as the blow was heavy
            speed = REACTIONS[("hitch", "stagger", "launch")[min(2, impact - 1)]][1] + 2
            self.flinch_dx, self.flinch_dy = kb_nx * speed, kb_ny * speed
        if kind != "none" or self.broken:
            self.scale_x, self.scale_y = hit_squash or (1.6, 0.5)
        return self.hp <= 0

    def parried(self, stagger, nx, ny):
        """The player parried this enemy. True when that breaks its stance."""
        self._cancel_attack()
        self._calm_down()
        self.attack_cooldown = max(self.attack_cooldown, stagger + 40)
        self._push("stagger", nx, ny, stagger)
        self.hit_flash = 6
        if self.stance.hit(self.PARRY_STANCE):
            self._break(nx, ny)
            return True
        return False

    # ── AI update ─────────────────────────────────────────────────────────────
    def update(self, sp_x, sp_y, is_blocked, player_facing_angle,
               player_blocking, player_flinch_cd):
        dvx  = sp_x - self.x; dvy = sp_y - self.y
        dist = math.hypot(dvx, dvy)
        # A sword swing is aimed once: near its end the enemy no longer turns with you
        committed = self.edef["ai"] == "melee" and (self.anim_timer > 0 or 0 < self.windup_timer <= 8)
        if not committed and not self.broken:
            self.fx, self.fy = normalize(dvx, dvy)

        if self.hit_stop > 0:
            self.hit_stop -= 1
            self.scale_x = lerp(self.scale_x, 1.0, 0.15)
            self.scale_y = lerp(self.scale_y, 1.0, 0.15)
            return None

        if not self.aggro:
            if dist < self.aggro_range or self.flinch_timer > 0:
                self.aggro    = True
                self.sleeping = False
            else:
                self._update_patrol(is_blocked)
                if self.anim_timer      > 0: self.anim_timer      -= 1
                if self.attack_cooldown > 0: self.attack_cooldown -= 1
                if not self.sleeping:
                    self.scale_x = lerp(self.scale_x, 1.0, 0.1)
                    self.scale_y = lerp(self.scale_y, 1.0, 0.1)
                return None

        if self.anim_timer      > 0: self.anim_timer      -= 1
        if self.attack_cooldown > 0: self.attack_cooldown -= 1

        self.scale_x = lerp(self.scale_x, 1.0, 0.15)
        self.scale_y = lerp(self.scale_y, 1.0, 0.15)

        if self.broken_timer > 0:
            self.broken_timer -= 1
            self._move(self.flinch_dx, self.flinch_dy, is_blocked)
            self.flinch_dx *= 0.8; self.flinch_dy *= 0.8
            if self.broken_timer == 0:
                self.stance.reset()
                self.attack_cooldown = max(self.attack_cooldown, 30)
            return None
        self.stance.update()
        if self.pressure_wait > 0:
            self.pressure_wait -= 1
            if self.pressure_wait == 0:
                self.pressure = 0
        if self.defiant > 0:
            self.defiant -= 1
            if self.defiant == 0 and not self.attacking:
                self._calm_down()

        if self.flinch_timer > 0:
            self.flinch_timer -= 1
            self._move(self.flinch_dx, self.flinch_dy, is_blocked)
            self.flinch_dx *= 0.8; self.flinch_dy *= 0.8
            # A wolf that is ready to leap tears itself loose from your combo
            if (self.edef["ai"] == "wolf" and self.attack_cooldown <= 0 and self.may_attack
                    and self.wolf_state in ("afstand", "recovery") and dist < 200):
                self.flinch_timer = 0
                self._start_leap()
            return None

        attack     = None
        melee_dmg  = ENEMY_MELEE_DAMAGE * self.damage_mult * self.edef.get("damage_mult", 1.0)
        arrow_dmg  = ARROW_DAMAGE       * self.damage_mult

        # ── Wolf AI ───────────────────────────────────────────────────────────
        if self.edef["ai"] == "wolf":
            ed = self.edef
            WOLF_DISTANCE = ed["standoff_dist"]
            WOLF_WINDUP_T = ed["windup_frames"]
            WOLF_DASH_T   = ed["dash_frames"]
            WOLF_REST_T   = ed["recovery_frames"]
            WOLF_SPEED    = DODGE_SPEED * ed["dash_speed_mult"]
            WOLF_DAMAGE   = ENEMY_MELEE_DAMAGE * ed["damage_mult"] * self.damage_mult

            if self.wolf_timer > 0: self.wolf_timer -= 1

            if self.wolf_state == "afstand":
                self.wolf_glow = max(0.0, self.wolf_glow - 0.05)
                if dist > WOLF_DISTANCE + 30:
                    self.scale_x = lerp(self.scale_x, 1.2, 0.1)
                    self.scale_y = lerp(self.scale_y, 0.85, 0.1)
                    self._move(self.fx * self.speed, self.fy * self.speed, is_blocked)
                elif dist < WOLF_DISTANCE - 30:
                    self._move(-self.fx * self.speed * 0.7,
                               -self.fy * self.speed * 0.7, is_blocked)
                if self.attack_cooldown <= 0 and dist < WOLF_DISTANCE + 120 and self.may_attack:
                    self._start_leap()

            elif self.wolf_state == "windup":
                self.wolf_glow = 1.0 - self.wolf_timer / WOLF_WINDUP_T
                self._time_glint(self.wolf_timer + max(0, dist - 44) / WOLF_SPEED)
                self._move(-self.fx * 0.8, -self.fy * 0.8, is_blocked)
                self.scale_x = lerp(self.scale_x, 0.65, 0.15)
                self.scale_y = lerp(self.scale_y, 1.5,  0.15)
                if math.hypot(dvx, dvy) > 5:
                    self.fx, self.fy = normalize(dvx, dvy)
                if self.wolf_timer == 0:
                    self.wolf_state       = "dash"
                    self.wolf_timer       = WOLF_DASH_T
                    self.wolf_dash_dx     = self.fx * WOLF_SPEED
                    self.wolf_dash_dy     = self.fy * WOLF_SPEED
                    self.wolf_dash_dir_x  = self.fx
                    self.wolf_dash_dir_y  = self.fy
                    self.wolf_hit_player  = False
                    self.scale_x = 1.5; self.scale_y = 0.6

            elif self.wolf_state == "dash":
                self.wolf_glow = lerp(self.wolf_glow, 0.0, 0.2)
                if not self.wolf_hit_player:
                    self._time_glint(max(0, dist - 44) / WOLF_SPEED)
                self._move(self.wolf_dash_dx, self.wolf_dash_dy, is_blocked)
                if dist < 44 and player_flinch_cd <= 0 and not self.wolf_hit_player:
                    self.wolf_hit_player = True
                    attack = ("melee",
                              self.x - self.wolf_dash_dir_x * 40,
                              self.y - self.wolf_dash_dir_y * 40,
                              WOLF_DAMAGE)
                if self.wolf_timer == 0:
                    jitter = random.randint(0, 75)
                    self._calm_down()
                    self.wolf_state      = "recovery"
                    self.wolf_timer      = WOLF_REST_T + jitter
                    self.attack_cooldown = WOLF_REST_T + jitter
                    self.scale_x = 1.4; self.scale_y = 0.7

            elif self.wolf_state == "recovery":
                self.wolf_glow = 0.0
                if dist < WOLF_DISTANCE:
                    self._move(-self.fx * self.speed, -self.fy * self.speed, is_blocked)
                if self.wolf_timer == 0:
                    self.wolf_state = "afstand"

        # ── Melee AI: step in, wind up, one committed swing ──────────────────
        elif self.edef["ai"] == "melee":
            ed = self.edef
            if self.windup_timer > 0:
                self.windup_timer -= 1
                if self.windup_timer == GLINT_LEAD - 3:
                    self._show_glint()
                if self.windup_timer > 8:
                    self._move(-self.fx * 0.5, -self.fy * 0.5, is_blocked)
                self.scale_x = lerp(self.scale_x, 0.88, 0.12)
                self.scale_y = lerp(self.scale_y, 1.15, 0.12)
                if self.windup_timer == 0:
                    self.anim_timer = ed["anim_frames"]
                    self.lunge_dx, self.lunge_dy = self.fx * ed["lunge"], self.fy * ed["lunge"]
                    self.scale_x, self.scale_y   = 1.35, 0.75
                    sound.play("swing_heavy" if ed["poise"] >= 3 else "swing")
            elif self.anim_timer > 0:
                self._move(self.lunge_dx, self.lunge_dy, is_blocked)
                self.lunge_dx *= 0.8; self.lunge_dy *= 0.8
                if ed["anim_frames"] - self.anim_timer == 3:
                    in_front = dvx * self.fx + dvy * self.fy > 0.35 * dist
                    if dist < ed["hit_range"] and in_front:
                        attack = ("melee", self.x, self.y, melee_dmg)
                if self.anim_timer <= 1:
                    self._calm_down()
            elif dist < ed["reach"] and self.attack_cooldown <= 0 and self.may_attack:
                self.windup_timer    = ed["windup_frames"]
                self.attack_cooldown = ed["attack_cooldown"] + random.randint(0, 30)
            elif self.attack_cooldown <= 0 and self.may_attack:
                self._move(self.fx * self.speed, self.fy * self.speed, is_blocked)
            else:                               # not its turn: circle around you
                keep = 105
                away = 0.9 if dist > keep + 20 else -0.7 if dist < keep - 20 else 0.0
                self._move((self.fx * away - self.fy * self.strafe * 0.55) * self.speed,
                           (self.fy * away + self.fx * self.strafe * 0.55) * self.speed, is_blocked)
                if random.random() < 0.006:
                    self.strafe *= -1

        # ── Ranged AI ─────────────────────────────────────────────────────────
        elif self.edef["ai"] == "ranged":
            ed = self.edef
            FLEE_DIST      = ed["flee_dist"]
            TARGET_DIST    = ed["target_dist"]
            AIM_FRAMES     = ed["aim_frames"]
            SALVO_SIZE     = ed["salvo_size"]
            SALVO_INTERVAL = ed["salvo_interval"]

            if dist < FLEE_DIST and self.aim_timer == 0:
                vx = -self.fx * 1.4 + self.fy * 0.5
                vy = -self.fy * 1.4 - self.fx * 0.5
                vl = math.hypot(vx, vy)
                if vl > 0: vx, vy = vx / vl, vy / vl
                self._move(vx * self.speed * 1.3, vy * self.speed * 1.3, is_blocked)
                self.scale_x = lerp(self.scale_x, 1.3, 0.12)
                self.scale_y = lerp(self.scale_y, 0.75, 0.12)
            elif self.aim_timer == 0 and self.salvo_timer == 0:
                if dist > TARGET_DIST + 30:
                    self._move(self.fx * self.speed * 0.8,
                               self.fy * self.speed * 0.8, is_blocked)
                elif dist < TARGET_DIST - 30:
                    self._move(-self.fx * 0.5, -self.fy * 0.5, is_blocked)

            if self.salvo_timer > 0:
                self.salvo_timer -= 1
                if self.salvo_timer == 0 and self.salvo_count > 0:
                    attack = ("arrow", self.x, self.y,
                              self.aim_dx * ARROW_SPEED, self.aim_dy * ARROW_SPEED,
                              arrow_dmg)
                    self.salvo_count -= 1
                    if self.salvo_count > 0:
                        self.salvo_timer = SALVO_INTERVAL

            elif self.aim_timer > 0:
                self.aim_timer -= 1
                self.fx, self.fy = self.aim_dx, self.aim_dy
                if self.aim_timer == 0:
                    self.scale_x = 1.4; self.scale_y = 0.6
                    attack = ("arrow", self.x, self.y,
                              self.aim_dx * ARROW_SPEED, self.aim_dy * ARROW_SPEED,
                              arrow_dmg)
                    if dist > FLEE_DIST * 1.5:
                        self.salvo_count = SALVO_SIZE - 1
                        self.salvo_timer = SALVO_INTERVAL

            elif self.attack_cooldown <= 0 and FLEE_DIST < dist < 400 and self.may_attack:
                cd = int(2.0 * FPS) if dist < TARGET_DIST else int(3.0 * FPS)
                self.attack_cooldown = cd + random.randint(-20, 40)
                self.aim_timer = AIM_FRAMES
                self.aim_dx    = self.fx; self.aim_dy = self.fy
                self.scale_x   = 0.8;    self.scale_y = 1.2

        # Burning DoT
        if self.burning_timer > 0:
            self.burning_timer -= 1
            self.burning_tick  -= 1
            if self.burning_tick <= 0:
                self.burning_tick = 120
                self.hp = max(0, self.hp - 8)
                self.scale_x = 1.3; self.scale_y = 0.75

        return attack

    def _start_leap(self):
        self.wolf_state = "windup"
        self.wolf_timer = self.edef["windup_frames"]
        self.glint_shown = False
        sound.play("growl")

    def _show_glint(self):
        """Tell the player: a parry works now."""
        self.glint = 14
        sound.play("glint")

    def _time_glint(self, frames_left):
        """Flash once, a fixed time before a leap or charge reaches the player."""
        if not self.glint_shown and frames_left <= GLINT_LEAD:
            self.glint_shown = True
            self._show_glint()

    def _update_patrol(self, is_blocked):
        if self.sleeping:
            # Sleeping wolves stay still and flat
            self.scale_x = lerp(self.scale_x, 1.4, 0.05)
            self.scale_y = lerp(self.scale_y, 0.6, 0.05)
            return
        self.patrol_timer -= 1
        if self.patrol_timer <= 0:
            self.patrol_angle += random.uniform(-1.2, 1.2)
            self.patrol_timer  = random.randint(60, 180)
        px = math.cos(self.patrol_angle) * self.speed * 0.3
        py = math.sin(self.patrol_angle) * self.speed * 0.3
        self._move(px, py, is_blocked)
        self.scale_x = lerp(self.scale_x, 1.1, 0.06)
        self.scale_y = lerp(self.scale_y, 0.92, 0.06)

    def _move(self, vx, vy, is_blocked):
        r  = self.radius - 2
        nx = self.x + vx; ny = self.y + vy
        if not any(is_blocked(int((nx + ox) // TILE), int((self.y + oy) // TILE))
                   for ox in (-r, 0, r) for oy in (-r, 0, r)):
            self.x = nx
        if not any(is_blocked(int((self.x + ox) // TILE), int((ny + oy) // TILE))
                   for ox in (-r, 0, r) for oy in (-r, 0, r)):
            self.y = ny

    def apply_separation(self, all_enemies):
        """Push away from nearby enemies so they don't stack."""
        if not self.aggro or self.flinch_timer > 0:
            return
        SEP_RADIUS = 48
        SEP_FORCE  = 0.5
        sx = sy = 0.0
        for other in all_enemies:
            if other is self:
                continue
            dx = self.x - other.x
            dy = self.y - other.y
            d  = math.hypot(dx, dy)
            if 0 < d < SEP_RADIUS:
                strength = (SEP_RADIUS - d) / SEP_RADIUS
                sx += (dx / d) * strength
                sy += (dy / d) * strength
        if sx or sy:
            self.x += sx * SEP_FORCE
            self.y += sy * SEP_FORCE

    # ── Drawing ───────────────────────────────────────────────────────────────
    SPRITES = {"wolf": "wolf", "ranged": "archer", "melee": "swordsman", "iron_warden": "warden"}

    def corpse(self):
        """Body that stays behind when this enemy dies."""
        sword = None
        if self.edef["ai"] == "melee":
            sword = "heavy" if self.type == "iron_warden" else "light"
        return graphics.Corpse(self.body, self.x, self.y, self.fx, self.fy,
                               (self.flinch_dx * 0.5, self.flinch_dy * 0.5), sword, jolt=self.jolt)

    def animate(self):
        """Once per tick: tell the body what this enemy is doing."""
        t, who = self.body.clock, self.body.who
        x, y   = self.body.place or (self.x, self.y)
        self.still = 0 if math.hypot(self.x - x, self.y - y) > 0.15 else self.still + 1
        anim, spot = "walk" if self.still < 6 else "idle", 0
        if who == "wolf":
            if self.sleeping:                 anim = "sleep"
            elif self.flinch_timer > 0 or self.broken: anim = "hurt"
            elif self.wolf_state == "windup": anim, spot = "crouch", t / 5
            elif self.wolf_state == "dash":   anim = "leap"
        elif self.broken:                     anim, spot = "broken", t / 10
        elif self.flinch_timer > 0:           anim = "hurt"
        elif self.windup_timer > 0:           anim = "swing"
        elif who == "archer":
            if self.aim_timer > 0:            anim, spot = "aim", 2 * (1 - self.aim_timer / (self.edef["aim_frames"] + 1))
        elif self.anim_timer > 0:             anim, spot = "swing", graphics.slash_spot(self._swing_angle(), 1)
        self.body.update(self.x, self.y, math.atan2(self.fy, self.fx), anim, spot)

    def _swing_angle(self):
        """Sword angle relative to facing during a melee attack."""
        prog = 1.0 - self.anim_timer / self.edef.get("anim_frames", 20)
        # The hit lands on the third frame, so the blade starts fast and then slows down
        return -100 + (1 - (1 - max(0.0, prog)) ** 3) * 185

    def draw(self, surface, cam_x, cam_y):
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        r  = self.radius
        heavy = self.type == "iron_warden"
        head  = sy - r - (36 if heavy else 26)    # top of the sprite, for health bar and effects

        glow = None
        if self.hit_flash > 0:
            self.hit_flash -= 1
            glow = graphics.WHITE_FLASH if self.last_reaction != "none" else (70, 70, 80)
        elif self.wolf_glow > 0.1:          # wolf telegraphs its leap
            g    = self.wolf_glow
            glow = (int(130 * g), int(90 * g), int(20 * g))
        # A sleeping wolf already lies flat; squashing it again looks wrong
        qx, qy = (1.0, 1.0) if self.sleeping else (self.scale_x, self.scale_y)
        image = self.body.picture()
        sword = None
        if self.edef["ai"] == "melee":
            fh = math.degrees(math.atan2(self.fy, self.fx))
            if self.broken:             yaw, pitch = fh + 40, -40
            elif self.windup_timer > 0: yaw, pitch = fh - 125, 0
            elif self.anim_timer > 0:   yaw, pitch = fh + self._swing_angle(), 0
            else:                       yaw, pitch = fh + 18, -38
            hx, hy, depth = self.body.hand(1)
            hx, hy = hx * (1 + (qx - 1) * graphics.SQUASH), graphics.FEET + hy * (1 + (qy - 1) * graphics.SQUASH)
            k      = graphics.bend_at(graphics.FEET - hy)       # the weapon goes along with a jolt
            grip   = (sx + hx + self.jolt.x * k, sy + hy + self.jolt.y * k)
            busy   = not self.broken and (self.windup_timer > 0 or self.anim_timer > 0)
            tip    = graphics.blade_tip(grip, yaw, pitch, self.edef["blade"], even=0.0 if busy else 1.0)
            depth += math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)) * 5
            sword  = lambda: graphics.draw_held(surface, "greatsword" if heavy else "sword", grip, tip,
                                                "steel" if heavy else "skin")
        graphics.draw_shadow(surface, sx, sy, r + 4, self.body.shadow)
        if sword and depth < 0: sword()
        graphics.draw_sprite(surface, image, sx, sy, qx, qy, glow, jolt=self.jolt)
        if sword and depth >= 0: sword()

        if self.sleeping:
            bob = int(math.sin(pygame.time.get_ticks() * 0.0015) * 5)
            graphics.draw_snore(surface, sx, sy - r - 12 + bob)

        if self.burning_timer > 0:
            puls   = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.015)
            burn_r = int(r * 1.4 + puls * 6)
            burn_a = int(120 + puls * 80)
            bs     = pygame.Surface((burn_r * 2 + 4, burn_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(bs, (255, int(80 + puls * 60), 0, burn_a),
                               (burn_r + 2, burn_r + 2), burn_r)
            surface.blit(bs, (sx - burn_r - 2, sy - burn_r - 2))

        bw    = r * 3
        ratio = max(0, self.hp / self.hp_max)
        pygame.draw.rect(surface, (80, 20, 20),  (sx - bw//2, head - 10, bw, 6))
        pygame.draw.rect(surface, (220, 60, 60), (sx - bw//2, head - 10, int(bw * ratio), 6))
        if self.broken or self.stance.value < self.stance.max:
            part = self.broken_timer / self.edef["broken_frames"] if self.broken else self.stance.value / self.stance.max
            pygame.draw.rect(surface, (46, 40, 30), (sx - bw//2, head - 3, bw, 3))
            pygame.draw.rect(surface, (255, 226, 110) if self.broken else (214, 190, 140),
                             (sx - bw//2, head - 3, int(bw * part), 3))
        if self.broken:
            graphics.draw_stars(surface, sx, head + 6, 15)
        if self.glint > 0:
            self.glint -= 1
            graphics.draw_glint(surface, sx + self.fx * 12, sy - 20 + self.fy * 8, 1 - abs(self.glint - 7) / 7)

        if self.type == "ranged":
            aim_t = self.aim_timer
            if aim_t > 0:
                AIM_FRAMES = self.edef.get("aim_frames", 35)
                charge   = 1.0 - aim_t / AIM_FRAMES
                puls     = abs(math.sin(aim_t * 0.25))
                aim_kl   = (255, int(80 - charge * 60), int(80 - charge * 60))
                aim_len  = int(80 + charge * 80)
                aim_rad  = math.atan2(self.aim_dy, self.aim_dx)
                for seg in range(0, aim_len, 6):
                    t_seg = seg / aim_len
                    alpha = int((0.3 + 0.7 * charge) * (1 - t_seg * 0.7) * 220 * puls)
                    r_dot = max(1, int((1 - t_seg) * (3 + charge * 4)))
                    px3   = int(sx + math.cos(aim_rad) * (20 + seg))
                    py3   = int(sy + math.sin(aim_rad) * (20 + seg))
                    dot_s = pygame.Surface((r_dot * 2 + 2, r_dot * 2 + 2), pygame.SRCALPHA)
                    pygame.draw.circle(dot_s, (*aim_kl, alpha), (r_dot + 1, r_dot + 1), r_dot)
                    surface.blit(dot_s, (px3 - r_dot - 1, py3 - r_dot - 1))


# ══════════════════════════════════════════════════════════════════════════════
#  BOSS  —  The Ancient Bear
# ══════════════════════════════════════════════════════════════════════════════

class Boss:
    marked = 0
    stuck  = ()

    def __init__(self, x, y, damage_mult=1.0, boss_type="forest_warrior"):
        self.x = float(x); self.y = float(y)
        self.type        = "boss"
        self.boss_type   = boss_type
        self.bdef        = get_boss(boss_type)
        self.id          = Enemy.new_id()
        self.hp_max      = self.bdef["hp"] * damage_mult
        self.hp          = self.hp_max
        self.radius      = self.bdef["radius"]
        self.damage_mult = damage_mult
        self.exp_value   = int(self.bdef.get("exp", 150) * damage_mult)

        self.fx = 0.0; self.fy = 1.0
        self.scale_x = 1.0; self.scale_y = 1.0
        self.hit_stop      = 0
        self.jolt          = Jolt()
        self.last_reaction = "none"
        self.stance        = Stance(self.bdef["stance"], delay=240, regen=0.35)
        self.glint         = 0      # flash that says: this can be parried
        self.hit_kind      = "melee"   # attack that is hitting the player now, set by the level
        self.push_dx       = 0.0; self.push_dy = 0.0
        self.anim_timer = 0

        self.state        = "volgen"
        self.state_timer  = 0
        self.attack_cooldown = 60

        self.charge_dx         = 0.0; self.charge_dy = 0.0
        self.charge_hit_player = False

        self.shockwave_rings = []

        # Jump attack state
        self.jump_target_x = 0.0; self.jump_target_y = 0.0
        self.jump_origin_x = 0.0; self.jump_origin_y = 0.0
        self.jump_height   = 0.0   # visual height (0 = ground)
        self.jump_landed   = False

        self.aggro     = True
        self.group_id  = 0
        self.burning_timer = 0; self.burning_tick = 0

        # Sprite animation
        self.body     = puppet.Creature("bear", math.pi / 2)
        self.still    = 9
        self.look     = math.pi / 2     # direction the sprite faces, turns with some weight

        # Cache attack data for quick access
        self._atk = self.bdef["attacks"]

    @property
    def broken(self): return self.state == "broken"

    @property
    def attacking(self): return self.state not in ("volgen", "recovery", "broken", "reel", "jump_land")

    def damage_factor(self, heavy):
        if not self.broken:
            return 1.0
        return BROKEN_DAMAGE_HEAVY if heavy else BROKEN_DAMAGE

    def _stop(self, state, frames, nx, ny, push):
        """Interrupt whatever it was doing."""
        self.state, self.state_timer = state, frames
        self.anim_timer   = 0
        self.lunge_frames = 0
        self.charge_dx    = self.charge_dy = 0.0
        self._stamp_warn_prog = 0.0
        self.push_dx, self.push_dy = nx * push, ny * push

    def _break(self, nx, ny):
        self._stop("broken", self.bdef["broken_frames"], nx, ny, 5)
        self.last_reaction = "break"

    def take_damage_swing(self, damage, kb_nx, kb_ny, hitstop=5, hit_squash=None, impact=2, stance=0, knockback=1.0):
        """A blow never moves the boss, but it does wear down its stance."""
        self.last_reaction = "hitch"
        self.hp      -= damage
        self.hit_stop = 3
        self.scale_x, self.scale_y = 1.15, 0.88
        if not self.broken and self.state != "jump_air" and self.stance.hit(stance):
            self._break(kb_nx, kb_ny)
        return self.hp <= 0

    def parried(self, stagger, nx, ny):
        """A parry makes it reel; enough of them break its stance."""
        kind = self.hit_kind
        self._stop("reel", self.bdef["parry_stun"][kind], nx, ny, 6)
        if self.stance.hit(self.bdef["parry_stance"][kind]):
            self._break(nx, ny)
            return True
        return False

    def _show_glint(self):
        self.glint = 14
        sound.play("glint")

    def _time_glint(self, frames_left):
        """Flash once, a fixed time before a leap or charge reaches the player."""
        if not self.glint_shown and frames_left <= GLINT_LEAD:
            self.glint_shown = True
            self._show_glint()

    def update(self, sp_x, sp_y, is_blocked, player_facing_angle,
               player_blocking, player_flinch_cd):
        dvx  = sp_x - self.x; dvy = sp_y - self.y
        dist = math.hypot(dvx, dvy)
        self.fx, self.fy = normalize(dvx, dvy)

        if self.hit_stop > 0:
            self.hit_stop -= 1
            self.scale_x = lerp(self.scale_x, 1.0, 0.12)
            self.scale_y = lerp(self.scale_y, 1.0, 0.12)
            return None, False

        if self.anim_timer      > 0: self.anim_timer      -= 1
        if self.attack_cooldown > 0: self.attack_cooldown -= 1
        if self.state_timer     > 0: self.state_timer     -= 1

        if not self.broken:
            self.stance.update()
        if abs(self.push_dx) + abs(self.push_dy) > 0.2:
            self._move(self.push_dx, self.push_dy, is_blocked)
            self.push_dx *= 0.85; self.push_dy *= 0.85

        self.scale_x = lerp(self.scale_x, 1.0, 0.1)
        self.scale_y = lerp(self.scale_y, 1.0, 0.1)

        bd     = self.bdef
        spd    = bd["speed"]
        attack = None

        if self.state == "volgen":
            if dist > self._atk["melee"]["reach"] + 15:
                self.scale_x = lerp(self.scale_x, 1.15, 0.08)
                self.scale_y = lerp(self.scale_y, 0.88, 0.08)
                self._move(self.fx * spd, self.fy * spd, is_blocked)
            if self.attack_cooldown <= 0:
                self._choose_attack(dist)

        elif self.state in ("broken", "reel"):
            if self.state_timer == 0:
                if self.broken:
                    self.stance.reset()
                self.state           = "recovery"
                self.state_timer     = 20
                self.attack_cooldown = 45

        elif self.state == "melee_windup":
            ma = self._atk["melee"]
            if self.state_timer == GLINT_LEAD - 3:
                self._show_glint()
            self._move(-self.fx * 0.6, -self.fy * 0.6, is_blocked)
            self.scale_x = lerp(self.scale_x, 0.7,  0.12)
            self.scale_y = lerp(self.scale_y, 1.45, 0.12)
            if self.state_timer == 0:
                self.combo_hit_index = 0
                lunge_spd = ma.get("lunge_speeds", [6.5])[0]
                self.state        = "melee_attack"
                self.state_timer  = ma["frames"]
                self.anim_timer   = ma["frames"]
                self.scale_x      = 1.6; self.scale_y = 0.5
                self.lunge_dx     = self.fx * lunge_spd
                self.lunge_dy     = self.fy * lunge_spd
                self.lunge_frames = 10

        elif self.state == "melee_attack":
            ma = self._atk["melee"]
            if getattr(self, "lunge_frames", 0) > 0:
                self._move(self.lunge_dx, self.lunge_dy, is_blocked)
                self.lunge_dx    *= 0.75
                self.lunge_dy    *= 0.75
                self.lunge_frames -= 1
            if self.state_timer == ma["frames"] - 3:    # the claw lands during the lunge
                attack = ("melee", self.x, self.y, ma["damage"] * self.damage_mult)
            if (self.state_timer == GLINT_LEAD - 3 - ma.get("combo_gap", 10)
                    and self.combo_hit_index < ma.get("combo_hits", 1) - 1):
                self._show_glint()              # the next swipe is coming
            if self.state_timer == 0:
                combo_hits = ma.get("combo_hits", 1)
                if getattr(self, "combo_hit_index", 0) < combo_hits - 1:
                    self.state       = "melee_combo_gap"
                    self.state_timer = ma.get("combo_gap", 10)
                else:
                    self.state           = "recovery"
                    self.state_timer     = ma["recovery"]
                    self.attack_cooldown = ma["cooldown"]

        elif self.state == "melee_combo_gap":
            ma = self._atk["melee"]
            # Drift licht naar voren tussen hits
            self._move(self.fx * 2.0, self.fy * 2.0, is_blocked)
            self.scale_x = lerp(self.scale_x, 1.0, 0.2)
            self.scale_y = lerp(self.scale_y, 1.0, 0.2)
            if self.state_timer == 0:
                self.combo_hit_index = getattr(self, "combo_hit_index", 0) + 1
                lunge_speeds = ma.get("lunge_speeds", [6.5, 9.0, 12.0])
                idx       = min(self.combo_hit_index, len(lunge_speeds) - 1)
                lunge_spd = lunge_speeds[idx]
                self.state        = "melee_attack"
                self.state_timer  = ma["frames"]
                self.anim_timer   = ma["frames"]
                self.scale_x      = 1.6; self.scale_y = 0.5
                self.lunge_dx     = self.fx * lunge_spd
                self.lunge_dy     = self.fy * lunge_spd
                self.lunge_frames = int(10 + self.combo_hit_index * 3)

        elif self.state == "charge_windup":
            ca = self._atk["charge"]
            windup_total = self._charge_windup_frames()
            self._time_glint(self.state_timer + max(0, dist - self.radius - 30) / ca["speed"])
            self._move(-self.fx * 0.5, -self.fy * 0.5, is_blocked)
            self.scale_x = lerp(self.scale_x, 0.6, 0.12)
            self.scale_y = lerp(self.scale_y, 1.6, 0.12)
            if self.state_timer == windup_total // 2:
                self.charge_dx         = self.fx * ca["speed"]
                self.charge_dy         = self.fy * ca["speed"]
                self.charge_hit_player = False
            if self.state_timer == 0:
                if self.charge_dx == 0 and self.charge_dy == 0:
                    self.charge_dx         = self.fx * ca["speed"]
                    self.charge_dy         = self.fy * ca["speed"]
                    self.charge_hit_player = False
                self.state       = "charge"
                self.state_timer = ca["duration"]
                self.scale_x = 1.7; self.scale_y = 0.45

        elif self.state == "charge":
            ca = self._atk["charge"]
            self._move(self.charge_dx, self.charge_dy, is_blocked)
            if not self.charge_hit_player:
                self._time_glint(max(0, dist - self.radius - 30) / ca["speed"])
            if (dist < self.radius + 30 and not self.charge_hit_player
                    and player_flinch_cd <= 0):
                self.charge_hit_player = True
                attack = ("charge", self.x, self.y,
                          ca["damage"] * self.damage_mult)
            if self.state_timer == 0:
                cd_mult = 1.0
                self.state       = "recovery"
                self.state_timer = ca["recovery"]
                self.attack_cooldown = int(ca["cooldown"] * cd_mult)

        elif self.state == "stamp_windup":
            sa = self._atk["stamp"]
            windup_t = sa["windup"]
            prog = 1.0 - self.state_timer / max(1, windup_t)
            # Boss raises up (stretches tall)
            self.scale_x = lerp(self.scale_x, 0.65, 0.12)
            self.scale_y = lerp(self.scale_y, 1.6,  0.12)
            # Store stamp warning progress for draw
            self._stamp_warn_prog = prog
            if self.state_timer == 0:
                self.state       = "stamp_active"
                self.state_timer = sa["active"]
                self.scale_x = 2.0; self.scale_y = 0.3
                self._stamp_warn_prog = 0.0
                self.shockwave_rings = [{"x": self.x, "y": self.y, "r": 0,
                                         "max_r": sa["max_radius"], "alpha": 220,
                                         "hit_player": False}]

        elif self.state == "stamp_active":
            sa = self._atk["stamp"]
            if self.state_timer == 0:
                self.state       = "recovery"
                self.state_timer = sa["recovery"]
                self.attack_cooldown = sa["cooldown"]

        elif self.state == "jump_windup":
            # Crouching before jump — squash down
            self.scale_x = lerp(self.scale_x, 1.4, 0.12)
            self.scale_y = lerp(self.scale_y, 0.5, 0.12)
            if self.state_timer == 0:
                ja = self._atk["jump"]
                self.state       = "jump_air"
                self.state_timer = ja["airtime"]
                self.scale_x = 0.6; self.scale_y = 1.5
                self.jump_landed = False

        elif self.state == "jump_air":
            # Boss is in the air — parabolic height curve
            ja       = self._atk["jump"]
            progress = 1.0 - self.state_timer / max(1, ja["airtime"])
            self.jump_height = math.sin(progress * math.pi) * 120  # peak at midpoint
            # Lerp position toward target
            t = progress
            self.x = lerp(self.jump_origin_x, self.jump_target_x, t)
            self.y = lerp(self.jump_origin_y, self.jump_target_y, t)
            if self.state_timer == 0:
                # Land!
                self.jump_height = 0.0
                self.jump_landed = True
                self.state       = "jump_land"
                self.state_timer = ja["stun_duration"]
                self.scale_x = 2.0; self.scale_y = 0.3
                attack = ("jump_land", self.x, self.y,
                          ja["land_damage"] * self.damage_mult)

        elif self.state == "jump_land":
            # Boss is stunned after landing — punish window
            ja = self._atk["jump"]
            self.jump_height = 0.0
            if self.state_timer == 0:
                cd_mult = 1.0
                self.state       = "recovery"
                self.state_timer = 20
                self.attack_cooldown = int(ja["cooldown"] * cd_mult)

        elif self.state == "recovery":
            if dist < 120:
                self._move(-self.fx * spd * 0.6, -self.fy * spd * 0.6, is_blocked)
            if self.state_timer == 0:
                self.state = "volgen"

        for ring in self.shockwave_rings:
            ring["r"]    += self._atk["stamp"]["ring_speed"]
            ring["alpha"] = max(0, int(ring["alpha"] * (1 - ring["r"] / ring["max_r"])))
        self.shockwave_rings = [rg for rg in self.shockwave_rings if rg["r"] < rg["max_r"]]

        if self.burning_timer > 0:
            self.burning_timer -= 1
            self.burning_tick  -= 1
            if self.burning_tick <= 0:
                self.burning_tick = 120
                self.hp = max(0, self.hp - 8)
                self.scale_x = 1.3; self.scale_y = 0.75

        return attack, False

    def _windup_mult(self):
        return 1.0

    def _choose_attack(self, dist):
        for rule in self.bdef["attack_priority"]:
            if rule.get("phase2_only", False):
                continue  # phase2 removed — skip phase2-only attacks
            if dist < rule.get("min_range", 0):
                continue
            if "max_range" in rule and dist > rule["max_range"]:
                continue
            if random.random() < rule["weight"]:
                getattr(self, f"_start_{rule['attack']}")()
                return
        self._start_melee()

    def _start_melee(self):
        self.state           = "melee_windup"
        self.state_timer     = int(self._atk["melee"]["windup"] * self._windup_mult())
        self.combo_hit_index = 0

    def _start_charge(self):
        self.state       = "charge_windup"
        self.glint_shown = False
        self.state_timer = self._charge_windup_frames()
        self.charge_dx   = 0.0; self.charge_dy = 0.0

    def _charge_windup_frames(self):
        return int(self._atk["charge"]["windup"] * self._windup_mult())

    def _start_stamp(self):
        self.state       = "stamp_windup"
        self.state_timer = self._atk["stamp"]["windup"]

    def _start_jump(self):
        ja = self._atk["jump"]
        self.state       = "jump_windup"
        self.state_timer = int(ja["windup"] * self._windup_mult())
        # Lock target at player's current position
        self.jump_target_x = self.x + self.fx * 200  # will be overridden in update_boss
        self.jump_target_y = self.y + self.fy * 200
        self.jump_origin_x = self.x
        self.jump_origin_y = self.y
        self.jump_height   = 0.0
        self.jump_landed   = False

    def _move(self, vx, vy, is_blocked):
        r  = self.radius - 2
        nx = self.x + vx; ny = self.y + vy
        if not any(is_blocked(int((nx + ox) // TILE), int((self.y + oy) // TILE))
                   for ox in (-r, 0, r) for oy in (-r, 0, r)):
            self.x = nx
        if not any(is_blocked(int((self.x + ox) // TILE), int((ny + oy) // TILE))
                   for ox in (-r, 0, r) for oy in (-r, 0, r)):
            self.y = ny

    # ── Drawing ───────────────────────────────────────────────────────────────
    def corpse(self):
        return graphics.Corpse(self.body, self.x, self.y, math.cos(self.look), math.sin(self.look), stays=True, jolt=self.jolt)

    def _turn(self):
        """Turn the sprite. A heavy animal does not spin around while it strikes, lands or lies stunned."""
        if self.state in ("melee_attack", "stamp_active", "jump_land", "broken", "reel"):
            return
        target, speed = math.atan2(self.fy, self.fx), 0.10
        if self.state in ("charge_windup", "charge") and (self.charge_dx or self.charge_dy):
            target, speed = math.atan2(self.charge_dy, self.charge_dx), 0.25
        elif self.state == "jump_air":
            target = math.atan2(self.jump_target_y - self.jump_origin_y, self.jump_target_x - self.jump_origin_x)
            speed  = 0.25
        diff = (target - self.look + math.pi) % math.tau - math.pi
        self.look += max(-speed, min(speed, diff))

    def animate(self):
        """Once per tick: tell the body what the bear is doing."""
        self._turn()
        x, y  = self.body.place or (self.x, self.y)
        self.still = 0 if math.hypot(self.x - x, self.y - y) > 0.15 else self.still + 1
        t     = self.body.clock
        state = self.state
        atk   = self._atk
        def prog(total): return max(0.0, min(0.999, 1.0 - self.state_timer / max(1, total)))
        swipe = "swipe_l" if getattr(self, "combo_hit_index", 0) % 2 else "swipe_r"

        if state == "melee_windup":      anim, i = "windup", prog(atk["melee"]["windup"]) * 3
        elif state == "melee_attack":    anim, i = swipe, min(4, prog(atk["melee"]["frames"]) * 7)
        elif state == "melee_combo_gap": anim, i = swipe, 4
        elif state == "charge_windup":   anim, i = "scrape", t / 5
        elif state == "charge":          anim, i = "charge", 0
        elif state == "stamp_windup":    anim, i = "rear", min(3, prog(atk["stamp"]["windup"]) * 5)
        elif state == "stamp_active":    anim, i = "slam", 0
        elif state == "broken":          anim, i = "stun", t / 9
        elif state == "reel":            anim, i = "rear", 1 if self.state_timer > 14 else 0
        elif state == "jump_windup":     anim, i = "jump", 0
        elif state == "jump_air":        anim, i = "jump", 1 + prog(atk["jump"]["airtime"]) * 3
        elif state == "jump_land":
            anim, i = ("slam", 0) if prog(atk["jump"]["stun_duration"]) < 0.15 else ("stun", t / 9)
        elif self.shockwave_rings:       anim, i = "slam", 1
        elif self.still < 6:             anim, i = "walk", 0
        else:                            anim, i = "idle", 0
        self.body.update(self.x, self.y, self.look, anim, i, turn=1)

    def draw_ground_effects(self, surface, cam_x, cam_y):
        """Warnings and shockwaves: under every character, at exactly the size that hits."""
        sx, sy = int(self.x - cam_x), int(self.y - cam_y)
        if self.state in ("jump_windup", "jump_air"):
            ja    = self._atk["jump"]
            total = ja["windup"] + ja["airtime"]
            left  = self.state_timer + (ja["airtime"] if self.state == "jump_windup" else 0)
            graphics.draw_danger_circle(surface, int(self.jump_target_x - cam_x), int(self.jump_target_y - cam_y),
                                        ja["land_radius"], 1.0 - left / total)
        elif self.state == "charge_windup":
            ca     = self._atk["charge"]
            locked = bool(self.charge_dx or self.charge_dy)
            dx, dy = normalize(self.charge_dx, self.charge_dy) if locked else (self.fx, self.fy)
            graphics.draw_danger_lane(surface, sx, sy, dx, dy, ca["speed"] * ca["duration"], self.radius,
                                      1.0 - self.state_timer / max(1, self._charge_windup_frames()), locked)
        elif self.state == "stamp_windup":
            graphics.draw_danger_circle(surface, sx, sy, self._atk["stamp"]["max_radius"],
                                        getattr(self, "_stamp_warn_prog", 0.0))
        for ring in self.shockwave_rings:
            t = ring["r"] / ring["max_r"]       # the blow hits the whole circle at once, so the wave is fast
            if t < 0.4:
                graphics.draw_shockwave(surface, int(ring["x"] - cam_x), int(ring["y"] - cam_y),
                                        ring["max_r"] * min(1.0, 0.25 + t * 4), int(235 * (1 - t / 0.4)))

    def draw(self, surface, cam_x, cam_y):
        sx, sy  = int(self.x - cam_x), int(self.y - cam_y)
        r       = self.radius
        body_sy = sy - int(self.jump_height)

        glow = None
        if self.hit_stop > 0:
            glow = (70, 70, 70)
        elif self.state == "melee_windup":      # fur flares up before a swipe
            p    = 1.0 - self.state_timer / max(1, self._atk["melee"]["windup"])
            glow = (int(90 * p), int(24 * p), 0)

        graphics.draw_shadow(surface, sx, sy, int((r + 14) * max(0.45, 1.0 - self.jump_height / 200)), self.body.shadow, self.jump_height)
        graphics.draw_sprite(surface, self.body.picture(), sx, body_sy, self.scale_x, self.scale_y, glow, squash=0.15, jolt=self.jolt)

        if self.state == "melee_attack":
            prog = 1.0 - self.state_timer / self._atk["melee"]["frames"]
            direction = 1 if getattr(self, "combo_hit_index", 0) % 2 else -1
            graphics.draw_claw_slash(surface, sx, sy, math.degrees(self.look), prog, direction, 100)

        if self.state in ("jump_land", "broken"):   # stunned: stars around the head
            graphics.draw_stars(surface, sx + math.cos(self.look) * 50, sy + math.sin(self.look) * 38 - 34, 24)
        if self.glint > 0:
            self.glint -= 1
            graphics.draw_glint(surface, sx + math.cos(self.look) * 52, body_sy - 26 + math.sin(self.look) * 34,
                                1.5 * (1 - abs(self.glint - 7) / 7))

        if self.burning_timer > 0:
            puls = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.015)
            br   = int(r * 1.4 + puls * 8)
            bs   = pygame.Surface((br * 2 + 4, br * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(bs, (255, int(80 + puls * 60), 0, int(120 + puls * 80)), (br + 2, br + 2), br)
            surface.blit(bs, (sx - br - 2, body_sy - br - 2))


# ══════════════════════════════════════════════════════════════════════════════
#  ARROW
# ══════════════════════════════════════════════════════════════════════════════

class Arrow:
    def __init__(self, x, y, dx, dy, damage=None):
        self.x = float(x); self.y = float(y)
        self.dx     = dx; self.dy = dy
        self.damage = damage if damage is not None else ARROW_DAMAGE

    def update(self, is_blocked):
        self.x += self.dx; self.y += self.dy
        return is_blocked(int(self.x // TILE), int(self.y // TILE))

    def draw(self, surface, cam_x, cam_y):
        graphics.draw_arrow(surface, int(self.x - cam_x), int(self.y - cam_y), self.dx, self.dy)
