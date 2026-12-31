# main.py - Entry point and scene manager
# Test game:   python main.py --test   (all armor and weapons, starts in the forest, separate savegame)
# Combat lab:  python main.py --lab    (one clearing to practise and tune fights, see lab.py)
import os
import sys

import pygame
import constants
from armor import ARMOR
from weapons import WEAPONS, SHIELDS
from constants import load_save, save_game, SCREEN_W, SCREEN_H, FPS
import graphics
import sound


def load_test_save():
    """Switch to savegame_test.json (first time: a copy of the real save) with all gear unlocked."""
    real = load_save()
    constants.SAVE_FILE = "savegame_test.json"
    save = load_save() if os.path.exists(constants.SAVE_FILE) else real
    save["inventory_armor"]   = list(ARMOR)
    save["inventory_weapons"] = list(WEAPONS)
    save["inventory_shields"] = list(SHIELDS)
    return save


def main(test=False, lab=False):
    pygame.init()

    # FULLSCREEN | SCALED: pygame renders at SCREEN_W x SCREEN_H internally
    # and scales it to fill the monitor automatically, including mouse coordinates.
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.FULLSCREEN | pygame.SCALED)
    pygame.display.set_caption("The Forest")
    clock = pygame.time.Clock()

    sound.init_sound()

    save  = load_test_save() if test or lab else load_save()
    scene = "lab" if lab else "forest" if test else "hub"
    graphics.set_outfit(save.get("armor"))
    while graphics.preload_step():      # load the player now, not in the middle of a fight
        pass

    while True:
        if scene == "hub":
            from hub import HubScene
            result = HubScene(screen, clock, save).run()
        elif scene == "forest":
            from forest import ForestScene
            result = ForestScene(screen, clock, save).run()
        elif scene == "lab":
            from lab import CombatLab
            result = CombatLab(screen, clock, save).run()
        else:
            break

        if result == "quit":
            break
        elif result == "hub":
            save = load_save()
            scene = "hub"
        elif result == "forest":
            scene = "forest"
        else:
            break

    save_game(save)
    pygame.quit()


if __name__ == "__main__":
    main(test="--test" in sys.argv, lab="--lab" in sys.argv)
