# constants.py - Constants, save/load, stat calculations
import json, os, copy, sys

SAVE_FILE = "savegame.json"
# New art style (trial): python main.py --lab --new
# The screen has more pixels there. The world is still measured in the old ones: ZOOM = new per old.
NEW_ART = "--new" in sys.argv
SCREEN_W, SCREEN_H = (1200, 800) if NEW_ART else (800, 600)
ZOOM = 1.5 if NEW_ART else 1
VIEW_W, VIEW_H = (800, 532) if NEW_ART else (800, 600)      # part of the world on screen
FPS  = 60
TILE = 48

# ── Player stats ──────────────────────────────────────────────────────────────
BASE_HP      = 100.0

# ── Movement ──────────────────────────────────────────────────────────────────
PLAYER_SPEED   = 3.0
DODGE_SPEED    = 8.0
DODGE_FRAMES   = 12
DODGE_CD       = 20
SPRINT_SPEED   = 1.7

# ── Dodge slots and your own stance ───────────────────────────────────────────
DODGE_SLOTS  = 2        # to start with, gear adds more
DODGE_WAIT   = 90       # frames without dodging before slots start to return
DODGE_REFILL = 60       # frames per slot
PLAYER_STANCE = 100.0   # worn down by blocking
STANCE_DELAY  = 90      # frames without blocking a blow before it recovers
STANCE_REGEN  = 0.5     # per frame
STANCE_PER_HIT = 0.5    # part of the stance damage you deal that comes back to you
PARRY_STANCE  = 35      # what a parry gives back, on top of one dodge slot
PLAYER_STUN   = 55      # frames stunned when your stance breaks

# ── Combat ────────────────────────────────────────────────────────────────────
PLAYER_DAMAGE      = 25.0
ENEMY_MELEE_DAMAGE = 25.0
ARROW_DAMAGE       = 25.0
ENEMY_BASE_HP      = 100.0
ENEMY_SPEED        = 1.4
ARROW_SPEED        = 10

FLINCH_PLAYER    = 18
FLINCH_CD_PLAYER = 60
KNOCKBACK        = 10.0

# ── Tile types ────────────────────────────────────────────────────────────────
GRASS, PATH, TREE, BUSH = 0, 1, 2, 3

# ── Colours ───────────────────────────────────────────────────────────────────
C_GRASS        = (75, 155, 65);  C_GRASS_D      = (60, 135, 50)
C_BG           = (26, 32, 40)
C_PLAYER       = (80, 160, 255); C_PLAYER_DODGE = (180, 220, 255)
C_EYE          = (220, 240, 255); C_SHADOW      = (15, 25, 15)
C_SWORD        = (210, 210, 230); C_SHIELD       = (190, 150, 60)
C_MELEE        = (220, 80, 80);   C_RANGED       = (180, 80, 210)

# ── Save data ─────────────────────────────────────────────────────────────────
DEFAULT_SAVE = {
    "main_hand":          "sword",
    "off_hand":           None,
    "inventory_weapons":  ["sword"],
    "inventory_shields":  [],
    "armor":              {"head": None, "body": None, "cloak": None},
    "inventory_armor":    [],
    "highest_floor":      0,
    "items":              ["health_potion"],
    "item_charges":       {"health_potion": 3},
    "active_item_slot":   0,
    "exp":                0,
    "gold":               0,
    "npcs_rescued":       [],
    "npcs_killed":        [],
    "weapon_upgrades":    {},
    "active_effects": {
        "invis":       0,
        "fire_potion": 0,
    },
}

def load_save():
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE) as f:
                d = json.load(f)
            # Migrate old save format
            if "weapon" in d and "main_hand" not in d:
                d["main_hand"] = "sword"
                d["off_hand"]  = "wooden_shield"
                d["inventory_weapons"] = ["sword"]
                d["inventory_shields"] = ["wooden_shield"]
                del d["weapon"]
            for k, v in DEFAULT_SAVE.items():
                if k not in d:
                    d[k] = copy.deepcopy(v)
            return d
        except:
            pass
    return copy.deepcopy(DEFAULT_SAVE)

def save_game(save):
    with open(SAVE_FILE, "w") as f:
        json.dump(save, f, indent=2)

def reset_save():
    if os.path.exists(SAVE_FILE):
        os.remove(SAVE_FILE)

# ── Stat helpers ──────────────────────────────────────────────────────────────
def get_max_hp(save):       return BASE_HP
_UPGRADE_DAMAGE = {0: 0, 1: 12, 2: 28, 3: 52}
def get_bonus_damage(save, hand="main_hand"):
    weapon = save.get(hand, "sword")
    tier   = save.get("weapon_upgrades", {}).get(weapon, 0)
    return _UPGRADE_DAMAGE.get(tier, 0)
