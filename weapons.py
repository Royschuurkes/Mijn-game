# weapons.py - Weapon and shield definitions
# Single source of truth for all weapon/shield values. Every number can be tuned.
#
# Controls, the same rule for every weapon:
#   left click          the combo
#   right click         what the other hand does: block, a charged attack, or for a light weapon
#                       without a shield a rush: a dash that ends in a stab, or with two weapons in many
#   right + left click  pressed together: the special attack of the weapon, also with a shield
#   left, guard is up   one slow stab. A shield stays in front of you while you do it
#   left after a dodge  a lunge, and the combo follows it quickly. It costs you the dodge
# No dash covers more ground than a dodge (96 pixels), or nobody would dodge.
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
#   lunge   - left right after a dodge: a jump behind the weapon, and only a short pause
#   rush    - right click of a light weapon: moves that follow by themselves, with a real pause at the end
#
# Per move:
#   anim         - "sweep_right", "sweep_left": level, across the body
#                  "stabl": stab with the left hand, "cross": both blades, hits twice, "poke": from behind a shield, "pounce": both points ahead
#                  "rise" (right hip to over the left shoulder), "cut" (from there down to the right)
#                  "thrust" (leans back first), "stab" (short, keeps going), "overhead", "spin", "leap"
#                  "shadow": slips through an enemy, see SHADOW_STEP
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
#   push         - cross: the same, but only for the second blade
#   hyper_armor  - you cannot be interrupted
#   hitstop, shake_strength, shake_duration, hit_squash - how it feels

HAND_REACH = 19         # pixels from the body to a stretched out hand

# Special of the light weapons. Costs a dodge: he slips straight through an enemy and stabs it in
# the back. Nothing can hit him until the stab comes out. Was the enemy just attacking? Then the
# attack breaks off and "power" counts: (damage, stance) multiplier.
SHADOW_STEP = {
    "anim": "shadow", "swing_frames": 9, "cooldown": 0, "commit": 99, "arc": 0,
    "range": 190,       # how far away the enemy may be: more than the distance a wolf leaps from
    "free": 90,       # how far he slips without an enemy
    "stab": {
        "anim": "stab", "backstab": True, "windup": 4, "swing_frames": 8, "cooldown": 18, "commit": 12,
        "arc": 0, "tolerance": 40, "damage_mult": 2.2, "stance_mult": 3.0, "impact_bonus": 1, "power": (2.0, 3.0),
        "reach": 6, "step": 24,
        "hitstop": 7, "shake_strength": 9, "shake_duration": 12, "hit_squash": (1.8, 0.4)},
}

WEAPONS = {
    # ── Medium: quick enough to react with, blocks by itself ─────────────────
    "sword": {
        "name": "Iron Sword", "type": "melee", "class": "medium",
        "damage": 25.0, "length": 54, "impact": 2, "stance": 14, "step": 28,
        "lunge": {      # left, right after a dodge
            "anim": "thrust", "windup": 4, "swing_frames": 13, "cooldown": 9, "commit": 18,
            "distance": 75, "height": 9, "arc": 0, "damage_mult": 1.5, "stance_mult": 1.5,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 6, "shake_strength": 9, "shake_duration": 12, "hit_squash": (1.8, 0.4)},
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

    # ── Light: fastest and weakest, one in each hand if you like (see DUAL) ──
    "dagger": {
        "name": "Steel Dagger", "type": "melee", "class": "light",
        "damage": 13.0, "length": 32, "impact": 1, "stance": 3, "step": 22,
        "lunge": {      # left, right after a dodge
            "anim": "thrust", "windup": 3, "swing_frames": 11, "cooldown": 7, "commit": 15,
            "distance": 70, "height": 8, "arc": 0, "damage_mult": 1.9, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 4, "shake_strength": 6, "shake_duration": 9, "hit_squash": (1.6, 0.5)},
        "rush": [{      # right click, with an empty left hand
            "anim": "thrust", "windup": 5, "swing_frames": 13, "cooldown": 20, "commit": 25,
            "distance": 82, "height": 11, "arc": 0, "damage_mult": 2.2, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 5, "shake_strength": 7, "shake_duration": 10, "hit_squash": (1.6, 0.5)}],
        "special": SHADOW_STEP,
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
        "lunge": {      # left, right after a dodge
            "anim": "thrust", "windup": 3, "swing_frames": 12, "cooldown": 8, "commit": 16,
            "distance": 72, "height": 8, "arc": 0, "damage_mult": 1.7, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 5, "shake_strength": 7, "shake_duration": 10, "hit_squash": (1.7, 0.45)},
        "rush": [{      # right click, with an empty left hand
            "anim": "thrust", "windup": 6, "swing_frames": 14, "cooldown": 23, "commit": 28,
            "distance": 82, "height": 12, "arc": 0, "damage_mult": 2.0, "stance_mult": 2.0,
            "impact_bonus": 1, "tolerance": 28, "reach": 6,
            "hitstop": 6, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)}],
        "special": SHADOW_STEP,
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
        "lunge": {      # left, right after a dodge
            "anim": "overhead", "windup": 9, "swing_frames": 20, "cooldown": 16, "commit": 34,
            "distance": 80, "height": 26, "arc": 0, "damage_mult": 1.4, "stance_mult": 1.5,
            "impact_bonus": 1, "blast": 44,
            "hitstop": 11, "shake_strength": 16, "shake_duration": 20, "hit_squash": (2.2, 0.3)},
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


# From behind a raised guard you only have this: one slow stab, no combo, and a pause before the next one.
# Without a shield your weapon is your guard, so it is down while you stab.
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
         "push": 6.0,        # throws them back, just far enough for a rush
         "hitstop": 5, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)},
    ],
    "backstab": {"anim": "pounce", "hand": 0, "damage_mult": 1.5},      # after a shadow step: both blades at once
    "rush": [{          # right click: a leap behind both points ...
        "anim": "pounce", "hand": 0, "windup": 6, "swing_frames": 15, "cooldown": 0, "commit": 15,
        "distance": 82, "height": 22, "arc": 0, "damage_mult": 0.9, "stance_mult": 1.6,
        "impact_bonus": 1, "tolerance": 32, "reach": 6,
        "hitstop": 5, "shake_strength": 8, "shake_duration": 11, "hit_squash": (1.7, 0.45)}
    ] + [               # ... and then four quick stabs: right, left, right, left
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
