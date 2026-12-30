# art_render.py - Generates all pixel art. Run:  python art_render.py
# Only part of it (faster):  python art_render.py wolf   (or: bear, archer, swordsman, warden, player, world)
#
# Shapes live in character.py (player) and enemy_art.py (enemies); trees and ground are here.
# Idea: every creature is a simple 3D puppet made of balls and cones. We "photograph"
# it from 16 directions at low resolution, with few colours and a dark outline.
# That gives pixel art that always matches the 360-degree controls.
import math, os, random, sys
from multiprocessing import Pool
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # one core per process
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT  = os.path.join(HERE, "sprites")
DIRS = 16                      # number of facing directions
GROUND = 46 / 72               # height of the ground line in a frame
PITCH = math.radians(48)       # camera angle
SP, CP = math.sin(PITCH), math.cos(PITCH)
OUTLINE = (14, 12, 24)

# Colours: from shadow to light
MAT = {
    "cloak":  [(24, 30, 62), (36, 52, 98), (54, 84, 142), (92, 132, 190)],
    "scarf":   [(84, 24, 30), (128, 38, 38), (176, 62, 48), (214, 98, 66)],
    "leather":    [(38, 24, 24), (64, 42, 34), (98, 66, 46), (138, 98, 64)],
    "skin":    [(96, 58, 52), (146, 94, 76), (196, 140, 108), (228, 180, 140)],
    "hair":    [(40, 24, 22), (66, 40, 30), (98, 62, 42), (134, 90, 58)],
    "pupil":   [(30, 20, 26)] * 4,
    "shirt":    [(70, 62, 62), (112, 100, 88), (158, 144, 118), (200, 188, 156)],
    "trousers":   [(30, 32, 44), (48, 52, 64), (70, 76, 84), (98, 104, 108)],
    "shadow": [(18, 14, 34), (34, 26, 58), (56, 42, 88), (88, 68, 124)],
    "gold":    [(92, 56, 34), (146, 98, 44), (204, 156, 70), (244, 214, 124)],
    "void":  [(10, 8, 18)] * 4,
    "eye":     [(190, 236, 255)] * 4,
    "eye_wolf":   [(255, 196, 70)] * 4,
    "eye_red":   [(255, 104, 70)] * 4,
    "fur":   [(34, 34, 52), (56, 58, 80), (88, 90, 112), (136, 138, 154)],
    "mane":   [(22, 22, 38), (36, 38, 58), (56, 60, 84), (88, 92, 116)],
    "bandit": [(42, 22, 54), (72, 36, 82), (110, 56, 112), (152, 88, 144)],
    "red":    [(58, 20, 28), (96, 32, 36), (142, 50, 46), (184, 82, 62)],
    "steel":   [(40, 44, 60), (72, 80, 98), (118, 128, 146), (184, 194, 206)],
    "wood":    [(52, 32, 26), (86, 56, 38), (128, 88, 54), (170, 124, 76)],
}

# ---------------------------------------------------------------- renderer
def cone(a, b, ra, rb, m): return ("k", np.array(a, float), np.array(b, float), ra, rb, m)
def ball(c, r, m):
    r = (r, r, r) if np.isscalar(r) else r
    return ("b", np.array(c, float), np.array(r, float), m)

def distance(p, q):
    if q[0] == "k":
        _, a, b, ra, rb, _ = q
        ab = b - a
        t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-6), 0, 1)
        return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
    _, c, r, _ = q
    return (np.linalg.norm((p - c) / r, axis=1) - 1) * r.min()

def render_layer(prims, angle, W=72, H=72, ground=46, noise=0.0):
    """Colour and depth without outline. Layers with the same pose can be stacked by depth.
    Every shape is rendered on just its own pixels; the closest one wins."""
    ca, sa = math.cos(angle), math.sin(angle)
    R = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])   # world -> local via @R
    view = np.array([0, -CP, -SP]); d = view @ R
    light = np.array([-.5, .25, .83]); light = light / np.linalg.norm(light) @ R
    grain = np.random.default_rng(3).normal(0, noise, (H, W)) if noise else None
    rgb = np.zeros((H, W, 3), np.uint8); depth = np.full((H, W), 999.)
    for q in prims:
        if q[0] == "k": a, b, rad = R @ q[1], R @ q[2], max(q[3], q[4])
        else: a = b = R @ q[1]; rad = q[2].max()
        m = (a + b) / 2; rad += np.linalg.norm(a - b) / 2 + .5
        mx, my, mt = m[0] + W / 2, m[1] * SP - m[2] * CP + ground, m @ view + 60
        x0, x1 = max(0, int(mx - rad)), min(W, int(mx + rad) + 2); y0, y1 = max(0, int(my - rad)), min(H, int(my + rad) + 2)
        if x0 >= x1 or y0 >= y1: continue
        ys, xs = np.mgrid[y0:y1, x0:x1]; ys, xs = ys.ravel(), xs.ravel()
        in_ = (xs + .5 - mx) ** 2 + (ys + .5 - my) ** 2 < rad ** 2; ys, xs = ys[in_], xs[in_]
        u, v = xs + .5 - W / 2, ys + .5 - ground
        o = np.stack([u, v * SP, -v * CP], 1) @ R - d * 60
        if q[0] == "b":                        # ellipsoid: exact intersection
            p, e = (o - q[1]) / q[2], d / q[2]
            A, B, C = e @ e, p @ e, (p * p).sum(1) - 1; D = B * B - A * C
            ok = D > 0; t = (-B[ok] - np.sqrt(D[ok])) / A
        else:                                  # cone: march towards it
            t = np.full(len(u), mt - rad - .5); ok = np.zeros(len(u), bool); act = np.arange(len(u))
            for _ in range(40):
                if not len(act): break
                s = distance(o[act] + t[act, None] * d, q); t[act] += s * .9
                ok[act[s < .08]] = True; act = act[(s >= .08) & (t[act] < mt + rad)]
            t = t[ok]
        ys, xs, o = ys[ok], xs[ok], o[ok]
        front = t < depth[ys, xs]; ys, xs, t = ys[front], xs[front], t[front]
        if not len(t): continue
        p = o[front] + t[:, None] * d
        n = np.stack([distance(p + e, q) - distance(p - e, q) for e in np.eye(3) * .35], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6
        l = n @ light + np.clip(p[:, 2] / 120, 0, .12)
        if noise: l += grain[ys, xs]
        rgb[ys, xs] = np.array(MAT[q[-1]])[np.digitize(l, [.12, .52, .86])]; depth[ys, xs] = t
    return rgb, depth

def stack_layers(layers):
    """Merge (colour, depth) layers: the closest wins. Works on one frame or a whole batch."""
    rgb, depth = layers[0][0].copy(), layers[0][1].copy()
    for r2, d2 in layers[1:]:
        front = d2 < depth; rgb[front] = r2[front]; depth[front] = d2[front]
    return rgb, depth

def finish(rgb, depth):
    """Draw inner lines and the dark outline."""
    solid = depth < 900; filled = solid.copy(); out = np.zeros((*solid.shape, 4), np.uint8)
    out[solid, :3] = rgb[solid]; out[solid, 3] = 255
    for step in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        neighbor = np.roll(depth, step, (-2, -1)); bv = np.roll(solid, step, (-2, -1)); filled |= bv
        edge = solid & bv & (depth - neighbor > 4.5)
        out[edge, :3] = (out[edge, :3] * .55).astype(np.uint8)
    out[filled & ~solid] = (*OUTLINE, 255)
    return out

def render(prims, angle, *a, **k): return finish(*render_layer(prims, angle, *a, **k))

def rotate(x, y, a): return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

# ---------------------------------------------------------------- trees and ground
def tree(size, var):
    rng = random.Random(size * 100 + var); W = 34 * size + 6; H = 46 * size
    colors = [[(16, 36, 42), (24, 56, 54), (40, 82, 66), (72, 116, 82)], [(20, 34, 34), (34, 58, 42), (58, 86, 52), (98, 122, 70)],
               [(18, 32, 42), (28, 50, 60), (44, 74, 78), (78, 110, 104)], [(48, 26, 30), (86, 44, 36), (130, 72, 44), (174, 112, 62)]]
    MAT["leaf"] = colors[var]; m = size
    q = [cone((0, 0, 0), (0, 0, 20 * m), 3 * m, 2 * m, "wood")]
    for i in range(4): q.append(cone((0, 0, 3 * m), (math.cos(i * 1.6 + .5) * 7 * m, math.sin(i * 1.6 + .5) * 7 * m, 0), 1.7 * m, .7 * m, "wood"))
    for i in range(16):
        a = i * 2.4 + rng.random(); r = (3 + (i % 4) * 2.2) * m; h = (16 + i * 1.05) * m; r *= 1.15 - i / 24
        q.append(ball((math.cos(a) * r, math.sin(a) * r, h), rng.uniform(4.2, 6.2) * m, "leaf"))
    return render(q, rng.random() * 6, W, H, H - 11 * m, noise=.13)

def ground(N=240):
    rng = np.random.default_rng(8)
    def wave(k):                               # seamless repeating noise
        g = rng.random((k, k)); im = Image.fromarray((np.tile(g, (3, 3)) * 255).astype(np.uint8)).resize((3 * N, 3 * N), Image.BICUBIC)
        return np.asarray(im, float)[N:2 * N, N:2 * N] / 255
    h = wave(6) * .5 + wave(16) * .33 + wave(48) * .17 + rng.normal(0, .022, (N, N))
    pal = np.array([(38, 56, 52), (46, 70, 58), (56, 84, 62), (70, 98, 66)], np.uint8)
    im = pal[np.digitize(h, np.quantile(h, [.22, .6, .9]))]
    def put(x, y, c): im[y % N, x % N] = c
    for _ in range(420):                       # grass tufts
        x, y = rng.integers(0, N, 2); c = (92, 122, 76) if rng.random() < .5 else (78, 108, 72)
        for dx, dy in ((0, 0), (0, -1), (-1, -2), (2, 0), (2, -1), (3, -2)): put(x + dx, y + dy, c)
        for dx in range(-1, 4): put(x + dx, y + 1, (32, 48, 48))
    for _ in range(170):                       # fallen leaves
        x, y = rng.integers(0, N, 2); c = [(150, 82, 46), (116, 58, 42), (168, 118, 58)][rng.integers(3)]; put(x, y, c); put(x + 1, y, c)
    for _ in range(26):                        # stones
        x, y = rng.integers(0, N, 2)
        for dy, a, b, c in ((-1, 1, 3, (128, 136, 140)), (0, 0, 4, (96, 104, 114)), (1, 0, 4, (66, 74, 88)), (2, 0, 5, (28, 40, 44))):
            for dx in range(a, b): put(x + dx, y + dy, c)
    for _ in range(12):                        # mushrooms: soft points of light
        x, y = rng.integers(0, N, 2)
        for dx in (0, 1, 2): put(x + dx, y, (140, 220, 208))
        put(x + 1, y - 1, (204, 250, 232)); put(x + 1, y + 1, (120, 130, 128))
    return im

# ---------------------------------------------------------------- sheets
SWING_ANGLES = list(range(-120, 121, 30))             # sword angles relative to facing

def build(task):
    kind, *rest = task
    if kind == "tree":
        m, v = rest; img = tree(m, v); name = f"tree_{m}_{v}"
    elif kind == "ground":
        img = ground(); name = "ground"
    elif kind == "player":
        import character
        character.save_sheet(*rest, OUT); return
    else:
        import enemy_art                       # one row per direction, one column per frame
        who, anim = rest[0].split("_", 1); size = enemy_art.ENEMIES[who][2]; name = rest[0]
        fs = enemy_art.frames(who, anim)
        img = np.concatenate([np.concatenate([render(q, d * math.tau / DIRS, size, size, size * GROUND) for q in fs], 1) for d in range(DIRS)], 0)
    Image.fromarray(img).save(os.path.join(OUT, name + ".png"))

def main():
    os.makedirs(OUT, exist_ok=True)
    import character, enemy_art
    tasks = [("anim", f"{n}_{a}") for n, (_, anims, _) in enemy_art.ENEMIES.items() for a in anims]
    tasks += [("player", f"player_{l}_{a}") for l in character.LAYERS for a in character.ANIMS]
    if len(sys.argv) > 1: tasks = [t for t in tasks if any(a in str(t[1]) for a in sys.argv[1:])]   # e.g. art_render.py wolf
    tasks.sort(key=lambda t: t[0] == "player")   # biggest jobs first
    if len(sys.argv) < 2 or "world" in sys.argv:
        tasks += [("tree", m, v) for m in (1, 2) for v in range(4)] + [("ground",)]
    with Pool(max(1, (os.cpu_count() or 2) * 5 // 8)) as pool:   # leave cores free for other work
        pool.map(build, tasks, chunksize=1)
    print("done:", len(tasks), "files in", OUT)

if __name__ == "__main__":
    import art_render               # share one colour table with character.py and enemy_art.py
    art_render.main()
