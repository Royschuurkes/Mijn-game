# weapons.py - Weapon and shield definitions
# Single source of truth for all weapon/shield values. Every number can be tuned.
#
# Controls, the same rule for every weapon:
#   left click          the combo
#   right click         what the other hand does: block, or a charged attack
#   right + left click  the special attack (not with a shield: that hand is busy)
#
# Per weapon:
#   length  - pixels from hand to tip. What you see is what hits: reach follows from this
#   impact  - how heavy a blow is, stance - how fast it wears down a stance (see stance.py)
#   step_in - forward speed at the start of a swing
#   combo   - list of moves, the last one is the finisher
#   block   - reduction:   part of the damage it stops
#             stance_cost: how much of your own stance a blocked blow takes (times its damage)
#             parry:       frames in which a parry works (0 = cannot parry)
#             stagger:     frames an enemy reels after a parry
#   charged - move for holding the right button (only when there is no block)
#   special - move for right + left
#
# Per move:
#   anim         - "sweep_right", "sweep_left", "thrust", "overhead", "spin" (whirlwind), "leap"
#   windup       - frames before the swing starts
#   swing_frames - how long the swing lasts
#   cooldown     - combo step: frames from the start of the swing until the next one can start
#                  finisher, charged, special: frames after the swing ends
#   arc          - angle the blade travels
#   tolerance    - how many degrees next to the blade still count as a hit
#   damage_mult, stance_mult - multipliers on the weapon's damage and stance
#   impact_bonus - added to the weapon's impact
#   step_in      - instead of the weapon's own
#   move         - walking speed during the swing (1.0 = normal)
#   commit       - frames before you can dodge or block out of it (default 3)
#   blast        - hits everything in a circle of this size, where the weapon lands
#   charge       - frames to full charge, power - (damage, stance) multiplier at full charge
#   spins        - whirlwind: turns without charge and at full charge
#   hyper_armor  - you cannot be interrupted
#   hitstop, shake_strength, shake_duration, swing_squash, hit_squash - how it feels

HAND_REACH = 19         # pixels from the body to a stretched out hand

WEAPONS = {
    # ── Medium: quick enough to react with, blocks by itself ─────────────────
    "sword": {
        "name": "Iron Sword", "type": "melee", "class": "medium",
        "damage": 25.0, "length": 54, "impact": 2, "stance": 14, "step_in": 3.0,
        "dash_damage": 1.3,
        "block": {"reduction": 0.55, "stance_cost": 1.2, "parry": 10, "stagger": 50},
        "combo": [
            {"anim": "sweep_right", "swing_frames": 9, "cooldown": 15,
             "arc": 125, "tolerance": 40, "damage_mult": 1.0,
             "hitstop": 3, "shake_strength": 5, "shake_duration": 8,
             "swing_squash": (1.3, 0.75), "hit_squash": (1.5, 0.55)},
            {"anim": "sweep_left", "swing_frames": 9, "cooldown": 15,
             "arc": 125, "tolerance": 40, "damage_mult": 1.0,
             "hitstop": 3, "shake_strength": 5, "shake_duration": 8,
             "swing_squash": (1.3, 0.75), "hit_squash": (1.5, 0.55)},
            {"anim": "thrust", "windup": 8, "swing_frames": 10, "cooldown": 13,
             "arc": 0, "tolerance": 28, "damage_mult": 2.2, "stance_mult": 1.6, "step_in": 6.5, "commit": 5,
             "hitstop": 6, "shake_strength": 10, "shake_duration": 14,
             "swing_squash": (0.6, 1.5), "hit_squash": (1.8, 0.4)},
        ],
        "special": {    # whirlwind: hold left to spin longer
            "anim": "spin", "charge": 40, "power": (1.3, 1.3), "spins": (1, 3),
            "swing_frames": 15, "cooldown": 14, "commit": 8, "move": 0.7, "step_in": 2.0,
            "arc": 360, "tolerance": 45, "damage_mult": 1.1, "stance_mult": 1.0,
            "hitstop": 3, "shake_strength": 6, "shake_duration": 8,
            "swing_squash": (1.4, 0.7), "hit_squash": (1.6, 0.5)},
    },

    "axe": {
        "name": "War Axe", "type": "melee", "class": "medium",
        "damage": 38.0, "length": 58, "impact": 2, "stance": 20, "step_in": 3.2,
        "dash_damage": 1.3,
        "block": {"reduction": 0.45, "stance_cost": 1.4, "parry": 8, "stagger": 60},
        "combo": [
            {"anim": "sweep_right", "swing_frames": 12, "cooldown": 21,
             "arc": 160, "tolerance": 45, "damage_mult": 1.0, "commit": 6,
             "hitstop": 5, "shake_strength": 8, "shake_duration": 12,
             "swing_squash": (1.5, 0.6), "hit_squash": (1.8, 0.4)},
            {"anim": "overhead", "windup": 16, "swing_frames": 12, "cooldown": 18,
             "arc": 0, "blast": 26, "damage_mult": 2.4, "stance_mult": 1.6, "impact_bonus": 1, "commit": 8,
             "hitstop": 8, "shake_strength": 13, "shake_duration": 16,
             "swing_squash": (0.5, 1.6), "hit_squash": (2.0, 0.3)},
        ],
        "special": {
            "anim": "spin", "charge": 46, "power": (1.3, 1.3), "spins": (1, 3),
            "swing_frames": 18, "cooldown": 18, "commit": 10, "move": 0.6, "step_in": 2.0,
            "arc": 360, "tolerance": 45, "damage_mult": 1.0, "stance_mult": 1.0,
            "hitstop": 4, "shake_strength": 7, "shake_duration": 9,
            "swing_squash": (1.4, 0.7), "hit_squash": (1.6, 0.5)},
    },

    # ── Light: fastest and weakest (round 2 adds dual wielding) ──────────────
    "dagger": {
        "name": "Steel Dagger", "type": "melee", "class": "light",
        "damage": 13.0, "length": 32, "impact": 1, "stance": 3, "step_in": 2.6,
        "dash_damage": 1.2,
        "block": {"reduction": 0.25, "stance_cost": 1.8, "parry": 0, "stagger": 0},
        "combo": [
            {"anim": "sweep_right", "swing_frames": 6, "cooldown": 9,
             "arc": 90, "tolerance": 40, "damage_mult": 1.0,
             "hitstop": 1, "shake_strength": 2, "shake_duration": 5,
             "swing_squash": (1.15, 0.88), "hit_squash": (1.3, 0.7)},
            {"anim": "sweep_left", "swing_frames": 6, "cooldown": 9,
             "arc": 90, "tolerance": 40, "damage_mult": 1.0,
             "hitstop": 1, "shake_strength": 2, "shake_duration": 5,
             "swing_squash": (1.15, 0.88), "hit_squash": (1.3, 0.7)},
        ],
    },

    # ── Two-handed: slow, breaks stances, no block at all: dodge or strike first ─
    "hammer": {
        "name": "Great Hammer", "type": "melee", "class": "two-handed", "two_handed": True,
        "damage": 46.0, "length": 60, "impact": 3, "stance": 34, "step_in": 3.6,
        "dash_damage": 1.3,
        "combo": [
            {"anim": "sweep_right", "windup": 9, "swing_frames": 13, "cooldown": 25,
             "arc": 150, "tolerance": 44, "damage_mult": 1.0, "commit": 9,
             "hitstop": 7, "shake_strength": 9, "shake_duration": 13,
             "swing_squash": (1.4, 0.7), "hit_squash": (1.9, 0.35)},
            {"anim": "overhead", "windup": 16, "swing_frames": 13, "cooldown": 20,
             "arc": 0, "blast": 34, "damage_mult": 1.8, "stance_mult": 1.5, "commit": 11,
             "hitstop": 10, "shake_strength": 15, "shake_duration": 20,
             "swing_squash": (0.6, 1.5), "hit_squash": (2.1, 0.3)},
        ],
        "charged": {
            "anim": "overhead", "charge": 48, "power": (1.7, 1.4),
            "swing_frames": 14, "cooldown": 24, "commit": 13, "step_in": 5.0, "hyper_armor": True,
            "arc": 0, "blast": 50, "damage_mult": 2.0, "stance_mult": 2.0, "impact_bonus": 1,
            "hitstop": 12, "shake_strength": 18, "shake_duration": 24,
            "swing_squash": (0.6, 1.6), "hit_squash": (2.2, 0.3)},
        "special": {    # jump and earthquake: safe in the air, wide open afterwards
            "anim": "leap", "windup": 8, "swing_frames": 28, "cooldown": 44, "commit": 72,
            "distance": 150, "height": 62, "arc": 0, "blast": 105,
            "damage_mult": 1.6, "stance_mult": 3.0, "impact_bonus": 1, "hyper_armor": True,
            "hitstop": 10, "shake_strength": 18, "shake_duration": 26,
            "swing_squash": (0.7, 1.4), "hit_squash": (2.0, 0.3)},
    },
}


SHIELDS = {
    "wooden_shield": {
        "name": "Wooden Shield", "type": "shield",
        "block": {"reduction": 0.85, "stance_cost": 0.7, "parry": 15, "stagger": 60},
        "color": (190, 150, 60), "color_rim": (230, 185, 90),
    },
}


def get_weapon(name):
    """Get a melee weapon by key. Returns sword as fallback."""
    return WEAPONS.get(name, WEAPONS["sword"])


def get_shield(name):
    """Get a shield by key. Returns None if name is None or not found."""
    return SHIELDS.get(name)


def reach(weapon):
    """Distance from the body to the tip of the weapon."""
    return HAND_REACH + weapon["length"]
