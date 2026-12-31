# sound.py - Every sound effect, made from scratch when the game starts. No files needed.
#
# How a fight sounds here:
#   air    swings and dodges are only filtered wind, never a note. Faster weapon = higher and shorter
#   hits   layers: a dull thud plus the material it lands on (flesh, metal, wood)
#   all    several versions of each sound at slightly different pitch, never the same one twice in a row
#
# Tuning: the numbers in each function, or the volume in SOUNDS. In the lab, P plays them one by one.
import math
import random

import numpy as np
import pygame

SAMPLE_RATE = 44100
VARIANTS    = 4
CHANNELS    = 24            # sounds that can play at the same time


# ── Building blocks ──────────────────────────────────────────────────────────
# rng makes the noise, so every variant is different but the same each time the game starts.

def _time(duration):
    return np.arange(int(SAMPLE_RATE * duration)) / SAMPLE_RATE


def _mix(*parts):
    """Add sounds of different lengths. A part can be (start in seconds, sound)."""
    parts = [p if isinstance(p, tuple) else (0.0, p) for p in parts]
    out   = np.zeros(max(int(at * SAMPLE_RATE) + len(s) for at, s in parts))
    for at, s in parts:
        i, fade = int(at * SAMPLE_RATE), min(len(s), 180)
        out[i:i + len(s)] += s * np.concatenate([np.ones(len(s) - fade), np.linspace(1, 0, fade)])
    return out


def _band(x, center, octaves):
    """Keep the frequencies around center, with soft edges this many octaves wide."""
    freqs = np.maximum(np.fft.rfftfreq(len(x), 1 / SAMPLE_RATE), 1.0)
    return np.fft.irfft(np.fft.rfft(x) * np.exp(-0.5 * (np.log2(freqs / center) / octaves) ** 2), len(x))


def _noise(rng, duration, center, octaves):
    x = _band(rng.standard_normal(int(SAMPLE_RATE * duration)), center, octaves)
    return x / (np.abs(x).max() + 1e-9)


def _hump(n, peak):
    """Volume that swells and dies away, loudest at peak (0..1)."""
    t = np.linspace(0, 1, n)
    return np.sin(np.pi * t ** (math.log(0.5) / math.log(peak))) ** 2


def _whoosh(rng, duration, low, high, peak=0.45, octaves=0.55):
    """Air around something fast: the wind rises from low to high and falls back again."""
    n     = int(SAMPLE_RATE * duration)
    hump  = _hump(n, peak)
    pitch = np.log2(low) + (np.log2(high) - np.log2(low)) * hump
    out   = np.zeros(n)
    for center in np.geomspace(low * 0.7, high * 1.6, 9):
        out += _noise(rng, duration, center, 0.35) * np.exp(-0.5 * ((np.log2(center) - pitch) / octaves) ** 2)
    return out * hump


def _flange(x, start, end, amount):
    """Mix with a copy of itself that shifts from start to end milliseconds late: noise gets a steel edge."""
    at = np.arange(len(x)) - np.linspace(start, end, len(x)) * SAMPLE_RATE / 1000
    return x + amount * np.interp(at, np.arange(len(x)), x, left=0)


def _blade(rng, duration, p, low, high, steel):
    """A sharp edge through the air: a gust, a thin hiss on top, and steel that softly sings along."""
    air  = _whoosh(rng, duration, low, high, 0.36) + 0.75 * _whoosh(rng, duration, high * 1.2, high * 3.2, 0.33, 0.4)
    air  = _flange(air, 0.75 / p, 0.22 / p, 0.8)
    ring = _ring(rng, duration * 1.8, 2650 * p, METAL[:5])
    return _mix(air / np.abs(air).max(), steel * ring * np.minimum(1, _time(duration * 1.8)[:len(ring)] / 0.05))


def _rip(rng, duration, high, low):
    """Something is cut: a hard crack that tears down from high to low."""
    t     = _time(duration)
    pitch = np.log2(low) + (np.log2(high) - np.log2(low)) * np.exp(-t * 4 / duration)
    out   = np.zeros(len(t))
    for center in np.geomspace(low * 0.7, high * 1.5, 9):
        out += _noise(rng, duration, center, 0.4)[:len(t)] * np.exp(-0.5 * ((np.log2(center) - pitch) / 0.6) ** 2)
    return out / np.abs(out).max() * np.exp(-t * 4 / duration)


def _squelch(rng, duration, center):
    """Wet and torn, right after the edge."""
    t = _time(duration)
    return _noise(rng, duration, center, 0.6) * (0.55 + 0.45 * np.sin(2 * np.pi * 38 * t + rng.uniform(0, 6))) * np.exp(-t * 4 / duration)


def _thud(duration, start, end, sharp=30):
    """Dull blow: a low tone that drops so quickly that you hear weight, not a note.
    The distortion adds overtones, otherwise small speakers would not play it at all."""
    t     = _time(duration)
    freq  = end + (start - end) * np.exp(-t * sharp)
    return np.tanh(4 * np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-t * 5 / duration)) * np.exp(-t * 2 / duration) * 0.7


def _burst(rng, duration, center, octaves):
    """Short crack of noise."""
    x = _noise(rng, duration, center, octaves)
    return x * np.exp(-_time(duration)[:len(x)] * 5 / duration)


def _crackle(rng, duration, center, grains):
    """Loose little snaps, for something wet or breaking."""
    x = np.zeros(int(SAMPLE_RATE * duration))
    at = (rng.random(grains) ** 1.7 * len(x) * 0.9).astype(int)
    x[at] = rng.uniform(-1, 1, grains)
    x = _band(x, center, 0.7)
    return x / (np.abs(x).max() + 1e-9) * np.exp(-_time(duration)[:len(x)] * 3 / duration)


def _ring(rng, duration, base, partials):
    """Struck material. The partials do not fit together like a chord, so it never sounds like a tune."""
    t, out = _time(duration), 0
    for ratio, loud, decay in partials:
        out = out + loud * np.sin(2 * np.pi * base * ratio * (1 + rng.uniform(-0.012, 0.012)) * t + rng.uniform(0, 6)) \
              * np.exp(-t * 5 / (duration * decay))
    return out

METAL = ((1, 0.5, 0.7), (1.47, 0.6, 1.0), (2.09, 0.5, 0.6), (2.56, 0.45, 0.8), (3.39, 0.35, 0.5), (4.18, 0.3, 0.35), (5.43, 0.2, 0.25))
WOOD  = ((1, 1.0, 1.0), (1.72, 0.7, 0.6), (2.8, 0.45, 0.4), (4.4, 0.25, 0.25))


def _voice(rng, duration, low, formants, peak=0.35):
    """Growling throat: a rough low buzz through a big chest."""
    n      = int(SAMPLE_RATE * duration)
    hump   = _hump(n, peak)
    wobble = _noise(rng, duration, 9, 0.8)
    buzz   = np.tanh(5 * np.sin(2 * np.pi * np.cumsum(low * (0.85 + 0.35 * hump + 0.12 * wobble)) / SAMPLE_RATE))
    buzz   = buzz + 0.8 * _noise(rng, duration, formants[1], 1.0)
    rough  = 0.6 + 0.4 * np.sin(2 * np.pi * np.cumsum(27 + 6 * wobble) / SAMPLE_RATE)
    return sum(_band(buzz, f, 0.35) / (i + 1) for i, f in enumerate(formants)) * hump * rough


def _lift(x):
    """Less of the deepest bass, so the material stays audible, also on a laptop."""
    pad   = SAMPLE_RATE // 12               # the filter wraps around: what comes before the start
    x     = np.pad(x, (0, pad))             # ends up at the back, where it would be a tick
    freqs = np.maximum(np.fft.rfftfreq(len(x), 1 / SAMPLE_RATE), 1.0)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (170 / freqs) ** 2), len(x))[:-pad // 2]


def _tones(freqs, length, pause, volume):
    parts = []
    for i, freq in enumerate(freqs):
        t = _time(length)
        parts.append((i * (length + pause), np.sin(2 * np.pi * freq * t) * (1 - t / length) * volume))
    return _mix(*parts)


def _forest(x, amount):
    """A short echo between the trees."""
    rng  = np.random.default_rng(1)
    t    = _time(0.4)
    room = _band(rng.standard_normal(len(t)), 900, 1.2) * np.exp(-t * 13)
    size = len(x) + len(room)
    wet  = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(room, size), size)
    dry  = np.pad(x, (0, len(room)))
    return dry + wet / (np.abs(wet).max() + 1e-9) * np.abs(x).max() * amount


# ── The sounds. p = pitch of this variant, around 1.0 ────────────────────────

def _swing(rng, p):         return _blade(rng, 0.24 / p, p, 420 * p, 1700 * p, 0.07)
def _thrust(rng, p):        return _blade(rng, 0.19 / p, p, 600 * p, 2600 * p, 0.10)
def _stab(rng, p):          return _blade(rng, 0.12 / p, p, 900 * p, 3000 * p, 0.04)
def _swing_heavy(rng, p):
    return _mix(_whoosh(rng, 0.40 / p, 130 * p, 620 * p, 0.32), 0.5 * _whoosh(rng, 0.40 / p, 60 * p, 170 * p, 0.38))

def _dodge(rng, p):         # cloth and a scuff over the grass
    return _mix(0.8 * _whoosh(rng, 0.24 / p, 260 * p, 900 * p, 0.35), (0.10, 0.35 * _burst(rng, 0.10, 2600 * p, 0.8)))

def _inhale(rng, p):        return _whoosh(rng, 0.34 / p, 420 * p, 1150 * p, 0.72, 0.4)

def _hit_blade(rng, p):     # a cut: the edge first, then the weight behind it, then what it did
    return _mix(_rip(rng, 0.13, 6200 * p, 900 * p), 0.8 * _thud(0.15, 200 * p, 70 * p), (0.018, 0.7 * _squelch(rng, 0.17, 850 * p)),
                (0.03, 0.35 * _crackle(rng, 0.12, 2300, 18)), 0.05 * _ring(rng, 0.3, 2400 * p, METAL[:4]))

def _hit_stab(rng, p):      # shorter and deeper inside
    return _mix(0.9 * _rip(rng, 0.06, 4600 * p, 1300 * p), 0.8 * _thud(0.10, 260 * p, 90 * p), (0.012, 0.9 * _squelch(rng, 0.13, 620 * p)),
                (0.02, 0.3 * _crackle(rng, 0.09, 1900, 14)))

def _hit_heavy(rng, p):
    return _mix(_thud(0.30, 170 * p, 48 * p, 22), 1.2 * _burst(rng, 0.15, 480 * p, 1.0), 0.6 * _burst(rng, 0.04, 2100 * p, 0.8),
                (0.015, 0.6 * _crackle(rng, 0.2, 1300, 30)))

def _slam(rng, p):          # a heavy weapon lands in the earth
    return _mix(_thud(0.34, 130 * p, 42 * p, 24), 1.0 * _burst(rng, 0.16, 260 * p, 1.0), (0.04, 0.3 * _crackle(rng, 0.3, 1100, 40)))

def _quake(rng, p):
    return _mix(1.4 * _thud(0.8, 110 * p, 28 * p, 14), 0.9 * _burst(rng, 0.45, 160 * p, 1.1), (0.05, 0.4 * _crackle(rng, 0.6, 800, 90)))

def _armor_clank(rng, p):
    return _mix(0.6 * _ring(rng, 0.20, 610 * p, METAL), 0.7 * _burst(rng, 0.02, 4200, 0.9), 0.7 * _thud(0.08, 260 * p, 120 * p))

def _block_metal(rng, p):
    return _mix(0.5 * _ring(rng, 0.26, 480 * p, METAL), 0.8 * _burst(rng, 0.03, 3000, 1.0), 0.9 * _thud(0.13, 210 * p, 80 * p))

def _block_wood(rng, p):
    return _mix(0.8 * _ring(rng, 0.13, 175 * p, WOOD), 0.7 * _burst(rng, 0.05, 900 * p, 0.9), 0.9 * _thud(0.15, 190 * p, 70 * p))

def _parry(rng, p):         # the best sound in the game: steel that sings, on top of a real blow
    return _mix(0.55 * _ring(rng, 0.75, 930 * p, METAL), 0.3 * _ring(rng, 0.75, 938 * p, METAL), _burst(rng, 0.025, 5000, 1.0),
                1.1 * _thud(0.16, 240 * p, 70 * p))

def _stance_break(rng, p):
    return _mix(1.3 * _thud(0.55, 170 * p, 34 * p, 16), 0.8 * _burst(rng, 0.18, 500, 1.1), 0.5 * _burst(rng, 0.05, 2800, 0.9),
                (0.02, 0.8 * _crackle(rng, 0.35, 1900, 45)))

def _player_hit(rng, p):    # muffled: this one is inside your own head
    return _mix(1.2 * _thud(0.26, 160 * p, 48 * p, 24), 0.8 * _burst(rng, 0.12, 380 * p, 0.8), (0.03, 0.25 * _voice(rng, 0.22, 120 * p, (520, 900))))

def _enemy_death(rng, p):   # last breath, then the body falls
    return _mix(0.7 * _burst(rng, 0.20, 520 * p, 0.7), (0.20, _thud(0.24, 120 * p, 44 * p, 24)), (0.20, 0.6 * _burst(rng, 0.14, 330, 1.0)),
                (0.23, 0.25 * _crackle(rng, 0.2, 2200, 26)))

def _boss_death(rng, p):
    return _mix(1.6 * _voice(rng, 1.3, 58, (210, 430, 820), 0.3), (0.95, 1.3 * _thud(0.7, 100, 28, 14)), (0.95, 0.8 * _burst(rng, 0.4, 180, 1.1)))

def _roar(rng, p):          return _mix(1.8 * _voice(rng, 1.0, 70 * p, (260, 560, 1050), 0.3), 0.7 * _thud(0.6, 90, 32, 14))
def _growl(rng, p):         return _voice(rng, 0.42, 92 * p, (340, 760, 1300), 0.4)

def _string(rng, p, low, long):     # a string that snaps forward: a pluck without a clear note, and wood that knocks along
    t = _time(long)
    pluck = np.tanh(3 * np.sin(2 * np.pi * np.cumsum(low * p * (1 + 0.9 * np.exp(-t * 60))) / SAMPLE_RATE)) * np.exp(-t * 9 / long)
    return _mix(0.6 * pluck, 0.7 * _burst(rng, 0.03, 1900 * p, 0.9), 0.5 * _ring(rng, 0.07, 240 * p, WOOD))

def _bow_shot(rng, p):      return _mix(_string(rng, p, 150, 0.14), (0.01, 0.8 * _whoosh(rng, 0.20 / p, 900 * p, 3600 * p, 0.2, 0.5)))
def _bow_heavy(rng, p):
    return _mix(1.2 * _string(rng, p, 92, 0.22), (0.01, _whoosh(rng, 0.30 / p, 600 * p, 3000 * p, 0.2, 0.5)), 0.6 * _thud(0.14, 150 * p, 60 * p))

def _bow_draw(rng, p):      # wood and string that creak under the tension
    x = np.zeros(int(SAMPLE_RATE * 0.55))
    at = np.cumsum(rng.uniform(0.012, 0.03, 40) * np.linspace(1.4, 0.7, 40)); at = at[at < 0.5]
    for i, s in enumerate(at):
        x[int(s * SAMPLE_RATE)] = rng.uniform(0.5, 1) * (0.4 + 0.6 * i / len(at))
    return _mix(_band(x, 620 * p, 0.5) * 60, _band(x, 1500 * p, 0.35) * 30, 0.12 * _whoosh(rng, 0.5, 400, 900, 0.7))

def _crossbow(rng, p):      # iron limbs: a hard clack with a lot behind it
    return _mix(_thud(0.18, 210 * p, 62 * p, 34), 0.9 * _burst(rng, 0.035, 2600 * p, 0.9), 0.35 * _ring(rng, 0.14, 720 * p, METAL),
                0.7 * _string(rng, p, 110, 0.12), (0.01, 0.7 * _whoosh(rng, 0.22 / p, 700 * p, 3200 * p, 0.2, 0.5)))
def _crossbow_scatter(rng, p):
    return _mix(1.3 * _crossbow(rng, p), (0.018, 0.8 * _crossbow(rng, p * 1.08)), (0.035, 0.7 * _crossbow(rng, p * 0.93)), 0.9 * _burst(rng, 0.2, 420 * p, 1.0))
def _crossbow_load(rng, p):
    return _mix(0.5 * _burst(rng, 0.03, 2200 * p, 0.8), (0.05, _ring(rng, 0.09, 860 * p, METAL)), (0.05, 0.9 * _thud(0.06, 280 * p, 140 * p)), (0.05, 0.6 * _burst(rng, 0.02, 3400, 0.8)))

def _arrow_hit(rng, p):     return _mix(0.8 * _burst(rng, 0.03, 2500 * p, 0.8), _thud(0.10, 240 * p, 95 * p), (0.008, 0.7 * _squelch(rng, 0.12, 700 * p)))
def _arrow_wood(rng, p):    return _mix(_ring(rng, 0.12, 210 * p, WOOD), 0.7 * _burst(rng, 0.03, 1700 * p, 0.9), (0.02, 0.25 * _ring(rng, 0.16, 460 * p, WOOD)))

def _breath(rng, p, duration, low, high, peak):     # magic is air that is torn, with a hollow ring inside. No tune
    air  = _flange(_whoosh(rng, duration, low, high, peak, 0.5), 2.4 / p, 0.4 / p, 0.9)
    hum  = _ring(rng, duration, 190 * p, ((1, 1, 1), (1.52, 0.7, 0.9), (2.34, 0.4, 0.7))) * _hump(int(SAMPLE_RATE * duration), peak)
    return _mix(air / np.abs(air).max(), 0.22 * hum)
def _cast(rng, p):          return _mix(_breath(rng, p, 0.24 / p, 500 * p, 2600 * p, 0.2), 0.35 * _burst(rng, 0.04, 3200 * p, 0.7))
def _cast_big(rng, p):      return _mix(_breath(rng, p * 0.8, 0.42 / p, 320 * p, 2400 * p, 0.2), 0.7 * _thud(0.2, 170 * p, 60 * p))
def _gust(rng, p):          return _mix(1.2 * _whoosh(rng, 0.42 / p, 160 * p, 900 * p, 0.25), 0.5 * _breath(rng, p * 0.7, 0.35, 260, 1200, 0.25), 0.8 * _thud(0.2, 120 * p, 48 * p))
def _spark_hit(rng, p):     return _mix(_rip(rng, 0.08, 5200 * p, 1200 * p), 0.7 * _thud(0.10, 230 * p, 85 * p), (0.01, 0.4 * _crackle(rng, 0.12, 3600, 22)))
def _spark_burst(rng, p):
    return _mix(1.1 * _rip(rng, 0.16, 6400 * p, 700 * p), _thud(0.26, 190 * p, 52 * p), (0.02, 0.6 * _crackle(rng, 0.25, 3400, 50)), 0.12 * _ring(rng, 0.4, 780 * p, METAL[:4]))
def _witchfire(rng, p):     # fire that takes a breath
    return _mix(1.1 * _whoosh(rng, 0.45 / p, 110 * p, 760 * p, 0.3), 0.4 * _breath(rng, p * 0.6, 0.4, 240, 1100, 0.3), (0.03, 0.3 * _crackle(rng, 0.35, 1500, 40)))
def _witchfire_burst(rng, p):
    return _mix(1.3 * _thud(0.42, 140 * p, 38 * p, 20), _burst(rng, 0.28, 380 * p, 1.1), 0.7 * _whoosh(rng, 0.5, 180 * p, 900 * p, 0.12), (0.04, 0.5 * _crackle(rng, 0.45, 1700, 70)))

def _glint(rng, p):         # thin steel, just enough to warn you
    ring = _ring(rng, 0.26, 2150 * p, METAL[:4])
    return ring * np.minimum(1, _time(0.26) / 0.006)

def _denied(rng, p):        return _mix(_ring(rng, 0.09, 105 * p, WOOD), 0.4 * _burst(rng, 0.03, 500, 0.8))
def _fountain(rng, p):      return _tones((800, 1000, 1200, 900, 1100), 0.06, 0.04, 0.4)
def _level_up(rng, p):      return _tones((400, 500, 600, 800), 0.10, 0.02, 0.5)


SOUNDS = {                  # name: (function, volume, echo, variants)
    "stab":         (_stab,         0.34, 0.00, VARIANTS),
    "swing":        (_swing,        0.50, 0.03, VARIANTS),
    "thrust":       (_thrust,       0.55, 0.04, VARIANTS),
    "swing_heavy":  (_swing_heavy,  0.70, 0.06, VARIANTS),
    "dodge":        (_dodge,        0.38, 0.00, VARIANTS),
    "inhale":       (_inhale,       0.20, 0.00, VARIANTS),
    "hit_stab":     (_hit_stab,     0.70, 0.05, VARIANTS),
    "hit_blade":    (_hit_blade,    0.85, 0.07, VARIANTS),
    "hit_heavy":    (_hit_heavy,    0.95, 0.12, VARIANTS),
    "slam":         (_slam,         0.70, 0.12, VARIANTS),
    "quake":        (_quake,        1.00, 0.18, 2),
    "bow_draw":     (_bow_draw,     0.26, 0.00, 2),
    "bow_shot":     (_bow_shot,     0.45, 0.04, VARIANTS),
    "bow_heavy":    (_bow_heavy,    0.65, 0.08, 3),
    "crossbow":     (_crossbow,     0.75, 0.10, 3),
    "crossbow_scatter": (_crossbow_scatter, 0.90, 0.16, 2),
    "crossbow_load": (_crossbow_load, 0.50, 0.00, 3),
    "arrow_hit":    (_arrow_hit,    0.62, 0.04, VARIANTS),
    "arrow_wood":   (_arrow_wood,   0.45, 0.08, 3),
    "cast":         (_cast,         0.36, 0.05, VARIANTS),
    "cast_big":     (_cast_big,     0.60, 0.10, 3),
    "gust":         (_gust,         0.70, 0.10, 3),
    "spark_hit":    (_spark_hit,    0.50, 0.05, VARIANTS),
    "spark_burst":  (_spark_burst,  0.85, 0.14, 3),
    "witchfire":    (_witchfire,    0.60, 0.08, 3),
    "witchfire_burst": (_witchfire_burst, 0.85, 0.14, 3),
    "armor_clank":  (_armor_clank,  0.55, 0.12, VARIANTS),
    "block_metal":  (_block_metal,  0.70, 0.12, VARIANTS),
    "block_wood":   (_block_wood,   0.75, 0.08, VARIANTS),
    "parry":        (_parry,        0.90, 0.20, VARIANTS),
    "stance_break": (_stance_break, 0.95, 0.20, 2),
    "player_hit":   (_player_hit,   0.90, 0.00, VARIANTS),
    "enemy_death":  (_enemy_death,  0.65, 0.10, VARIANTS),
    "boss_death":   (_boss_death,   1.00, 0.20, 1),
    "phase2":       (_roar,         1.00, 0.20, 1),
    "growl":        (_growl,        0.65, 0.10, VARIANTS),
    "glint":        (_glint,        0.40, 0.10, 2),
    "denied":       (_denied,       0.45, 0.00, 2),
    "fountain":     (_fountain,     0.45, 0.00, 1),
    "level_up":     (_level_up,     0.60, 0.00, 1),
}


def build(name, variant):
    """The finished sound as numbers between -1 and 1."""
    make, _, echo, variants = SOUNDS[name]
    rng   = np.random.default_rng([variant, *name.encode()])
    pitch = 1.0 if variants == 1 else 0.94 + 0.12 * variant / (variants - 1)
    x     = _lift(make(rng, pitch))
    if echo:
        x = _forest(x, echo)
    x    = np.tanh(1.6 * x / np.abs(x).max())       # round off the peaks: fuller, never harsh
    fade = min(len(x), int(0.008 * SAMPLE_RATE))
    x[-fade:] *= np.linspace(1, 0, fade)
    return x / np.abs(x).max() * 0.95


# ── Sound manager ─────────────────────────────────────────────────────────────

class SoundManager:
    def __init__(self):
        channels = pygame.mixer.get_init()[2]
        pygame.mixer.set_num_channels(CHANNELS)
        self.sounds, self.last = {}, {}
        for name, (_, volume, _, variants) in SOUNDS.items():
            self.sounds[name] = []
            for v in range(variants):
                x = (build(name, v) * 32767).astype(np.int16)
                s = pygame.sndarray.make_sound(np.column_stack([x] * channels) if channels > 1 else x)
                s.set_volume(volume)
                self.sounds[name].append(s)

    def play(self, name):
        """A random version, but not the one you just heard."""
        options = [s for s in self.sounds[name] if s is not self.last.get(name)] or self.sounds[name]
        self.last[name] = random.choice(options)
        self.last[name].play()


# ── Module-level interface ────────────────────────────────────────────────────
_manager = None

def init_sound():
    global _manager
    pygame.mixer.init(SAMPLE_RATE, -16, 2, 512)
    _manager = SoundManager()

def play(name):
    if _manager:
        _manager.play(name)
