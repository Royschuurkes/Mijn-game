# armor.py - All armor and what it does. Tweak the numbers here to balance.
#
# mods are multipliers: 1.0 = normal, 0 = free, 0.65 = 35% less.
#   dodge_refill    how fast slots return      dodge_speed     distance of your dodge
#   block_stance    stance a block costs you   stance_gain     stance you get back from hits
#   sprint_speed    how fast you sprint        damage_taken    damage you receive
#   aggro           distance at which enemies see you
# adds are added up: dodge_slots = extra dodge slots
#
# New piece: add it here AND draw it in character.py (same key in PIECES).

SLOTS = {"head": "Head", "body": "Body", "cloak": "Cloak"}

ARMOR = {
    # ── Head ─────────────────────────────────────────────────────────────────
    "wayfarers_hat": {
        "name": "Wayfarer's Hat", "slot": "head",
        "mods": {"dodge_refill": 1.6},        # becomes mana regen once mana exists
        "effect": "Dodges return 60% faster", "drawback": "",
        "lore": "Its owner knew every road. Then the roads began to move.",
    },
    "iron_helm": {
        "name": "Iron Helm", "slot": "head",
        "mods": {"block_stance": 0.6},
        "effect": "Blocking wears you down 40% less", "drawback": "",
        "lore": "Dented on the inside. No one at the keep will say how.",
    },
    "hood": {
        "name": "Hood", "slot": "head",
        "mods": {"aggro": 0.6},
        "effect": "Enemies spot you from 40% closer", "drawback": "",
        "lore": "The woods look for faces. Do not give them one.",
    },
    # ── Body ─────────────────────────────────────────────────────────────────
    "leather_harness": {
        "name": "Leather Harness", "slot": "body",
        "mods": {"stance_gain": 2.0},
        "effect": "Hits restore twice as much stance", "drawback": "",
        "lore": "Cut for someone who meant to strike first.",
    },
    "plate_armor": {
        "name": "Plate Armor", "slot": "body",
        "mods": {"damage_taken": 0.65, "dodge_speed": 0.75},
        "effect": "Take 35% less damage", "drawback": "Dodges cover 25% less ground",
        "lore": "The order's crest was filed away, slowly and with care.",
    },
    # ── Cloak ────────────────────────────────────────────────────────────────
    "travel_cloak": {
        "name": "Travel Cloak", "slot": "cloak",
        "mods": {"sprint_speed": 1.2},
        "effect": "You sprint 20% faster", "drawback": "",
        "lore": "Still smells of campfires that were never lit.",
    },
    "shadow_cloak": {
        "name": "Shadow Cloak", "slot": "cloak",
        "mods": {}, "adds": {"dodge_slots": 1},
        "effect": "One extra dodge", "drawback": "",
        "lore": "It moves a moment before you do.",
    },
}

ARMOR_COLOR = (178, 158, 228)

# ── Where armor comes from ───────────────────────────────────────────────────
# The Iron Warden drops the Iron Helm (loot_armor in enemy_defs.py) and the forge
# in the hub sells Plate Armor. Everything else is found in iron chests.
CHEST_ARMOR = ["wayfarers_hat", "hood", "leather_harness", "travel_cloak", "shadow_cloak"]


def armor_name(key):
    return ARMOR.get(key, {}).get("name", key)


def worn(save):
    """Definitions of everything the player is wearing."""
    armor = save.get("armor") or {}
    return [ARMOR[armor[s]] for s in SLOTS if armor.get(s) in ARMOR]


def armor_mod(save, key):
    """Combined multiplier of everything worn."""
    total = 1.0
    for piece in worn(save):
        total *= piece["mods"].get(key, 1.0)
    return total


def armor_add(save, key):
    """Sum of everything worn, for bonuses that are counted."""
    return sum(piece.get("adds", {}).get(key, 0) for piece in worn(save))


def toggle_armor(save, key):
    """Put a piece on, or take it off when already worn."""
    armor = save.setdefault("armor", {})
    slot  = ARMOR[key]["slot"]
    armor[slot] = None if armor.get(slot) == key else key


def owns_armor(save, key):
    return key in save.get("inventory_armor", [])


def chest_pool(save):
    """Armor an iron chest can still contain."""
    pool = list(CHEST_ARMOR)
    # The Warden only appears while Edric is still in the woods.
    # Afterwards his helm can turn up in chests, so it is never lost for good.
    if "edric" in save.get("npcs_rescued", []) + save.get("npcs_killed", []):
        pool.append("iron_helm")
    # With both smiths dead nobody can forge Plate Armor any more
    if {"edric", "corvin"} <= set(save.get("npcs_killed", [])):
        pool.append("plate_armor")
    return [k for k in pool if not owns_armor(save, k)]
