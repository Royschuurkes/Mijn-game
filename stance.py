# stance.py - How enemies react to being hit. Shared by normal enemies and bosses.
#
# impact  how heavy a blow is     1 = dagger, 2 = sword, 3 = hammer (a heavy attack adds 1)
# poise   how firmly a target stands. impact minus poise decides the reaction:
#           below 0  nothing: only damage          (dagger or sword on the Iron Warden)
#           0        a short hitch                 (dagger on a wolf)
#           1        stagger: stuck in your combo  (sword on a wolf)
#           2+       launched backwards            (hammer on a wolf)
# stance  a meter that every blow and parry wears down. At zero the target breaks:
#         it cannot act for a while and takes extra damage.

UNSHAKEABLE = 99            # poise during attacks that cannot be interrupted

# reaction: (frames unable to act, knockback speed)
REACTIONS = {
    "none":    (0, 0.0),
    "hitch":   (8, 1.6),
    "stagger": (40, 3.2),   # must outlast the pause before a sword finisher
    "launch":  (46, 13.0),
}

BROKEN_DAMAGE       = 1.5   # damage multiplier on a broken target
BROKEN_DAMAGE_HEAVY = 2.2   # ... for a heavy attack: the reward for breaking a stance


def reaction(impact, poise):
    diff = impact - poise
    return "none" if diff < 0 else ("hitch", "stagger", "launch")[min(diff, 2)]


class Stance:
    def __init__(self, maximum, delay=150, regen=0.4):
        """delay: frames without a blow before it recovers | regen: points per frame"""
        self.max = self.value = float(maximum)
        self.delay, self.regen = delay, regen
        self.wait = 0

    def hit(self, amount):
        """Wear the stance down. True when it breaks."""
        if amount <= 0 or self.value <= 0:
            return False
        self.value = max(0.0, self.value - amount)
        self.wait  = self.delay
        return self.value == 0

    def reset(self):
        self.value, self.wait = self.max, 0

    def update(self):
        if self.wait > 0:
            self.wait -= 1
        elif self.value < self.max:
            self.value = min(self.max, self.value + self.regen)
