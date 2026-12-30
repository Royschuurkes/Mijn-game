# art_render.py - Generates all pixel art. Run:  python art_render.py
# Only part of it (faster):  python art_render.py wolf   (or: player, archer, swordsman, warden, world)
#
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

# ---------------------------------------------------------------- humans
def rotate(x, y, a): return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

def human(step=None, breath=0., lean=0., hand=None, twist=0., fall=0., bow=None, kind="swordsman"):
    """step: walk phase 0..1 | hand: sword angle in degrees | fall: 0..1 dying | bow: draw 0..1"""
    color, eye = {"archer": ("bandit", "eye_red"),
                  "swordsman": ("red", "eye_red"), "warden": ("steel", "eye_red")}[kind]
    b = 1.22 if kind == "warden" else 1.0
    z0 = breath
    q = []
    if step is not None: z0 += abs(math.sin(step * 2 * math.pi)) * 1.3
    for s in (-1, 1):
        stride = math.sin(step * 2 * math.pi) * s if step is not None else 0
        lift = max(0, math.cos(step * 2 * math.pi) * s) * 2.2 if step is not None else 0
        q.append(cone((0, s * 2.6, 9), (stride * 5.5, s * 2.8, 1.6 + lift), 2.2, 2.0, "leather"))
        q.append(ball((stride * 5.5 + 1.2, s * 2.8, 1.4 + lift), (2.8, 1.9, 1.6), "leather"))
    top = lean * 6
    sway = math.sin(step * 4 * math.pi) * .8 if step is not None else breath * .5
    q.append(cone((top * .7, 0, 19 + z0), (-1.2 - lean * 5 - sway, 0, 7), 4 * b, 6.4 * b, color))
    def pt(x, y, z):
        x, y = rotate(x, y, twist); return (x + top, y, z + z0)
    q.append(cone(pt(0, -4.4 * b, 19.5), pt(0, 4.4 * b, 19.5), 3.1 * b, 3.1 * b, color))
    if kind == "archer":
        q.append(cone(pt(-5.5, -3, 13), pt(-6, 3.5, 24), 1.8, 2, "leather"))      # quiver
    k = 1.0 if kind != "warden" else .95
    if kind == "warden":                     # helmet with crest
        q += [ball(pt(0, 0, 27), (5.2, 4.9, 5.6), "steel"), ball(pt(2.9, 0, 26.6), (2.9, 3.6, 1.4), "void"),
              cone(pt(3, 0, 32.5), pt(-5.5, 0, 29.5), 1.1, 1.5, "scarf")]
        for s in (-1, 1): q.append(ball(pt(0, s * 7.4, 21.4), (3.8, 3.4, 3.1), "steel"))
        q.append(cone(pt(4.4, 0, 18), pt(4.6, 0, 9), 2.4, 3.2, "red"))
    else:                                     # hood with a dark face
        q += [ball(pt(-.4, 0, 26), (5.6 * k, 5.4 * k, 5.7), color), cone(pt(-3, 0, 28.6), pt(-8.2, 0, 27.4), 3.3, .9, color),
              ball(pt(2.6, 0, 25.4), (3.6, 3.9, 4), "void")]
    ox = 5.6 if kind == "warden" else 5.7
    for s in (-1, 1): q.append(ball(pt(ox, s * 1.75, 26), .95, eye))
    # arms
    if bow is not None:
        hl = (9.5, -1.5, 19); hr = (7 - bow * 6, 2.6, 19.5)
    elif hand is not None:
        a = math.radians(hand)
        hr = (math.cos(a) * 9.5, math.sin(a) * 9.5, 16); hl = (2.5, -7.5, 14)
    else:
        z = math.sin(step * 2 * math.pi) * 3 if step is not None else 0
        hr = (3.4 - z * .6, 7.2 * b, 13); hl = (1 + z, -7 * b, 13)
    for s, h in ((1, hr), (-1, hl)):
        shoulder = pt(0, s * 5.6 * b, 19.4)
        hp = pt(*h) if hand is None else (h[0] + top, h[1], h[2] + z0)
        q += [cone(shoulder, hp, 2.3 * b, 1.9 * b, color), ball(hp, 1.8 * b, "leather")]
    if bow is not None or kind == "archer":
        bx, by, bz = (9.5, -1.5, 19) if bow is not None else (2, -7.4, 13)
        pts = [pt(bx + 2.2 - 3.6 * (i / 4) ** 2, by, bz + i * 2.2) for i in range(-4, 5)]
        q += [cone(pts[i], pts[i + 1], .85, .85, "wood") for i in range(8)]
    if fall:                                   # fall backwards
        a = fall * math.radians(84); c, s_ = math.cos(a), math.sin(a)
        def tip(v): return np.array([v[0] * c - v[2] * s_ + fall * 9, v[1], max(1.4, v[0] * s_ + v[2] * c)])
        q = [("k", tip(e[1]), tip(e[2]), *e[3:]) if e[0] == "k" else ("b", tip(e[1]), e[2], e[3]) for e in q]
    return q

# ---------------------------------------------------------------- wolf
def wolf(phase=None, pose="run", breath=0.):
    q = []
    if pose == "sleep":
        q += [cone((-5, 1, 4), (4, -1, 4 + breath), 4.6, 5 + breath * .4, "fur"), cone((4, 0, 5), (7, 5, 3.6), 4, 3.4, "mane"),
              cone((7.5, 6, 3.4), (2.5, 9, 2.2), 2.9, 1.5, "fur"), cone((-8, 0, 3), (-3, 8, 2), 2.4, 1.3, "mane")]
        for s in (0, 1): q.append(cone((8.6 - s * 3, 4.8 + s * .8, 5.4), (9.6 - s * 3, 4.4 + s, 8.2), 1.4, .5, "mane"))
        return q
    low, stretch, head = {"run": (0, 0, 0), "crouch": (-2.6, -1.5, -3), "leap": (3, 4, 0)}[pose]
    hop = abs(math.sin(phase * 2 * math.pi)) * 1.2 if phase is not None else 0
    z = 10 + low + hop
    q += [cone((-8 - stretch * .5, 0, z + (1.8 if pose == "crouch" else 0)), (4 + stretch * .5, 0, z + .8), 3.9, 5, "fur"),
          cone((1.5, 0, z + 2.6), (8.5 + stretch, 0, z + 4 + head), 4.9, 4, "mane"),
          ball((11 + stretch, 0, z + 4.6 + head), (3.9, 3.7, 3.4), "fur"),
          cone((12.5 + stretch, 0, z + 3.9 + head), (17.4 + stretch, 0, z + 2.8 + head), 2.3, 1.4, "fur"),
          ball((18.6 + stretch, 0, z + 3.3 + head), .95, "void")]
    st = math.sin(phase * 2 * math.pi) * 2 if phase is not None else 0
    q += [cone((-10 - stretch, 0, z + 1), (-16 - stretch, st, z + (3 if pose != "leap" else 1)), 1.9, 2.5, "mane"),
          cone((-16 - stretch, st, z + 3), (-20 - stretch, st * 1.6, z + 2), 2.4, .7, "mane")]
    for s in (-1, 1):
        q += [cone((9.4 + stretch, s * 2.4, z + 7 + head), (8.6 + stretch, s * 3, z + 11 + head), 1.6, .5, "mane"),
              ball((14 + stretch, s * 1.9, z + 5.9 + head), .95, "eye_wolf")]
        for v, (hx, f0) in enumerate(((4, 0), (-7, .5))):
            if pose == "leap": vx = 9 if v == 0 else -8; vz = z - 4
            else:
                f = (phase or 0) * 2 * math.pi + (0 if (s > 0) == (v == 0) else math.pi)
                vx = math.sin(f) * 4.6 if phase is not None else 0
                vz = 1.2 + (max(0, math.cos(f)) * 2.4 if phase is not None else 0)
            q += [cone((hx, s * 3.2, z - 1), (hx + vx, s * 3.4, vz), 2.3, 1.4, "fur")]
    return q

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
def human_anims(s):
    return {"idle": [dict(breath=a) for a in (0, .4, .8, .4)], "walk": [dict(step=i / 8, lean=.25) for i in range(8)],
            "swing": [dict(hand=h, twist=math.radians(h) * .3, lean=.35, kind=s) for h in SWING_ANGLES], "hurt": [dict(lean=-.6, breath=-.6)]}
def frames():
    out = {}
    bow = human_anims("archer"); del bow["swing"]; bow["aim"] = [dict(bow=v) for v in (0, .5, 1)]
    for name, anims in (("archer", bow), ("swordsman", human_anims("swordsman")), ("warden", human_anims("warden"))):
        out[name] = {a: [human(**{**f, "kind": name}) for f in fs] for a, fs in anims.items()}
    out["wolf"] = {"walk": [wolf(i / 6) for i in range(6)], "idle": [wolf(None, breath=0)], "crouch": [wolf(None, "crouch")],
                   "leap": [wolf(None, "leap")], "sleep": [wolf(None, "sleep", a) for a in (0, .5, 1, .5)]}
    return out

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
        name, fs = rest                        # one row per direction, one column per frame
        img = np.concatenate([np.concatenate([render(q, d * 2 * math.pi / DIRS) for q in fs], 1) for d in range(DIRS)], 0)
    Image.fromarray(img).save(os.path.join(OUT, name + ".png"))

def main():
    os.makedirs(OUT, exist_ok=True)
    tasks = [("anim", f"{n}_{a}", fs) for n, anims in frames().items() for a, fs in anims.items()]
    import character
    tasks += [("player", f"player_{l}_{a}") for l in character.LAYERS for a in character.ANIMS]
    if len(sys.argv) > 1: tasks = [t for t in tasks if any(a in str(t[1]) for a in sys.argv[1:])]   # e.g. art_render.py wolf
    tasks.sort(key=lambda t: t[0] == "player")   # biggest jobs first
    if len(sys.argv) < 2 or "world" in sys.argv:
        tasks += [("tree", m, v) for m in (1, 2) for v in range(4)] + [("ground",)]
    with Pool(max(1, (os.cpu_count() or 2) * 5 // 8)) as pool:   # leave cores free for other work
        pool.map(build, tasks, chunksize=1)
    print("done:", len(tasks), "files in", OUT)

if __name__ == "__main__":
    main()
