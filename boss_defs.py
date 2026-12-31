# boss_defs.py - Data-driven boss definitions
# Single source of truth for all boss stats, attack patterns, and phase transitions.
# Adding a new boss = adding a new dict entry.
# Tweaking a boss = changing a number.

from constants import DODGE_SPEED

BOSSES = {
    "forest_warrior": {
        "name":       "The Ancient Bear",
        "hp":         700.0,
        "radius":     38,
        "speed":      1.6,
        "exp":        150,

        # Stance (see stance.py). Only swipes and the charge can be parried:
        # those glint just before they hit. The slam and the jump must be dodged.
        "stance":         300,
        "broken_frames":  180,
        "parry_stance":   {"melee": 75, "charge": 130},   # stance damage of a parry
        "parry_stun":     {"melee": 55, "charge": 95},    # frames it reels after a parry
        "gold_range": (30, 60),

        # Phase 2
        "phase2_threshold":   0.5,     # HP ratio to trigger phase 2
        "phase2_speed_mult":  1.3,     # speed multiplier in phase 2
        "phase2_windup_mult": 0.8,     # windup becomes faster
        "phase2_cd_mult":     0.75,    # cooldowns become shorter

        # Attacks
        "attacks": {
            "melee": {
                "windup":       30,
                "frames":       16,
                "cooldown":     160,     # meer tijd tussen combo's
                "damage":       22.0,    # per hit — 3-hit combo (max 66 totaal)
                "reach":        120,
                "recovery":     35,
                "combo_hits":   3,
                "combo_gap":    10,      # frames pauze tussen hits
                "lunge_speeds": [6.5, 9.0, 12.0],  # escalerende lunge per hit
            },
            "charge": {
                "windup":     38,
                "duration":   22,
                "cooldown":   120,
                "damage":     28.0,
                "speed":      DODGE_SPEED * 2.2,
                "recovery":   45,
            },
            "stamp": {
                "windup":     75,        # trager, meer telegraph
                "active":     10,
                "cooldown":   200,
                "damage":     65.0,      # hard gestraft als je er in staat
                "max_radius": 200,
                "ring_speed": 3.5,       # langzamer expanderende ring
                "recovery":   60,
            },
            "jump": {
                "windup":       30,      # crouch before jumping
                "airtime":      45,      # frames in the air
                "land_damage":  45.0,    # high damage on hit
                "land_radius":  70,      # AoE radius at landing
                "stun_duration": 70,     # grootste punish window (3-4 hits)
                "cooldown":     220,
                "shadow_grow":  0.8,
            },
        },

        # Attack selection weights (checked in order, first match wins)
        "attack_priority": [
            {"attack": "stamp",  "min_range": 60,  "weight": 0.45},
            {"attack": "charge", "min_range": 60,  "weight": 0.50},
            {"attack": "jump",   "min_range": 120, "weight": 0.35},
            {"attack": "melee",  "min_range": 0,   "weight": 0.70},
        ],
    },
}


def get_boss(name):
    """Get boss definition by key. Returns forest_warrior as fallback."""
    return BOSSES.get(name, BOSSES["forest_warrior"])
