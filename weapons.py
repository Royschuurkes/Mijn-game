# weapons.py - Weapon and shield definitions
# Single source of truth for all weapon/shield values.
# Every value is individually tunable per weapon and per combo step.
#
# Combo structure:
#   Each weapon has a "combo" list — one entry per hit in the combo chain.
#   The LAST entry is always the finisher (has "windup" key).
#   All values are per-step so you can fine-tune each hit independently.
#
# Per-step keys:
#   swing_frames - how long the active swing lasts (frames)
#   cooldown     - minimum frames before next swing input is accepted
#   window       - frames after swing where the next combo input is accepted
#   arc          - total sweep angle in degrees (0 = thrust)
#   tolerance    - hit detection angle tolerance
#   damage_mult  - multiplier on the weapon's base damage for this step
#   reach_mult   - optional reach multiplier for this step (default 1.0)
#   windup       - frames of charge-up before this swing fires (optional)
#   stance_mult  - multiplier on the weapon's stance damage (default 1.0)
#   impact_bonus - added to the weapon's impact (default 0)
#   commit       - frames before you can dodge out of this swing (default 3)
#   step_in      - how far the swing carries you forward (default: the weapon's step_in)
#   hitstop        - freeze frames on hit (default 2)
#   shake_strength - screen shake strength on hit (default 4)
#   shake_duration - screen shake duration on hit (default 8)
#   swing_squash   - (sx, sy) player squash on swing start (default (1.3, 0.75))
#   hit_squash     - (sx, sy) enemy squash when hit by this step (default (1.6, 0.5))
#
# Per-weapon feel:
#   impact - how heavy the blow is, stance - how fast it wears down a stance (see stance.py)
#   heavy  - the attack for holding the mouse button. Works like a combo step, plus:
#            charge_frames - time to full charge, full_damage - extra multiplier at full charge
#            hyper_armor   - you cannot be interrupted during the swing
#
# Animation types:
#   "sweep_right" - arc swing from left to right
#   "sweep_left"  - arc swing from right to left
#   "thrust"      - straight stab forward
#   "wide_sweep"  - very wide arc
#   "overhead"    - overhead smash (narrow but heavy)
#   "stab"        - quick narrow stab forward

WEAPONS = {
    "sword": {
        "name":              "Iron Sword",
        "type":              "melee",
        "damage":            25.0,
        "reach":             88,
        "impact":            2,
        "stance":            14,
        "step_in":           2.6,
        "stamina_cost":      14,
        "charge_damage_mult": 1.4,
        "color":             (210, 210, 230),
        "color_tip":         (240, 240, 255),
        "can_block":         True,
        "block_reduction":   0.50,
        "block_stamina":     16.0,
        "parry_window":      10,
        "parry_stagger":     50,
        "combo": [
            {   # Step 1: slash right
                "anim": "sweep_right",
                "swing_frames": 10, "cooldown": 18, "window": 28,
                "arc": 120, "tolerance": 42, "damage_mult": 1.0,
                "hitstop": 3, "shake_strength": 5, "shake_duration": 8,
                "swing_squash": (1.3, 0.75), "hit_squash": (1.5, 0.55),
            },
            {   # Step 2: slash left
                "anim": "sweep_left",
                "swing_frames": 10, "cooldown": 18, "window": 28,
                "arc": 120, "tolerance": 42, "damage_mult": 1.0,
                "hitstop": 3, "shake_strength": 5, "shake_duration": 8,
                "swing_squash": (1.3, 0.75), "hit_squash": (1.5, 0.55),
            },
            {   # Step 3: finisher thrust
                "anim": "thrust",
                "swing_frames": 10, "cooldown": 22, "window": 0,
                "arc": 0, "tolerance": 28, "damage_mult": 2.5,
                "windup": 14, "reach_mult": 1.3, "stance_mult": 1.6,
                "hitstop": 6, "shake_strength": 10, "shake_duration": 14,
                "swing_squash": (0.5, 1.6), "hit_squash": (1.8, 0.4),
            },
        ],
        "heavy": {      # lunging slash
            "anim": "sweep_right", "charge_frames": 34, "full_damage": 1.6,
            "swing_frames": 11, "cooldown": 24, "window": 0, "commit": 8,
            "arc": 150, "tolerance": 45, "damage_mult": 1.9, "reach_mult": 1.2,
            "stance_mult": 2.2, "impact_bonus": 1, "step_in": 7.0,
            "hitstop": 7, "shake_strength": 10, "shake_duration": 14,
            "swing_squash": (1.5, 0.6), "hit_squash": (1.8, 0.4),
        },
    },

    "dagger": {
        "name":              "Steel Dagger",
        "type":              "melee",
        "damage":            14.0,
        "reach":             50,
        "impact":            1,
        "stance":            3,
        "step_in":           2.0,
        "stamina_cost":      7,
        "charge_damage_mult": 1.2,
        "color":             (180, 190, 200),
        "color_tip":         (220, 230, 240),
        "can_block":         False,
        "combo": [
            {   # Step 1: quick stab
                "anim": "stab",
                "swing_frames": 6, "cooldown": 10, "window": 20,
                "arc": 40, "tolerance": 35, "damage_mult": 1.0,
                "hitstop": 1, "shake_strength": 2, "shake_duration": 5,
                "swing_squash": (1.15, 0.88), "hit_squash": (1.3, 0.7),
            },
            {   # Step 2: quick stab
                "anim": "stab",
                "swing_frames": 6, "cooldown": 10, "window": 20,
                "arc": 40, "tolerance": 35, "damage_mult": 1.0,
                "hitstop": 1, "shake_strength": 2, "shake_duration": 5,
                "swing_squash": (1.15, 0.88), "hit_squash": (1.3, 0.7),
            },
            {   # Step 3: quick stab
                "anim": "stab",
                "swing_frames": 6, "cooldown": 10, "window": 20,
                "arc": 40, "tolerance": 35, "damage_mult": 1.1,
                "hitstop": 1, "shake_strength": 2, "shake_duration": 5,
                "swing_squash": (1.15, 0.88), "hit_squash": (1.3, 0.7),
            },
            {   # Step 4: quick stab
                "anim": "stab",
                "swing_frames": 6, "cooldown": 10, "window": 20,
                "arc": 40, "tolerance": 35, "damage_mult": 1.2,
                "hitstop": 2, "shake_strength": 3, "shake_duration": 6,
                "swing_squash": (1.2, 0.85), "hit_squash": (1.35, 0.65),
            },
            {   # Step 5: finisher cross-slash
                "anim": "sweep_right",
                "swing_frames": 8, "cooldown": 16, "window": 0,
                "arc": 100, "tolerance": 40, "damage_mult": 2.0,
                "windup": 8, "reach_mult": 1.2, "stance_mult": 1.5, "impact_bonus": 1,
                "hitstop": 4, "shake_strength": 7, "shake_duration": 10,
                "swing_squash": (1.4, 0.65), "hit_squash": (1.6, 0.45),
            },
        ],
        "heavy": {      # long leaping stab
            "anim": "stab", "charge_frames": 20, "full_damage": 1.5,
            "swing_frames": 8, "cooldown": 14, "window": 0, "commit": 4,
            "arc": 0, "tolerance": 32, "damage_mult": 2.6, "reach_mult": 1.3,
            "stance_mult": 2.0, "impact_bonus": 1, "step_in": 11.0,
            "hitstop": 4, "shake_strength": 6, "shake_duration": 9,
            "swing_squash": (0.6, 1.5), "hit_squash": (1.5, 0.55),
        },
    },

    "axe": {
        "name":              "War Axe",
        "type":              "melee",
        "damage":            40.0,
        "reach":             100,
        "impact":            2,
        "stance":            20,
        "step_in":           3.0,
        "stamina_cost":      20,
        "charge_damage_mult": 1.6,
        "color":             (160, 140, 120),
        "color_tip":         (200, 180, 150),
        "can_block":         True,
        "block_reduction":   0.35,
        "block_stamina":     20.0,
        "parry_window":      8,
        "parry_stagger":     70,
        "combo": [
            {   # Step 1: wide sweep
                "anim": "wide_sweep",
                "swing_frames": 14, "cooldown": 24, "window": 34,
                "arc": 160, "tolerance": 50, "damage_mult": 1.0,
                "commit": 7,
                "hitstop": 5, "shake_strength": 8, "shake_duration": 12,
                "swing_squash": (1.5, 0.6), "hit_squash": (1.8, 0.4),
            },
            {   # Step 2: finisher overhead smash
                "anim": "overhead",
                "swing_frames": 14, "cooldown": 28, "window": 0,
                "arc": 60, "tolerance": 35, "damage_mult": 3.0,
                "windup": 24, "reach_mult": 1.15, "stance_mult": 1.6, "impact_bonus": 1, "commit": 9,
                "hitstop": 8, "shake_strength": 14, "shake_duration": 18,
                "swing_squash": (0.4, 1.8), "hit_squash": (2.0, 0.3),
            },
        ],
        "heavy": {      # full spin
            "anim": "wide_sweep", "charge_frames": 42, "full_damage": 1.6,
            "swing_frames": 15, "cooldown": 28, "window": 0, "commit": 12,
            "arc": 300, "tolerance": 50, "damage_mult": 1.9, "reach_mult": 1.05,
            "stance_mult": 2.0, "impact_bonus": 1, "step_in": 3.0,
            "hitstop": 7, "shake_strength": 11, "shake_duration": 15,
            "swing_squash": (1.5, 0.6), "hit_squash": (1.9, 0.35),
        },
    },

    "hammer": {
        "name":              "Great Hammer",
        "type":              "melee",
        "damage":            46.0,
        "reach":             86,
        "impact":            3,
        "stance":            34,
        "step_in":           3.4,
        "stamina_cost":      25,
        "charge_damage_mult": 1.5,
        "color":             (120, 124, 140),
        "color_tip":         (180, 184, 196),
        "two_handed":        True,       # no shield, and too slow to parry with
        "can_block":         False,
        "combo": [
            {   # Step 1: heavy sweep
                "anim": "sweep_right",
                "swing_frames": 15, "cooldown": 30, "window": 44, "windup": 11,
                "arc": 150, "tolerance": 46, "damage_mult": 1.0, "commit": 11,
                "hitstop": 7, "shake_strength": 9, "shake_duration": 13,
                "swing_squash": (1.5, 0.6), "hit_squash": (1.9, 0.35),
            },
            {   # Step 2: finisher overhead smash
                "anim": "overhead",
                "swing_frames": 15, "cooldown": 32, "window": 0,
                "arc": 60, "tolerance": 42, "damage_mult": 1.9,
                "windup": 22, "reach_mult": 1.1, "stance_mult": 1.5, "commit": 13,
                "hitstop": 10, "shake_strength": 15, "shake_duration": 20,
                "swing_squash": (0.4, 1.8), "hit_squash": (2.1, 0.3),
            },
        ],
        "heavy": {      # ground slam that hits all around the impact
            "anim": "overhead", "charge_frames": 52, "full_damage": 1.7,
            "swing_frames": 16, "cooldown": 38, "window": 0, "commit": 15,
            "arc": 60, "tolerance": 80, "damage_mult": 2.1, "reach_mult": 1.2,
            "stance_mult": 2.2, "impact_bonus": 1, "step_in": 4.0, "hyper_armor": True,
            "hitstop": 12, "shake_strength": 18, "shake_duration": 24,
            "swing_squash": (0.4, 1.9), "hit_squash": (2.2, 0.3),
        },
    },
}


SHIELDS = {
    "wooden_shield": {
        "name":               "Wooden Shield",
        "type":               "shield",
        "block_reduction":    0.70,
        "stamina_cost":       12.0,
        "stamina_cost_arrow": 8.0,
        "parry_window":       12,
        "parry_stagger":      60,
        "color":              (190, 150, 60),
        "color_rim":          (230, 185, 90),
    },
}


def get_weapon(name):
    """Get a melee weapon by key. Returns sword as fallback."""
    return WEAPONS.get(name, WEAPONS["sword"])


def get_shield(name):
    """Get a shield by key. Returns None if name is None or not found."""
    if name is None:
        return None
    return SHIELDS.get(name)


def combo_step_data(weapon, step):
    """Get the data for a combo step (1-indexed). One past the combo is the heavy attack."""
    combo = weapon["combo"]
    if step == len(combo) + 1:
        return weapon["heavy"]
    idx = min(step - 1, len(combo) - 1)
    return combo[max(0, idx)]


def combo_length(weapon):
    """Total number of hits in this weapon's combo chain."""
    return len(weapon["combo"])


def is_finisher(weapon, step):
    """True if this step ends the combo: its last hit, or a heavy attack."""
    return step >= len(weapon["combo"])


def is_heavy(weapon, step):
    return step == len(weapon["combo"]) + 1

