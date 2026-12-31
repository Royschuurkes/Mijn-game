# enemy_defs.py - Data-driven enemy definitions
# Single source of truth for all enemy stats and AI parameters.
# Adding a new enemy = adding a new dict entry.
# Tweaking an enemy = changing a number.
# poise, stance and broken_frames (how long it stays open after breaking): see stance.py

ENEMIES = {
    "wolf": {
        "name":        "Wolf",
        "hp_mult":     1.4,
        "poise":       1,
        "stance":      80,
        "broken_frames": 100,
        "speed_mult":  1.1,
        "radius":      13,
        "aggro_range": 200,
        "kb_mult":     1.0,        # knockback received multiplier
        "exp":         15,
        "ai":          "wolf",

        # Wolf AI parameters
        "standoff_dist":   180,
        "windup_frames":   30,
        "dash_frames":     28,
        "dash_speed_mult": 1.9,    # multiplier on DODGE_SPEED
        "recovery_frames": 100,
        "damage_mult":     1.4,    # multiplier on ENEMY_MELEE_DAMAGE: three bites and you are dead
    },

    "melee": {
        "name":        "Melee",
        "hp_mult":     1.2,
        "poise":       1,
        "stance":      80,
        "broken_frames": 100,
        "speed_mult":  1.0,
        "radius":      14,
        "aggro_range": 260,
        "kb_mult":     1.0,
        "exp":         12,
        "gold_chance": 0.20,
        "gold_range":  (2, 5),
        "ai":          "melee",

        # Melee AI parameters
        "reach":           64,     # starts its attack from here
        "blade":           40,     # length of the sword
        "hit_range":       68,     # the blade hits up to here
        "attack_cooldown": 95,
        "windup_frames":   28,
        "lunge":           4.5,
        "anim_frames":     20,
    },

    "ranged": {
        "name":        "Ranged",
        "hp_mult":     0.7,
        "poise":       1,
        "stance":      40,
        "broken_frames": 100,
        "speed_mult":  1.0,
        "radius":      14,
        "aggro_range": 260,
        "kb_mult":     1.0,
        "exp":         18,
        "gold_chance": 0.20,
        "gold_range":  (2, 5),
        "ai":          "ranged",

        # Ranged AI parameters
        "flee_dist":       130,
        "target_dist":     240,
        "aim_frames":      35,
        "salvo_size":      3,
        "salvo_interval":  8,
    },

    "iron_warden": {
        "name":        "The Iron Warden",
        "hp_mult":     3.5,
        "poise":       3,
        "stance":      120,
        "broken_frames": 140,
        "armored":     True,      # blades spark off his plate
        "speed_mult":  0.85,
        "radius":      18,
        "aggro_range": 280,
        "kb_mult":     0.5,       # hard to knock back
        "exp":         40,
        "gold_chance": 0,         # drops key instead
        "loot_item":   "rusted_key",
        "loot_armor":  "iron_helm",
        "ai":          "melee",

        # Melee AI parameters
        "reach":           74,
        "blade":           50,
        "hit_range":       82,
        "attack_cooldown": 85,
        "windup_frames":   36,
        "lunge":           5.5,
        "damage_mult":     1.5,
        "anim_frames":     22,
    },
}


def get_enemy(name):
    """Get enemy definition by key. Returns melee as fallback."""
    return ENEMIES.get(name, ENEMIES["melee"])
