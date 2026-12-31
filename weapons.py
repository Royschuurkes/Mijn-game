# weapons.py - Weapon and shield definitions
# Single source of truth for all weapon/shield values. Every number can be tuned.
#
# Controls, the same rule for every weapon:
#   left click          the combo
#   right click         what the other hand does: block, a charged attack, or with a second light
#                       weapon a leaping stab (and again: a flurry of stabs), see DUAL below
#   right + left click  the special attack of the weapon, also with a shield.
#                       No special yet (light weapon): one slow stab from behind your guard
#
# Per weapon:
#   length  - pixels from hand to tip. What you see is what hits: reach follows from this
#   impact  - how heavy a blow is, stance - how fast it wears down a stance (see stance.py)
#   slow    - light weapons: extra frames after every blow of a pair
#   step    - pixels you step forward with a swing, at most: you stop in front of what you hit
#   combo   - list of moves, the last one is the finisher
#   block   - reduction:   part of the damage it stops
#             stance_cost: how much of your own stance a blocked blow takes (times its damage)
#             parry:       frames in which a parry works (0 = cannot parry)
#             stagger:     frames an enemy reels after a parry
#   charged - move for holding the right button (only when there is no block)
#   special - move for right + left
#   lunge   - sprint + left: a long jump behind the weapon, with a real pause after landing
#
# Per move:
#   anim         - "sweep_right", "sweep_left": level, across the body
#                  "stabl": stab with the left hand, "cross": both blades, hits twice, "pounce": both points ahead
#                  "rise" (right hip to over the left shoulder), "cut" (from there down to the right)
#                  "thrust" (leans back first), "stab" (short, keeps going), "overhead", "spin", "leap"
#   windup       - frames before the swing starts
#   swing_frames - how long the swing lasts
#   cooldown     - combo step: frames from the start of the swing until the next one can start
#                  finisher, charged, special: frames after the swing ends
#   arc          - angle the blade travels
#   coil         - degrees the blade is drawn back beyond that during the windup
#   tolerance    - how many degrees next to the blade still count as a hit
#   damage_mult, stance_mult - multipliers on the weapon's damage and stance
#   impact_bonus - added to the weapon's impact
#   step         - instead of the weapon's own
#   reach        - pixels further than the weapon's own reach: a lunge
#   move         - walking speed during the swing (1.0 = normal)
#   commit       - frames before you can dodge or block out of it (default 3)
#   blast        - hits everything in a circle of this size, where the weapon lands
#   charge       - frames to full charge, power - (damage, stance) multiplier at full charge
#   distance, height - how far and high a leap or lunge carries you
#   spins        - whirlwind: full turns of the body; the blade travels almost half a turn more
#   knockback    - multiplier on how far a blow throws enemies
#   hyper_armor  - you cannot be interrupted
#   hitstop, shake_strength, shake_duration, hit_squash - how it feels

HAND_REACH = 19         # pixels from the body to a stretched out hand

WEAPONS = {
    # ── Medium: quick enough to react with, blocks by itself ─────────────────
    "sword": {
        "name": "Iron Sword", "type": "melee", "class": "medium",
        "damage": 25.0, "length": 54, "impact": 2, "stance": 14, "step": 28,
        "lunge": {      # sprint + left
            "anim": "thrust", "windup": 7, "swing_frames": 15, "cooldown": 30, "commit": 37,
            "distance": 165, "height": 14, "arc": 0, "damage_mult": 1.6, "stance_mult": 1.6,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 7, "shake_strength": 11, "shake_duration": 14, "hit_squash": (1.9, 0.35)},
        "block": {"reduction": 0.55, "stance_cost": 1.2, "parry": 10, "stagger": 50},
        "combo": [
            {"anim": "rise", "windup": 5, "swing_frames": 9, "cooldown": 12,
             "arc": 125, "coil": 45, "tolerance": 40, "damage_mult": 1.0,
             "hitstop": 4, "shake_strength": 6, "shake_duration": 9,
             "hit_squash": (1.5, 0.55)},
            {"anim": "cut", "windup": 4, "swing_frames": 9, "cooldown": 12,
             "arc": 125, "coil": 45, "tolerance": 40, "damage_mult": 1.15,
             "hitstop": 5, "shake_strength": 7, "shake_duration": 10,
             "hit_squash": (1.7, 0.45)},
            {"anim": "thrust", "windup": 10, "swing_frames": 10, "cooldown": 11,
             "arc": 0, "tolerance": 28, "damage_mult": 2.2, "stance_mult": 1.6, "impact_bonus": 1,
             "step": 44, "reach": 6, "commit": 5,
             "hitstop": 5, "shake_strength": 10, "shake_duration": 14,
             "hit_squash": (1.8, 0.4)},
        ],
        "special": {    # whirlwind: one wild turn that throws everyone off you
            "anim": "spin", "windup": 9, "spins": 1,
            "swing_frames": 18, "cooldown": 24, "commit": 12, "move": 0.7, "step": 14,
            "arc": 360, "tolerance": 45, "damage_mult": 1.3, "stance_mult": 1.0, "impact_bonus": 1, "knockback": 1.7,
            "hitstop": 4, "shake_strength": 8, "shake_duration": 10,
            "hit_squash": (1.6, 0.5)},
    },

    "axe": {
        "name": "War Axe", "type": "melee", "class": "medium",
        "damage": 38.0, "length": 58, "impact": 2, "stance": 20, "step": 28,
        "lunge": {      # sprint + left
            "anim": "overhead", "windup": 10, "swing_frames": 20, "cooldown": 32, "commit": 44,
            "distance": 150, "height": 26, "arc": 0, "damage_mult": 1.6, "stance_mult": 1.6,
            "impact_bonus": 1, "blast": 34,
            "hitstop": 9, "shake_strength": 14, "shake_duration": 17, "hit_squash": (2.1, 0.3)},
        "block": {"reduction": 0.45, "stance_cost": 1.4, "parry": 8, "stagger": 60},
        "combo": [
            {"anim": "sweep_right", "windup": 5, "swing_frames": 12, "cooldown": 19,
             "arc": 160, "tolerance": 45, "damage_mult": 1.0, "commit": 6,
             "hitstop": 5, "shake_strength": 8, "shake_duration": 12,
             "hit_squash": (1.8, 0.4)},
            {"anim": "overhead", "windup": 16, "swing_frames": 12, "cooldown": 18,
             "arc": 0, "blast": 26, "damage_mult": 2.4, "stance_mult": 1.6, "impact_bonus": 1, "commit": 8,
             "hitstop": 8, "shake_strength": 13, "shake_duration": 16,
             "hit_squash": (2.0, 0.3)},
        ],
        "special": {
            "anim": "spin", "windup": 12, "spins": 1,
            "swing_frames": 21, "cooldown": 28, "commit": 14, "move": 0.6, "step": 14,
            "arc": 360, "tolerance": 45, "damage_mult": 1.2, "stance_mult": 1.0, "impact_bonus": 1, "knockback": 1.9,
            "hitstop": 5, "shake_strength": 9, "shake_duration": 11,
            "hit_squash": (1.6, 0.5)},
    },

    # ── Light: fastest and weakest, one in each hand if you like (see DUAL) ──
    "dagger": {
        "name": "Steel Dagger", "type": "melee", "class": "light",
        "damage": 13.0, "length": 32, "impact": 1, "stance": 3, "step": 22,
        "lunge": {      # sprint + left
            "anim": "thrust", "windup": 5, "swing_frames": 12, "cooldown": 24, "commit": 29,
            "distance": 150, "height": 12, "arc": 0, "damage_mult": 2.2, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 5, "shake_strength": 7, "shake_duration": 10, "hit_squash": (1.6, 0.5)},
        "block": {"reduction": 0.25, "stance_cost": 1.8, "parry": 0, "stagger": 0},
        "combo": [
            {"anim": "stab", "windup": 4, "swing_frames": 6, "cooldown": 11,  # one stab, as often as you like
             "arc": 0, "tolerance": 30, "damage_mult": 1.3, "reach": 6, "step": 16,
             "hitstop": 2, "shake_strength": 3, "shake_duration": 5,
             "hit_squash": (1.3, 0.7)},
        ],
    },
    "shortsword": {     # longer and heavier than the dagger, but slower
        "name": "Short Sword", "type": "melee", "class": "light",
        "damage": 17.0, "length": 42, "impact": 1, "stance": 5, "step": 24, "slow": 3,
        "lunge": {      # sprint + left
            "anim": "thrust", "windup": 6, "swing_frames": 13, "cooldown": 27, "commit": 32,
            "distance": 155, "height": 13, "arc": 0, "damage_mult": 2.0, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 6, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)},
        "block": {"reduction": 0.3, "stance_cost": 1.7, "parry": 0, "stagger": 0},
        "combo": [
            {"anim": "stab", "windup": 5, "swing_frames": 7, "cooldown": 14,
             "arc": 0, "tolerance": 30, "damage_mult": 1.3, "reach": 6, "step": 18,
             "hitstop": 3, "shake_strength": 4, "shake_duration": 6,
             "hit_squash": (1.4, 0.6)},
        ],
    },

    # ── Two-handed: slow, breaks stances, no block at all: dodge or strike first ─
    "hammer": {
        "name": "Great Hammer", "type": "melee", "class": "two-handed", "two_handed": True,
        "damage": 46.0, "length": 60, "impact": 3, "stance": 34, "step": 32,
        "lunge": {      # sprint + left
            "anim": "overhead", "windup": 13, "swing_frames": 24, "cooldown": 44, "commit": 56,
            "distance": 150, "height": 34, "arc": 0, "damage_mult": 1.5, "stance_mult": 1.6,
            "impact_bonus": 1, "blast": 48,
            "hitstop": 12, "shake_strength": 17, "shake_duration": 22, "hit_squash": (2.2, 0.3)},
        "combo": [
            {"anim": "sweep_right", "windup": 9, "swing_frames": 13, "cooldown": 25,
             "arc": 150, "tolerance": 44, "damage_mult": 1.0, "commit": 9,
             "hitstop": 7, "shake_strength": 9, "shake_duration": 13,
             "hit_squash": (1.9, 0.35)},
            {"anim": "overhead", "windup": 16, "swing_frames": 13, "cooldown": 20,
             "arc": 0, "blast": 34, "damage_mult": 1.8, "stance_mult": 1.5, "commit": 11,
             "hitstop": 10, "shake_strength": 15, "shake_duration": 20,
             "hit_squash": (2.1, 0.3)},
        ],
        "charged": {
            "anim": "overhead", "charge": 48, "power": (1.7, 1.4),
            "swing_frames": 14, "cooldown": 24, "commit": 13, "step": 40, "hyper_armor": True,
            "arc": 0, "blast": 50, "damage_mult": 2.0, "stance_mult": 2.0, "impact_bonus": 1,
            "hitstop": 12, "shake_strength": 18, "shake_duration": 24,
            "hit_squash": (2.2, 0.3)},
        "special": {    # jump and earthquake: safe in the air, wide open afterwards
            "anim": "leap", "windup": 8, "swing_frames": 28, "cooldown": 44, "commit": 72,
            "distance": 150, "height": 62, "arc": 0, "blast": 105,
            "damage_mult": 1.6, "stance_mult": 3.0, "impact_bonus": 1, "hyper_armor": True,
            "hitstop": 10, "shake_strength": 18, "shake_duration": 26,
            "hit_squash": (2.0, 0.3)},
    },
}


# From behind a raised guard a weapon without a special only has this: one slow stab, no combo.
# The guard drops while you stab, and there is a pause before the next one.
GUARD_STAB = {
    "anim": "stab", "windup": 13, "swing_frames": 8, "cooldown": 34, "commit": 8,
    "arc": 0, "tolerance": 28, "damage_mult": 0.8, "stance_mult": 0.5, "step": 12,
    "hitstop": 3, "shake_strength": 4, "shake_duration": 7,
    "hit_squash": (1.3, 0.7),
}

# A light weapon in each hand. No block at all: you attack or you dodge.
# "hand": 1 = right, -1 = left, 0 = both. The weapon in that hand decides damage, stance and reach.
DUAL = {
    "combo": [          # left click
        {"anim": "stab", "hand": 1, "windup": 3, "swing_frames": 5, "cooldown": 7,
         "arc": 0, "tolerance": 30, "damage_mult": 1.2, "reach": 6, "step": 16,
         "hitstop": 2, "shake_strength": 3, "shake_duration": 5, "hit_squash": (1.3, 0.7)},
        {"anim": "stabl", "hand": -1, "windup": 3, "swing_frames": 5, "cooldown": 7,
         "arc": 0, "tolerance": 30, "damage_mult": 1.2, "reach": 6, "step": 16,
         "hitstop": 2, "shake_strength": 3, "shake_duration": 5, "hit_squash": (1.3, 0.7)},
        {"anim": "cross", "hand": 0, "windup": 7, "swing_frames": 9, "cooldown": 9, "commit": 5,
         "arc": 0, "tolerance": 60, "damage_mult": 0.75, "stance_mult": 0.9, "impact_bonus": 1, "step": 26,
         "hitstop": 5, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)},
    ],
    "pounce": {         # right click: a leap behind both points
        "anim": "pounce", "hand": 0, "windup": 6, "swing_frames": 15, "cooldown": 22, "commit": 24,
        "distance": 125, "height": 26, "arc": 0, "damage_mult": 1.2, "stance_mult": 1.6,
        "impact_bonus": 1, "tolerance": 32, "reach": 6,
        "hitstop": 5, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)},
    "flurry": [         # right click again: right, left, right, left, all by itself
        {"anim": anim, "hand": hand, "windup": 2, "swing_frames": 4, "cooldown": 0,
         "arc": 0, "tolerance": 32, "damage_mult": 0.9, "reach": 6, "step": 9,
         "hitstop": 2, "shake_strength": 3, "shake_duration": 4, "hit_squash": (1.3, 0.7)}
        for anim, hand in (("stab", 1), ("stabl", -1), ("stab", 1))
    ] + [
        {"anim": "stabl", "hand": -1, "windup": 4, "swing_frames": 7, "cooldown": 30, "commit": 14,
         "arc": 0, "tolerance": 32, "damage_mult": 1.6, "stance_mult": 2.0, "impact_bonus": 1, "reach": 8,
         "step": 22, "hitstop": 5, "shake_strength": 8, "shake_duration": 10, "hit_squash": (1.7, 0.45)},
    ],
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


def off_weapon(save):
    """The weapon in the left hand, or None. Only a light one, next to another light one."""
    off = WEAPONS.get(save.get("off_hand"))
    return off if off and off["class"] == get_weapon(save.get("main_hand"))["class"] == "light" else None


def equip_weapon(save, key):
    """Take a weapon in the right hand. The left one is put away when they do not go together."""
    save["main_hand"] = key
    if save.get("off_hand") in WEAPONS and not off_weapon(save):
        save["off_hand"] = None


def toggle_off_hand(save, key):
    """Take a shield or light weapon in the left hand, or put it away. False when it does not fit."""
    before = save.get("off_hand")
    save["off_hand"] = None if before == key else key
    if key in WEAPONS and before != key and not off_weapon(save):
        save["off_hand"] = before
        return False
    return True


def reach(weapon, move=None):
    """Distance from the body to the tip of the weapon."""
    return HAND_REACH + weapon["length"] + (move or {}).get("reach", 0)
