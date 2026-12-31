# entities.py - Player, Enemy, Boss, Arrow
import math, random
import pygame
from constants import *
from weapons import (get_weapon, get_shield, combo_step_data, combo_length, is_finisher,
                     is_heavy)
from stance import Stance, reaction, REACTIONS, UNSHAKEABLE, BROKEN_DAMAGE, BROKEN_DAMAGE_HEAVY
from enemy_defs import get_enemy
from boss_defs import get_boss
from armor import armor_mod
import graphics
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


def lerp(a, b, t):
    return a + (b - a) * t


# ══════════════════════════════════════════════════════════════════════════════
#  PLAYER
# ══════════════════════════════════════════════════════════════════════════════

class Player:
    def __init__(self, x, y, save):
        self.x = float(x); self.y = float(y)
        self.fx = 0.0; self.fy = -1.0
        self.save        = save
        self.hp          = get_max_hp(save)
        self.hp_max      = get_max_hp(save)
        self.stamina     = get_max_stamina(save)
        self.stamina_max = get_max_stamina(save)

        # Movement / dodge
        self.dodge_timer         = 0
        self.dodge_cooldown      = 0
        self.dodge_dx            = 0.0
        self.dodge_dy            = 0.0
        self.dodge_burst_pending = False
        
        # Charge dash (gap-closer from dodge or sprint)
        self.charge_timer  = 0
        self.charge_dx     = 0.0
        self.charge_dy     = 0.0
        self.is_charging   = False
        self._sprint_active = False

        # Damage / flinch
        self.flinch_timer    = 0
        self.flinch_cooldown = 0
        self.flinch_dx       = 0.0
        self.flinch_dy       = 0.0
        self.hit_flash_timer = 0
        self.stamina_delay   = 0

        # Hit tracking
        self.hit_ids = set()

        # Combo system
        self.combo_step          = 0
        self.combo_timer         = 0
        self.combo_window        = 0
        self.combo_reset_timer   = 0
        self.dash_strike_window  = 0
        self.is_dash_strike      = False
        self.finisher_windup     = 0      # frames until the swing being wound up fires
        self.windup_step         = 0      # ... and which combo step that is
        self.swing_cooldown      = 0
        self.post_combo_cooldown = 0
        self._combo_idle_timer   = 0
        self.step_in             = 0.0    # forward speed of the current swing

        # Heavy attack: hold the attack button, release to strike
        self.button_held   = 0
        self.heavy_hold    = 0            # frames charged so far
        self.heavy_power   = 0.0          # 0..1, charge of the swing being made
        self.heavy_release = False

        # A press that comes slightly too early is remembered for a few frames
        self.attack_buffer = 0
        self.dodge_buffer  = 0
        self._post_combo_triggered = False

        # Facing lock
        self.lock_fx       = 0.0
        self.lock_fy       = 1.0
        self.facing_locked = False
        self.aim_x, self.aim_y = 0.0, 1.0      # where the mouse points, also while locked

        # Shield / guard break / parry
        self.guard_break_timer = 0
        self.shield_broken     = False
        self.parry_timer       = 0
        self.parry_cooldown    = 0

        # Squash & stretch
        self.scale_x = 1.0
        self.scale_y = 1.0

        # Movement direction
        self.move_dx = 0.0
        self.move_dy = 0.0

        self.tick = 0

        # Sprite animation
        self.walker     = graphics.Walker(self.x, self.y)
        self.anim_state = "idle"
        self.anim_tick  = 0
        graphics.set_outfit(save.get("armor"))

    # ── Properties ────────────────────────────────────────────────────────────
    @property
    def alive(self): return self.hp > 0

    @property
    def can_attack(self): return self.flinch_timer == 0

    # ── Equipment helpers ────────────────────────────────────────────────────
    def _weapon(self):
        return get_weapon(self.save.get("main_hand", "sword"))

    def _attack_cost(self, weapon):
        return weapon["stamina_cost"] * armor_mod(self.save, "attack_stamina")

    def _shield(self):
        if self._weapon().get("two_handed"):
            return None
        return get_shield(self.save.get("off_hand"))

    def _has_shield(self):
        return self._shield() is not None

    def _can_block(self):
        """Can the player block? True if shield equipped OR weapon has can_block."""
        if self._shield() is not None:
            return True
        return self._weapon().get("can_block", False)

    def _block_stats(self):
        """Return (stamina_cost, block_reduction, parry_window, parry_stagger) from shield or weapon."""
        shield = self._shield()
        if shield:
            return (shield["stamina_cost"], shield.get("block_reduction", 0.7),
                    shield["parry_window"], shield["parry_stagger"])
        weapon = self._weapon()
        if weapon.get("can_block"):
            return (weapon["block_stamina"], weapon["block_reduction"],
                    weapon["parry_window"], weapon["parry_stagger"])
        return None

    def block_leak(self):
        """Part of the damage that gets through a block."""
        return 1.0 - self._block_stats()[1]

    def has_item(self, key):
        return key in self.save.get("items", [])

    def has_active_effect(self, key):
        return self.save.get("active_effects", {}).get(key, 0) > 0

    # ── Attack input ──────────────────────────────────────────────────────────
    RADIUS        = 13
    ATTACK_BUFFER = 14
    DODGE_BUFFER  = 9
    HOLD_FRAMES   = 13      # holding the button this long starts a heavy attack
    HEAVY_MIN     = 12      # shortest charge
    HEAVY_WAIT    = 45      # frames you can hold a full charge
    HEAVY_COST    = 1.6     # stamina compared to a normal hit
    PARRY_RETRY   = 26      # frames before another parry: mashing does not work

    def _can_swing(self):
        return (self.combo_timer == 0 and self.finisher_windup == 0 and self.heavy_hold == 0
                and self.swing_cooldown == 0 and self.post_combo_cooldown == 0
                and self.charge_timer == 0 and self.dodge_timer == 0 and self.can_attack)

    def _spend(self, stamina):
        self.stamina       = max(0, self.stamina - stamina)
        self.stamina_delay = STAMINA_DELAY

    def _swing(self, step):
        """Start the active part of a swing, aimed at the mouse."""
        weapon = self._weapon()
        data   = combo_step_data(weapon, step)
        self.combo_step        = step
        self.combo_timer       = data["swing_frames"]
        self.combo_window      = data["window"]
        self.swing_cooldown    = data["cooldown"]
        self.combo_reset_timer = 0
        self.finisher_windup   = 0
        self.is_dash_strike    = False
        self.hit_ids           = set()
        self._combo_idle_timer = 0
        self.step_in           = data.get("step_in", weapon["step_in"])
        self.fx, self.fy = self.lock_fx, self.lock_fy = self.aim_x, self.aim_y
        self.facing_locked     = True
        self.scale_x, self.scale_y = data.get("swing_squash", (1.3, 0.75))
        if is_heavy(weapon, step) or weapon["impact"] >= 3:
            sound.play("heavy_swing")
        else:
            sound.play("sword_swing_2" if step % 2 == 0 else "sword_swing_1")

    def _try_attack(self, block=False):
        """Start the next combo step or a dash attack. True when something started."""
        weapon = self._weapon()
        cost   = self._attack_cost(weapon)
        if block or self.stamina < cost:
            return False

        # Dash attack: out of a dodge or a sprint
        if ((self.dodge_timer > 0 or self._sprint_active) and self.charge_timer == 0
                and self.can_attack and self.finisher_windup == 0 and self.heavy_hold == 0):
            self._spend(cost)
            self._stop_swing()
            self.charge_timer  = CHARGE_FRAMES
            self.charge_dx     = self.aim_x * CHARGE_SPEED
            self.charge_dy     = self.aim_y * CHARGE_SPEED
            self.is_charging   = True
            self.dodge_timer   = 0
            self._sprint_active = False
            self.hit_ids       = set()
            self.fx, self.fy = self.lock_fx, self.lock_fy = self.aim_x, self.aim_y
            self.facing_locked = True
            self.scale_x = 0.45; self.scale_y = 1.7
            sound.play("dodge")
            return True

        if not self._can_swing():
            return False
        step   = 1 if is_finisher(weapon, self.combo_step) else self.combo_step + 1
        windup = combo_step_data(weapon, step).get("windup", 0)
        self._spend(cost)
        if windup:
            self.finisher_windup   = windup
            self.windup_step       = step
            self.combo_window      = 0
            self._combo_idle_timer = 0
            if is_finisher(weapon, step):
                sound.play("finisher_charge")
        else:
            self._swing(step)
        return True

    def _stop_swing(self):
        """Drop whatever attack is going on."""
        self.combo_timer = self.combo_step = self.combo_window = 0
        self.combo_reset_timer = self.finisher_windup = 0
        self.swing_cooldown = self.post_combo_cooldown = 0
        self.heavy_hold    = 0
        self.heavy_release = False
        self.charge_timer  = 0
        self.is_charging   = False
        self.step_in       = 0.0
        self.facing_locked = False

    def _update_heavy(self, block):
        """Hold the button to charge, let go to strike."""
        held = pygame.mouse.get_pressed()[0] and not block
        self.button_held = self.button_held + 1 if held else 0
        weapon = self._weapon()
        if self.heavy_hold == 0:
            if (self.button_held >= self.HOLD_FRAMES and self._can_swing()
                    and self.stamina >= self._attack_cost(weapon)):
                self.heavy_hold    = 1
                self.heavy_release = False
                self.attack_buffer = 0
                sound.play("finisher_charge")
            return
        full = weapon["heavy"]["charge_frames"]
        self.heavy_hold += 1
        if self.heavy_hold == full:
            sound.play("glint")
        if not held or self.heavy_hold > full + self.HEAVY_WAIT:
            self.heavy_release = True
        if self.heavy_release and self.heavy_hold >= self.HEAVY_MIN:
            self.heavy_power   = min(1.0, self.heavy_hold / full)
            self.heavy_hold    = 0
            self.heavy_release = False
            self.button_held   = 0
            self._spend(self._attack_cost(weapon) * self.HEAVY_COST)
            self._swing(combo_length(weapon) + 1)

    def _try_dodge(self):
        """Dodge in the walking direction. Heavy swings only let go after their commit frames."""
        cost  = STAMINA_DODGE * armor_mod(self.save, "dodge_stamina")
        speed = DODGE_SPEED * armor_mod(self.save, "dodge_speed")
        if (self.dodge_timer > 0 or self.dodge_cooldown > 0 or self.stamina < cost
                or self.flinch_timer > 0 or self.charge_timer > 0):
            return False
        if self.combo_timer > 0:
            data = combo_step_data(self._weapon(), self.combo_step)
            if data["swing_frames"] - self.combo_timer < data.get("commit", 3):
                return False
        bx, by = self.move_dx, self.move_dy
        if math.hypot(bx, by) < 0.1:
            bx, by = self.fx, self.fy
        self._stop_swing()
        self.dodge_dx       = bx * speed
        self.dodge_dy       = by * speed
        self.dodge_timer    = DODGE_FRAMES
        self.dodge_cooldown = DODGE_CD
        if cost > 0:            # a free dodge does not interrupt recovery either
            self._spend(cost)
        self.scale_x = 1.4; self.scale_y = 0.7
        self.dash_strike_window  = DODGE_FRAMES + 8
        self.dodge_burst_pending = True
        sound.play("dodge")
        return True

    # ── Event handling ────────────────────────────────────────────────────────
    def handle_events(self, events, block=False):
        COMBO_TIMEOUT = 22
        for e in events:
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                self.dodge_buffer = self.DODGE_BUFFER
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.attack_buffer = self.ATTACK_BUFFER
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
                stats = self._block_stats()
                if stats and not self.shield_broken and self.parry_cooldown == 0:
                    self.parry_timer    = stats[2]      # parry window
                    self.parry_cooldown = self.PARRY_RETRY

        if self.dodge_buffer > 0:
            self.dodge_buffer -= 1
            if self._try_dodge():
                self.dodge_buffer = 0
        if self.attack_buffer > 0:
            self.attack_buffer -= 1
            if self._try_attack(block):
                self.attack_buffer = 0
        self._update_heavy(block)

        # Combo timeout
        if (self.combo_step > 0 and self.combo_timer == 0
                and self.finisher_windup == 0 and self.combo_window == 0):
            self._combo_idle_timer += 1
            if self._combo_idle_timer > COMBO_TIMEOUT:
                self.combo_step        = 0
                self._combo_idle_timer = 0
        else:
            self._combo_idle_timer = 0

    def _move(self, dx, dy, is_blocked):
        r = self.RADIUS
        def free(x, y):
            return not any(is_blocked(int((x + ox) // TILE), int((y + oy) // TILE))
                           for ox in (-r, r) for oy in (-r, r))
        if free(self.x + dx, self.y): self.x += dx
        if free(self.x, self.y + dy): self.y += dy

    # ── Per-frame update ──────────────────────────────────────────────────────
    def update(self, keys, mouse_pos, cam_x, cam_y, is_blocked, tile_op, block):
        self.tick += 1

        # Facing follows mouse
        dmx = mouse_pos[0] + cam_x - self.x
        dmy = mouse_pos[1] + cam_y - self.y
        if math.hypot(dmx, dmy) > 5:
            self.aim_x, self.aim_y = normalize(dmx, dmy)
            if not self.facing_locked:
                self.fx, self.fy = normalize(dmx, dmy)
            else:
                self.fx, self.fy = self.lock_fx, self.lock_fy

        # WASD input
        mx, my = 0.0, 0.0
        if keys[pygame.K_w]: my -= 1
        if keys[pygame.K_s]: my += 1
        if keys[pygame.K_a]: mx -= 1
        if keys[pygame.K_d]: mx += 1
        mx, my = normalize(mx, my)
        self.move_dx = mx; self.move_dy = my

        sprint = (keys[pygame.K_LSHIFT] and self.dodge_timer == 0
                  and self.charge_timer == 0 and self.combo_timer == 0
                  and self.finisher_windup == 0 and self.heavy_hold == 0 and not block
                  and math.hypot(mx, my) > 0.1
                  and self.stamina > 0)
        self._sprint_active = sprint
        if sprint:
            self.stamina = max(0, self.stamina - SPRINT_STAMINA
                               * armor_mod(self.save, "sprint_stamina"))

        weapon     = self._weapon()
        cur_data   = combo_step_data(weapon, max(1, self.combo_step)) if self.combo_step > 0 else None
        cur_swing  = cur_data["swing_frames"] if cur_data else 10
        combo_elapsed = cur_swing - self.combo_timer

        # Speed
        if self.dodge_timer > 0:
            speed = DODGE_SPEED + get_bonus_dodge(self.save)
        elif self.finisher_windup > 0 or self.heavy_hold > 0:
            speed = PLAYER_SPEED * 0.3
        elif self.combo_timer > 0:
            if combo_elapsed < 2:                           speed = 0.0
            elif is_finisher(weapon, self.combo_step):      speed = 0.0
            else:                                           speed = PLAYER_SPEED * 0.25
        elif self.combo_reset_timer > 0:
            speed = PLAYER_SPEED * 0.5
        elif block:   speed = PLAYER_SPEED * 0.5
        elif sprint:  speed = PLAYER_SPEED * SPRINT_SPEED
        else:         speed = PLAYER_SPEED

        # Movement vector
        if self.charge_timer > 0:
            dx, dy = 0.0, 0.0   # charge heeft eigen beweging hierboven
        elif self.flinch_timer > 0:
            dx, dy = self.flinch_dx, self.flinch_dy
            self.flinch_dx *= 0.8; self.flinch_dy *= 0.8
        elif self.dodge_timer > 0:
            dx, dy = self.dodge_dx, self.dodge_dy
        else:
            # Swings carry you forward, so you stay on top of what you hit
            dx, dy = mx * speed + self.fx * self.step_in, my * speed + self.fy * self.step_in
            self.step_in = self.step_in * 0.78 if self.step_in > 0.2 else 0.0

        self._move(dx, dy, is_blocked)

        # Charge dash movement
        if self.charge_timer > 0:
            self.charge_timer -= 1
            self._move(self.charge_dx, self.charge_dy, is_blocked)
            self.charge_dx *= 0.82
            self.charge_dy *= 0.82

            if self.charge_timer == 0:
                # Land: flows straight into the first swing
                self.is_charging        = False
                self.dash_strike_window = 0
                self._swing(1)

        # Tick timers
        for attr in ("dodge_timer", "dodge_cooldown", "flinch_timer",
                     "flinch_cooldown", "hit_flash_timer", "parry_cooldown"):
            if getattr(self, attr) > 0:
                setattr(self, attr, getattr(self, attr) - 1)

        # Squash/stretch
        self.scale_x = lerp(self.scale_x, 1.0, 0.18)
        self.scale_y = lerp(self.scale_y, 1.0, 0.18)
        if math.hypot(mx, my) > 0.1 and self.dodge_timer == 0 and self.flinch_timer == 0:
            self.scale_x = lerp(self.scale_x, 1.15, 0.12)
            self.scale_y = lerp(self.scale_y, 0.88, 0.12)
        if self.flinch_timer > 0 and self.flinch_timer == FLINCH_PLAYER:
            self.scale_x = 0.6; self.scale_y = 1.5

        # Guard break
        if self.guard_break_timer > 0:
            self.guard_break_timer -= 1
            if self.guard_break_timer == 0:
                self.shield_broken = False

        # Parry window countdown
        if self.parry_timer > 0:
            self.parry_timer -= 1

        # Stamina regen
        if self.stamina_delay > 0:
            self.stamina_delay -= 1
        elif not block and not sprint and self.stamina < self.stamina_max:
            self.stamina = min(self.stamina_max,
                               self.stamina + (self.stamina_max * STAMINA_REGEN_PCT / FPS)
                               * armor_mod(self.save, "stamina_regen"))

        # Active effects countdown
        for eff in self.save.get("active_effects", {}):
            if self.save["active_effects"][eff] > 0:
                self.save["active_effects"][eff] -= 1

        # Windup done: the swing fires
        if self.finisher_windup > 0:
            self.finisher_windup -= 1
            if self.finisher_windup == 0:
                self._swing(self.windup_step)
                return

        # Combo timers
        if self.combo_timer        > 0: self.combo_timer        -= 1
        if self.combo_window       > 0: self.combo_window       -= 1
        if self.swing_cooldown     > 0: self.swing_cooldown     -= 1
        if self.dash_strike_window > 0: self.dash_strike_window -= 1
        if self.combo_reset_timer  > 0:
            self.combo_reset_timer -= 1
            if self.combo_reset_timer == 0:
                self.combo_step    = 0
                self.facing_locked = False
        if self.post_combo_cooldown > 0:
            self.post_combo_cooldown -= 1
            if self.post_combo_cooldown == 0:
                self.combo_step = 0

        # Post-finisher recovery
        if (self.combo_timer == 0 and is_finisher(weapon, self.combo_step)
                and not self._post_combo_triggered):
            self._post_combo_triggered = True
            fin_data = combo_step_data(weapon, self.combo_step)
            recovery = fin_data["cooldown"]
            self.post_combo_cooldown   = recovery
            self.swing_cooldown        = recovery
        elif self.combo_timer > 0 or not is_finisher(weapon, self.combo_step):
            self._post_combo_triggered = False

        # A swing is aimed once; in between you can turn freely
        if self.combo_timer == 0 and self.charge_timer == 0:
            self.facing_locked = False

    # ── Damage / block ────────────────────────────────────────────────────────
    def _hyper_armor(self):
        """Some heavy swings cannot be interrupted."""
        return (self.combo_timer > 0
                and combo_step_data(self._weapon(), self.combo_step).get("hyper_armor", False))

    def take_damage(self, damage, from_x, from_y, knockback=KNOCKBACK, blocked=False):
        if self.dodge_timer > 0 or self.flinch_cooldown > 0: return False
        if self.has_active_effect("invis"): return False
        if getattr(self, "god_mode", False): return False
        self.hp = max(0, self.hp - damage * armor_mod(self.save, "damage_taken"))
        if blocked:                             # chip damage: you keep standing
            self.flinch_cooldown = 12
            return True
        self.hit_flash_timer = 8
        self.flinch_cooldown = FLINCH_CD_PLAYER
        if self._hyper_armor():
            return True
        self._stop_swing()
        self.attack_buffer = self.dodge_buffer = 0
        knx, kny = normalize(self.x - from_x, self.y - from_y)
        self.flinch_timer    = FLINCH_PLAYER
        self.flinch_dx       = knx * knockback
        self.flinch_dy       = kny * knockback
        return True

    def handle_block(self, from_x, from_y, stamina_cost=None, can_parry=True):
        stats = self._block_stats()
        if not stats:
            return False
        if stamina_cost is None:
            stamina_cost = stats[0]  # block stamina cost
        stamina_cost *= armor_mod(self.save, "block_stamina")
        if self.shield_broken:
            return False

        # Parry: block pressed within the parry window → no stamina cost, stagger enemy
        if can_parry and self.parry_timer > 0:
            self.parry_timer    = 0
            self.parry_cooldown = 0
            self.stamina        = min(self.stamina_max, self.stamina + PARRY_STAMINA)
            self.scale_x = 1.3; self.scale_y = 0.7
            return "parry"

        # Normal block
        if self.stamina >= stamina_cost:
            self.stamina      -= stamina_cost
            self.stamina_delay = STAMINA_DELAY
            knx, kny = normalize(self.x - from_x, self.y - from_y)
            self.flinch_dx    = knx * 3.5
            self.flinch_dy    = kny * 3.5
            self.flinch_timer = 6
            self.scale_x = 0.85; self.scale_y = 1.2
            return "block"
        else:
            self.stamina           = 0
            self.guard_break_timer = GUARD_BREAK_TIMER
            self.shield_broken     = True
            knx, kny = normalize(self.x - from_x, self.y - from_y)
            self._stop_swing()
            self.flinch_timer    = GUARD_BREAK_TIMER // 2
            self.flinch_dx       = knx * KNOCKBACK * 1.8
            self.flinch_dy       = kny * KNOCKBACK * 1.8
            self.scale_x = 1.8; self.scale_y = 0.4
            self.flinch_cooldown = 0
            return False

    # ── Hit detection ─────────────────────────────────────────────────────────
    def sword_hits(self, targets):
        hits = []
        if self.combo_timer <= 0: return hits

        weapon = self._weapon()
        step   = self.combo_step
        sdata  = combo_step_data(weapon, step)
        fh     = math.degrees(math.atan2(self.fy, self.fx))
        prog   = ease_in_out(1.0 - self.combo_timer / sdata["swing_frames"])

        base_damage = weapon["damage"] + get_bonus_damage(self.save)
        if self.has_item("fire_damage") or self.has_active_effect("fire_potion"):
            base_damage *= 1.25
        if self.has_item("berserker"):
            hp_ratio = max(0.0, 1.0 - self.hp / self.hp_max)
            base_damage *= (1.0 + hp_ratio * 0.8)

        reach     = weapon["reach"] * sdata.get("reach_mult", 1.0)
        if self.is_dash_strike and is_finisher(weapon, step):
            reach *= 1.15  # extra reach on dash-strike finisher
        tolerance = sdata["tolerance"]
        arc       = sdata["arc"]
        anim      = sdata["anim"]

        # Calculate swing heading based on animation type
        swing_h = self._calc_swing_heading(fh, anim, arc, prog)

        # Damage
        damage = base_damage * sdata["damage_mult"]
        if is_finisher(weapon, step) and self.has_item("combo_master"):
            damage *= 1.5
        if self.is_dash_strike and is_finisher(weapon, step):
            damage = base_damage * 1.8  # dash-strike finisher override

        if is_heavy(weapon, step):
            damage *= lerp(1.0, sdata["full_damage"], self.heavy_power)

        for v in targets:
            if v.id in self.hit_ids: continue
            dvx = v.x - self.x; dvy = v.y - self.y
            if math.hypot(dvx, dvy) < reach + max(0, v.radius - 14):    # a bear is hard to miss
                vh = math.degrees(math.atan2(dvy, dvx))
                if abs(angle_diff(swing_h, vh)) < tolerance:
                    self.hit_ids.add(v.id)
                    hits.append((v, damage, *normalize(dvx, dvy)))
        return hits

    def hit_power(self):
        """(impact, stance damage) of the current attack, see stance.py."""
        weapon = self._weapon()
        if self.charge_timer > 0:
            return weapon["impact"], weapon["stance"]
        data   = combo_step_data(weapon, self.combo_step)
        stance = weapon["stance"] * data.get("stance_mult", 1.0)
        if is_heavy(weapon, self.combo_step):
            stance *= lerp(0.7, 1.3, self.heavy_power)
        return weapon["impact"] + data.get("impact_bonus", 0), stance

    def _calc_swing_heading(self, fh, anim, arc, prog):
        """Calculate the current swing angle based on animation type."""
        half = arc / 2
        if anim == "sweep_right":
            return fh - half + prog * arc
        elif anim == "sweep_left":
            return fh + half - prog * arc
        elif anim == "wide_sweep":
            return fh - half + prog * arc
        elif anim in ("thrust", "stab", "overhead"):
            return fh
        return fh
    
    def charge_hits(self, targets):
        """Hit detection during the charge dash itself."""
        if self.charge_timer <= 0:
            return []
        hits = []
        weapon = self._weapon()
        base_damage = (weapon["damage"] + get_bonus_damage(self.save)) * weapon["charge_damage_mult"]
        reach = 52
        for v in targets:
            if v.id in self.hit_ids:
                continue
            dist = math.hypot(v.x - self.x, v.y - self.y)
            if dist < reach + max(0, v.radius - 14):
                # Check if enemy is roughly in front of us
                dvx, dvy = normalize(v.x - self.x, v.y - self.y)
                dot = dvx * self.fx + dvy * self.fy
                if dot > 0.0:   # enemy is in front
                    self.hit_ids.add(v.id)
                    hits.append((v, base_damage, self.fx, self.fy))
        return hits

    # ── Drawing ───────────────────────────────────────────────────────────────
    def _sprite_frame(self, blocking):
        """Pick the sprite frame that belongs to the current game state."""
        self.walker.update(self.x, self.y)
        step   = int(self.walker.phase)
        moving = math.hypot(self.move_dx, self.move_dy) > 0.1

        if not self.alive:                                state = "death"
        elif self.flinch_timer > 0:                       state = "hurt"
        elif self.dodge_timer > 0 or self.is_charging:    state = "dash"
        elif self.combo_timer > 0:                        state = "swing"
        elif self.finisher_windup > 0 or self.heavy_hold: state = "windup"
        elif blocking:                                    state = "block"
        else:                                             state = "walk" if moving else "idle"

        self.anim_tick  = self.anim_tick + 1 if state == self.anim_state else 0
        self.anim_state = state
        t = self.anim_tick

        if state == "swing":
            # The arm follows the real swing, for every weapon and combo step
            weapon = self._weapon()
            sdata  = combo_step_data(weapon, self.combo_step)
            prog   = ease_in_out(1.0 - self.combo_timer / sdata["swing_frames"])
            fh     = math.degrees(math.atan2(self.fy, self.fx))
            index  = graphics.swing_frame(
                self._calc_swing_heading(fh, sdata["anim"], sdata["arc"], prog) - fh)
        else:
            index = {"death": min(5, t // 6), "hurt": 0, "dash": t // 5, "windup": min(1, t // 5),
                     "block": 1 + step % 8 if moving else 0, "walk": step, "idle": t // 14}[state]
        return graphics.frame("player", state, index, self.fx, self.fy)

    def draw(self, surface, cam_x, cam_y, block):
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        weapon   = self._weapon()
        shield   = self._shield()
        blocking = bool(block and self._can_block())

        glow = None
        if self.alive and self.hit_flash_timer > 0 and (self.hit_flash_timer // 2) % 2 == 0:
            glow = graphics.WHITE_FLASH
        elif self.guard_break_timer > 0 and (self.guard_break_timer // 3) % 2 == 0:
            glow = (130, 90, 0)
        img = self._sprite_frame(blocking)

        def draw_body():
            graphics.draw_sprite(surface, img, sx, sy, self.scale_x, self.scale_y, glow)

        def draw_weapon(end, start=(sx, sy), golden=False):
            graphics.draw_weapon(surface, self.save.get("main_hand", "sword"), start, end, golden)
            if end[1] < start[1] - 4:       # points away from the camera: body goes in front
                draw_body()

        graphics.draw_shadow(surface, sx, sy, 17)
        draw_body()

        # Charge glow of a finisher or heavy attack
        fw     = self.finisher_windup if is_finisher(weapon, self.windup_step) else self.heavy_hold
        charge = 0.0
        if fw > 0:
            if self.heavy_hold:
                charge = min(1.0, self.heavy_hold / weapon["heavy"]["charge_frames"])
            else:
                charge = max(0.0, 1.0 - fw / combo_step_data(weapon, self.windup_step)["windup"])
            glow_r     = max(4, int(18 + charge * 14))
            glow_alpha = int(max(0, min(255, charge * 220)))
            puls       = abs(math.sin(fw * 0.6))
            g_kl       = (255, max(0, min(255, int(180 + puls * 75))), 50, glow_alpha)
            gs = pygame.Surface((glow_r * 2 + 4, glow_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(gs, g_kl, (glow_r + 2, glow_r + 2),
                               glow_r, max(2, int(charge * 6)))
            surface.blit(gs, (sx - glow_r - 2, sy - glow_r - 2))

        fh  = math.degrees(math.atan2(self.fy, self.fx))

        # Charge visual — weapon thrust forward
        if not self.alive:
            pass
        elif self.charge_timer > 0:
            reach_c = 55 + (CHARGE_FRAMES - self.charge_timer) * 3
            ex = sx + int(self.fx * reach_c)
            ey = sy + int(self.fy * reach_c)
            draw_weapon((ex, ey), golden=True)

        elif self.combo_timer > 0:
            step  = self.combo_step
            sdata = combo_step_data(weapon, step)
            prog  = ease_in_out(1.0 - self.combo_timer / sdata["swing_frames"])
            arc   = sdata["arc"]
            anim  = sdata["anim"]
            reach_t = weapon["reach"] * sdata.get("reach_mult", 1.0)
            if self.is_dash_strike and is_finisher(weapon, step):
                reach_t *= 1.15

            half    = arc / 2
            zh      = self._calc_swing_heading(fh, anim, arc, prog)
            rad     = math.radians(zh)

            # Weapon line
            ex  = sx + math.cos(rad) * reach_t
            ey  = sy + math.sin(rad) * reach_t
            draw_weapon((ex, ey), golden=self.is_dash_strike)

            # Trail effects based on animation type
            if anim in ("sweep_right", "sweep_left", "wide_sweep") and prog > 0.05:
                graphics.draw_slash(surface, sx, sy, self._calc_swing_heading(fh, anim, arc, 0.0), zh, reach_t,
                                    1.0 - prog * 0.35, heavy=is_heavy(weapon, step) or weapon["impact"] >= 3)

            elif anim in ("thrust", "stab"):
                # Forward thrust trail
                flits_kl = (255, 220, 50) if self.is_dash_strike else (255, 255, 200)
                for dist_l in range(0, int(reach_t), 7):
                    alpha = int(200 * (1 - dist_l / reach_t) * prog)
                    r_l   = max(1, int((9 if self.is_dash_strike else 7)
                                      * (1 - dist_l / reach_t) * prog))
                    px2   = sx + math.cos(rad) * dist_l
                    py2   = sy + math.sin(rad) * dist_l
                    seg   = pygame.Surface((r_l * 2 + 2, r_l * 2 + 2), pygame.SRCALPHA)
                    pygame.draw.circle(seg, (*flits_kl, alpha), (r_l + 1, r_l + 1), r_l)
                    surface.blit(seg, (int(px2) - r_l - 1, int(py2) - r_l - 1))

            elif anim == "overhead":
                # Overhead smash — impact ring effect
                impact_r = int(reach_t * 0.6 * prog)
                if impact_r > 4:
                    impact_alpha = int(180 * (1 - prog * 0.5))
                    gs = pygame.Surface((impact_r * 2 + 4, impact_r * 2 + 4), pygame.SRCALPHA)
                    pygame.draw.circle(gs, (255, 200, 100, impact_alpha),
                                       (impact_r + 2, impact_r + 2), impact_r, 3)
                    surface.blit(gs, (int(ex) - impact_r - 2, int(ey) - impact_r - 2))

        elif self.finisher_windup > 0 or self.heavy_hold:
            # Weapon pulled back; trembles at full charge
            back = math.radians(fh + 145 + (math.sin(self.tick * 1.9) * 4 if charge >= 1 else 0))
            tip  = 52 if weapon["impact"] >= 3 else 40
            end  = (sx + math.cos(back) * tip, sy + math.sin(back) * tip)
            draw_weapon(end, golden=self.heavy_hold > 0 and charge >= 1)
            if self.heavy_hold and charge >= 1:
                graphics.draw_glint(surface, end[0], end[1] - 7, 0.35 + 0.15 * math.sin(self.tick * 0.5))

        elif blocking and not shield:
            # Weapon held across the body
            side_x, side_y = self.fy, -self.fx
            start = (sx + self.fx * 16 - side_x * 30, sy + self.fy * 14 - side_y * 30 - 3)
            graphics.draw_weapon(surface, self.save.get("main_hand", "sword"),
                                 start, (start[0] + side_x * 52, start[1] + side_y * 52))
            if self.fy < -0.3:
                draw_body()

        else:
            # Idle weapon position
            rest = math.radians(fh + 40)
            draw_weapon((sx + math.cos(rest) * 22, sy + math.sin(rest) * 22))

        if blocking and shield and self.alive:
            sh = math.radians(fh - 35)
            graphics.draw_shield(surface, int(sx + math.cos(sh) * 22), int(sy + math.sin(sh) * 22),
                                 shield["color"], shield["color_rim"])


# ══════════════════════════════════════════════════════════════════════════════
#  ENEMY
# ══════════════════════════════════════════════════════════════════════════════

class Enemy:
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
        self.last_reaction   = "none"
        self.stance          = Stance(self.edef["stance"])
        self.broken_timer    = 0            # stance broken: helpless for this long
        self.may_attack      = True         # the level lets only a few enemies attack at once
        self.glint           = 0            # flash that says: this can be parried
        self.lunge_dx        = 0.0; self.lunge_dy = 0.0
        self.strafe          = random.choice((-1, 1))
        self.walker          = graphics.Walker(self.x, self.y)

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

    def _push(self, kind, nx, ny, frames=None):
        time, speed = REACTIONS[kind]
        speed *= self.edef["kb_mult"]
        self.flinch_timer = max(self.flinch_timer, frames or time)
        self.flinch_dx, self.flinch_dy = nx * speed, ny * speed

    def _break(self, nx, ny):
        """Stance gone: wide open for a while."""
        self._cancel_attack()
        self._push("stagger", nx, ny)
        self.flinch_timer  = 0
        self.broken_timer  = self.edef["broken_frames"]
        self.last_reaction = "break"

    def take_damage_swing(self, damage, kb_nx, kb_ny, hitstop=5, hit_squash=None, impact=2, stance=0):
        """Take a blow. How it is received ends up in last_reaction. Returns True when it kills."""
        self.hp       -= damage
        self.hit_stop  = hitstop
        self.hit_flash = 6
        armored = self.hyper_armor
        kind    = reaction(impact, UNSHAKEABLE if armored else self.edef["poise"])
        self.last_reaction = kind
        if self.broken:
            self.flinch_dx, self.flinch_dy = kb_nx * 1.2, kb_ny * 1.2
        else:
            if kind in ("stagger", "launch"):
                self._cancel_attack()
            if kind != "none":
                self._push(kind, kb_nx, kb_ny)
            if not armored and self.stance.hit(stance):
                self._break(kb_nx, kb_ny)
        if self.hp <= 0:                    # the body flies as far as the blow was heavy
            speed = REACTIONS[("hitch", "stagger", "launch")[min(2, impact - 1)]][1] + 2
            self.flinch_dx, self.flinch_dy = kb_nx * speed, kb_ny * speed
        if kind != "none" or self.broken:
            self.scale_x, self.scale_y = hit_squash or (1.6, 0.5)
        return self.hp <= 0

    def parried(self, stagger, nx, ny):
        """The player parried this enemy. True when that breaks its stance."""
        self._cancel_attack()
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
                if self.wolf_timer == GLINT_LEAD - 9:
                    self._show_glint()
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
                self._move(self.wolf_dash_dx, self.wolf_dash_dy, is_blocked)
                if dist < 44 and player_flinch_cd <= 0 and not self.wolf_hit_player:
                    self.wolf_hit_player = True
                    attack = ("melee",
                              self.x - self.wolf_dash_dir_x * 40,
                              self.y - self.wolf_dash_dir_y * 40,
                              WOLF_DAMAGE)
                if self.wolf_timer == 0:
                    jitter = random.randint(0, 75)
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
                    sound.play("heavy_swing" if ed["poise"] >= 3 else "sword_swing_1")
            elif self.anim_timer > 0:
                self._move(self.lunge_dx, self.lunge_dy, is_blocked)
                self.lunge_dx *= 0.8; self.lunge_dy *= 0.8
                if ed["anim_frames"] - self.anim_timer == 3:
                    in_front = dvx * self.fx + dvy * self.fy > 0.35 * dist
                    if dist < ed["hit_range"] and in_front:
                        attack = ("melee", self.x, self.y, melee_dmg)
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
        sound.play("growl")

    def _show_glint(self):
        """Tell the player: a parry works now."""
        self.glint = 14
        sound.play("glint")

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
        return graphics.Corpse(self.SPRITES.get(self.type, "swordsman"), self.x, self.y, self.fx, self.fy,
                               (self.flinch_dx * 0.5, self.flinch_dy * 0.5), sword)

    def _sprite_frame(self):
        """Pick the sprite frame that belongs to the current AI state."""
        who   = self.SPRITES.get(self.type, "swordsman")
        ticks = pygame.time.get_ticks()
        self.walker.update(self.x, self.y)
        anim, index = ("walk", self.walker.phase) if self.walker.walking else ("idle", ticks // 230)

        if who == "wolf":
            if self.sleeping:                 anim, index = "sleep", ticks // 420
            elif self.flinch_timer > 0 or self.broken: anim = "hurt"
            elif self.wolf_state == "windup": anim, index = "crouch", ticks // 70
            elif self.wolf_state == "dash":   anim = "leap"
        elif self.broken:
            anim, index = "broken", ticks // 160
        elif self.flinch_timer > 0:
            anim = "hurt"
        elif self.windup_timer > 0:
            anim, index = "swing", 0
        elif who == "archer":
            if self.aim_timer > 0:
                anim, index = "aim", 3 * (1 - self.aim_timer / (self.edef["aim_frames"] + 1))
        elif self.anim_timer > 0:
            anim, index = "swing", graphics.swing_frame(self._swing_angle())
        return graphics.frame(who, anim, index, self.fx, self.fy)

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
        img = self._sprite_frame()

        def draw_body():
            graphics.draw_sprite(surface, img, sx, sy, qx, qy, glow)

        graphics.draw_shadow(surface, sx, sy, r + 4)
        draw_body()

        if self.edef["ai"] == "melee":
            fh = math.degrees(math.atan2(self.fy, self.fx))
            if self.broken:             angle, reach = fh + 75, 40 if heavy else 30
            elif self.windup_timer > 0: angle, reach = fh - 125, 52 if heavy else 42
            elif self.anim_timer > 0:   angle, reach = fh + self._swing_angle(), 62 if heavy else 52
            else:                       angle, reach = fh + 35, 48 if heavy else 25
            a   = math.radians(angle)
            end = (sx + math.cos(a) * reach, sy + math.sin(a) * reach)
            graphics.draw_sword(surface, (sx, sy), end, heavy=heavy)
            if end[1] < sy - 4:
                draw_body()

        if self.sleeping:
            bob = int(math.sin(pygame.time.get_ticks() * 0.0015) * 5)
            zs  = pygame.font.Font(None, 22).render("z z z", True, (160, 185, 255))
            surface.blit(zs, (sx - zs.get_width() // 2, sy - r - 12 + bob))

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
        self.walker   = graphics.Walker(self.x, self.y)
        self.look     = math.pi / 2     # direction the sprite faces, turns with some weight
        self.art_tick = 0
        graphics.preload("bear")

        # Cache attack data for quick access
        self._atk = self.bdef["attacks"]

    @property
    def broken(self): return self.state == "broken"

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

    def take_damage_swing(self, damage, kb_nx, kb_ny, hitstop=5, hit_squash=None, impact=2, stance=0):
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
            if self.state_timer == GLINT_LEAD - 9:      # it needs about 9 frames to reach you
                self._show_glint()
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
        return graphics.Corpse("bear", self.x, self.y, math.cos(self.look), math.sin(self.look), stays=True)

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

    def _sprite_frame(self):
        """Pick the sprite frame that belongs to the current attack."""
        self.walker.update(self.x, self.y)
        self.art_tick += 1
        t     = self.art_tick
        state = self.state
        atk   = self._atk
        def prog(total): return max(0.0, min(0.999, 1.0 - self.state_timer / max(1, total)))
        swipe = "swipe_l" if getattr(self, "combo_hit_index", 0) % 2 else "swipe_r"

        if state == "melee_windup":      anim, i = "windup", prog(atk["melee"]["windup"]) * 3
        elif state == "melee_attack":    anim, i = swipe, min(4, prog(atk["melee"]["frames"]) * 7)
        elif state == "melee_combo_gap": anim, i = swipe, 4
        elif state == "charge_windup":   anim, i = "scrape", t // 5
        elif state == "charge":          anim, i = "charge", t // 3
        elif state == "stamp_windup":    anim, i = "rear", min(3, prog(atk["stamp"]["windup"]) * 5)
        elif state == "stamp_active":    anim, i = "slam", 0
        elif state == "broken":          anim, i = "stun", t // 9
        elif state == "reel":            anim, i = "rear", 1 if self.state_timer > 14 else 0
        elif state == "jump_windup":     anim, i = "jump", 0
        elif state == "jump_air":        anim, i = "jump", 1 + prog(atk["jump"]["airtime"]) * 3
        elif state == "jump_land":
            anim, i = ("slam", 0) if prog(atk["jump"]["stun_duration"]) < 0.15 else ("stun", t // 9)
        elif self.shockwave_rings:       anim, i = "slam", 1
        elif self.walker.walking:        anim, i = "walk", self.walker.phase
        else:                            anim, i = "idle", t // 14
        return graphics.frame("bear", anim, i, math.cos(self.look), math.sin(self.look))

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
        self._turn()

        glow = None
        if self.hit_stop > 0:
            glow = (70, 70, 70)
        elif self.state == "melee_windup":      # fur flares up before a swipe
            p    = 1.0 - self.state_timer / max(1, self._atk["melee"]["windup"])
            glow = (int(90 * p), int(24 * p), 0)

        graphics.draw_shadow(surface, sx, sy, int((r + 14) * max(0.45, 1.0 - self.jump_height / 200)))
        graphics.draw_sprite(surface, self._sprite_frame(), sx, body_sy, self.scale_x, self.scale_y, glow, squash=0.15)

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
