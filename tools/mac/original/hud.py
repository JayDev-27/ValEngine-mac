"""The drawings, letters and sounds of the interface (Game.hud), and the pictures of the Collection (icons/<weapon>.icons).

Every drawing is made here from shapes. The guns are pictures of their own models. The letters are not in the file: it says which ones
of the system to open.
"""
import math
import os
import struct

import numpy as np

from . import core as c
from . import guns, skins
from .art import clamp, clouds, step
from .core import Out

AGENT = "Wushu"  # what the game calls the one who has the abilities
SYSTEM = "/System/Library/Fonts/Supplemental/"
FONTS = (("Regular", "Arial.ttf"), ("Medium", "Arial Bold.ttf"), ("Bold", "Arial Black.ttf"), ("Light", "Arial.ttf"), ("Title", "DIN Condensed Bold.ttf"))


# ---- shapes: each is how far every point is from an edge, less than 0 inside
class Sheet:
    """Coordinates from -1 to 1 in the shorter side, and a picture of white with the alpha that is drawn."""

    def __init__(self, w, h=None):
        h = h or w
        self.w, self.h = w, h
        k = min(w, h) / 2
        self.x, self.y = (np.arange(w)[None] + .5 - w / 2) / k * np.ones((h, 1)), (np.arange(h)[:, None] + .5 - h / 2) / k * np.ones((1, w))
        self.px = 1 / k
        self.a = np.zeros((h, w))

    def cover(self, d): return clamp(.5 - d / self.px)

    def put(self, d, strength=1.):
        self.a = np.maximum(self.a, self.cover(d) * strength)
        return self

    def cut(self, d):
        self.a *= 1 - self.cover(d)
        return self

    def disc(self, x, y, r): return np.hypot(self.x - x, self.y - y) - r
    def ring(self, x, y, r, w): return np.abs(np.hypot(self.x - x, self.y - y) - r) - w / 2

    def line(self, x0, y0, x1, y1, w):
        dx, dy = x1 - x0, y1 - y0
        t = np.clip(((self.x - x0) * dx + (self.y - y0) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
        return np.hypot(self.x - x0 - t * dx, self.y - y0 - t * dy) - w / 2

    def box(self, x, y, w, h, r=0.):
        qx, qy = np.abs(self.x - x) - w / 2 + r, np.abs(self.y - y) - h / 2 + r
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

    def shape(self, *points):
        """A polygon of any form."""
        far, inside = np.full(self.x.shape, 9.), np.zeros(self.x.shape, bool)
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            far = np.minimum(far, self.line(ax, ay, bx, by, 0.))
            crosses = (ay > self.y) != (by > self.y)
            with np.errstate(divide="ignore", invalid="ignore"):
                inside ^= crosses & (self.x < (bx - ax) * (self.y - ay) / ((by - ay) or 1e-9) + ax)
        return np.where(inside, -far, far)

    def done(self, color=(1., 1., 1.)): return drawing(np.broadcast_to(np.asarray(color, float), (self.h, self.w, 3)), self.a)


def drawing(color, alpha=None, smaller=True):
    """BGRA with its smaller copies, where what is not seen gives no colour."""
    h, w = color.shape[:2]
    a = np.dstack([color, np.ones((h, w)) if alpha is None else alpha]).astype(np.float32)
    a = clamp(a)
    mips = []
    while True:
        mips.append((a[..., (2, 1, 0, 3)] * 255 + .5).astype(np.uint8).tobytes())
        h, w = a.shape[:2]
        if not smaller or max(h, w) == 1:
            break
        p = a[np.minimum(np.arange(max(1, h // 2) * 2), h - 1)][:, np.minimum(np.arange(max(1, w // 2) * 2), w - 1)]
        k = p[..., 3:]
        sum_ = lambda v: v[0::2, 0::2] + v[1::2, 0::2] + v[0::2, 1::2] + v[1::2, 1::2]
        weight = sum_(k)
        a = np.concatenate([np.where(weight > 1e-4, sum_(p[..., :3] * k) / np.maximum(weight, 1e-4), sum_(p[..., :3]) / 4), weight / 4], 2)
    return (87, color.shape[1], color.shape[0], mips)


# ---- pictures of the guns
def unpack(t):
    """A picture of Materials as an array; of the compressed ones, only what bc1 and bc5 of surfaces.py write."""
    form, _, w, h, mips = t
    d = np.frombuffer(mips[0], np.uint8)
    if form == 87:
        return d.reshape(h, w, 4)[..., (2, 1, 0, 3)] / 255.
    if form != 1:
        return None
    b = d.reshape(-1, 8)
    e = b[:, :4].copy().view("<u2").astype(int)
    full = lambda v: np.stack([(v >> 11) / 31, (v >> 5 & 63) / 63, (v & 31) / 31], -1)
    p0, p1 = full(e[:, 0]), full(e[:, 1])
    four = (e[:, 0] > e[:, 1])[:, None]
    p = np.stack([p0, p1, np.where(four, (2 * p0 + p1) / 3, (p0 + p1) / 2), np.where(four, (p0 + 2 * p1) / 3, 0)], 1)
    bits = b[:, 4:].copy().view("<u4")[:, 0]
    which = np.stack([bits >> 2 * k & 3 for k in range(16)], 1).astype(int)
    out = np.take_along_axis(p, which[..., None], 1)
    out = out.reshape(h // 4, w // 4, 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, 3)
    return np.dstack([out, np.ones((h, w))])


def picture_of(g, wide=1024, tilt=0., knife=False, only=None):
    """(colour, alpha) of a model from its left side, with the front to the left, as light of a studio shows it."""
    mesh = g.mesh
    p, n, uv = np.array(mesh.p), np.array(mesh.n), np.array(mesh.uv)
    if knife:  # lying down, with the point to the left
        p, n = p[:, (2, 1, 0)] * (1, 1, -1), n[:, (2, 1, 0)] * (1, 1, -1)
    drawn = np.unique(np.concatenate([np.array(v) for v in mesh.tris.values()]))
    low, high = p[drawn].min(0), p[drawn].max(0)
    scale = (wide - 24) / max(high[0] - low[0], (high[2] - low[2]) * 1.6)
    tall = int(math.ceil(((high[2] - low[2]) * scale + 24) / 4)) * 4
    sx, sy = wide / 2 - (p[:, 0] - (low[0] + high[0]) / 2) * scale, tall / 2 - (p[:, 2] - (low[2] + high[2]) / 2) * scale
    deep = -p[:, 1]  # seen from -y: with the front to the left, that is its right side mirrored
    if not knife:
        deep = -deep
    far = np.full((tall, wide), -1e9)
    at = {k: np.zeros((tall, wide, m)) for k, m in (("n", 3), ("uv", 2))}
    mat = np.full((tall, wide), -1)
    for m, tris in mesh.tris.items():
        for a, b, d in np.array(tris).reshape(-1, 3):
            xs, ys = sx[[a, b, d]], sy[[a, b, d]]
            x0, x1, y0, y1 = max(0, int(xs.min())), min(wide - 1, int(xs.max()) + 1), max(0, int(ys.min())), min(tall - 1, int(ys.max()) + 1)
            area = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (ys[1] - ys[0])
            if abs(area) < 1e-6 or x1 < x0 or y1 < y0:
                continue
            X, Y = np.arange(x0, x1 + 1)[None] + .5, np.arange(y0, y1 + 1)[:, None] + .5
            u = ((xs[1] - X) * (ys[2] - Y) - (xs[2] - X) * (ys[1] - Y)) / area
            v = ((xs[2] - X) * (ys[0] - Y) - (xs[0] - X) * (ys[2] - Y)) / area
            w = 1 - u - v
            z = u * deep[a] + v * deep[b] + w * deep[d]
            part = (slice(y0, y1 + 1), slice(x0, x1 + 1))
            seen = (u >= 0) & (v >= 0) & (w >= 0) & (z > far[part])
            if not seen.any():
                continue
            far[part][seen] = z[seen]
            mat[part][seen] = m
            for name, of in (("n", n), ("uv", uv)):
                at[name][part][seen] = (u[..., None] * of[a] + v[..., None] * of[b] + w[..., None] * of[d])[seen]
    alpha = mat >= 0
    if only == "shape":
        return None, alpha.astype(float)
    nx, nz = -at["n"][..., 0], at["n"][..., 2]
    ny = np.abs(at["n"][..., 1])
    color = np.zeros((tall, wide, 3))
    textures = {}
    for m in np.unique(mat[alpha]):
        name, _, tex, _, mra, tint, options, *_rest = g.paint.m.list[m]
        shine = _rest[4] if len(_rest) > 4 else -1
        glow, kind = _rest[3], options >> 16 & 15
        here = mat == m

        def of(t, other):
            if t < 0:
                return np.broadcast_to(np.array(other, float), (here.sum(), len(other)))
            if t not in textures:
                textures[t] = unpack(g.paint.m.textures[t])
            a = textures[t]
            h, w = a.shape[:2]
            return a[np.floor(at["uv"][here][:, 1] * h).astype(int) % h, np.floor(at["uv"][here][:, 0] * w).astype(int) % w]
        base = of(tex, (1., 1., 1., 1.))[:, :3] ** 2.2 * np.array(tint)
        q = of(mra, (0., .6, 1.))
        metal, rough = q[:, :1], q[:, 1:2]
        up, out, side = nz[here][:, None], ny[here][:, None], nx[here][:, None]
        if kind == skins.PEARL:
            turn = up * .8 + side * .5 + at["uv"][here][:, :1] * .35 + .15
            rain = .5 + .5 * np.cos(2 * np.pi * (turn + np.array([0., .33, .62])))
            base = base * .4 + rain ** 2 * np.array([.42, .55, .95]) * .55
        sky = .30 + .55 * clamp(up * .5 + .5) + .25 * out
        light = clamp(up * .62 + out * .58 + side * .30)
        shiny = clamp(up * .55 + out * .76 + side * .2) ** (2 + 60 * (1 - rough) ** 2) * (1.4 - rough)
        strip = np.exp(-((up - .55) / (.06 + .4 * rough)) ** 2) * (1 - rough) * .7
        lit = base * (1 - metal * .75) * (sky * .8 + light * 1.5) + (base * metal + .05 * (1 - metal)) * (sky * .5 + (shiny + strip) * 3.2)
        if shine >= 0:
            lit = lit + (of(shine, (0., 0., 0.))[:, :3] ** 2.2) * {2: (1., .32, .06), 4: (.3, .7, 1.), 3: (.6, .9, 1.)}.get(kind, (1., 1., 1.)) * glow * 1.1
        color[here] = lit
    color = clamp((color * (2.51 * color + .03)) / (color * (2.43 * color + .59) + .14)) ** (1 / 2.2)
    return color, alpha.astype(float)


def half(color, alpha):
    """Twice as small, which softens the edges."""
    s = lambda v: v[0::2, 0::2] + v[1::2, 0::2] + v[0::2, 1::2] + v[1::2, 1::2]
    k = s(alpha)
    return (None if color is None else s(color * alpha[..., None]) / np.maximum(k, 1e-4)[..., None]), k / 4


def padded(color, alpha):
    """To sides that four divides."""
    h, w = alpha.shape
    more = ((0, -h % 4), (0, -w % 4))
    return (None if color is None else np.pad(color, (*more, (0, 0)))), np.pad(alpha, more)


def icons_file(name):
    """TRI1: the pictures of a weapon, without a skin and with each."""
    list_ = []
    for which in (None, *skins.COLLECTIONS):
        if which:
            g, _ = skins.dressed(name, which)
            key = f"Original/{name}_{which}"
        else:
            g = guns.Gun(name)
            (guns.knife if name == "Knife" else guns.SHAPES[g.p["kind"]])(g)
            key = ""
        color, alpha = padded(*half(*picture_of(g, 1280, knife=name == "Knife")))
        _, w, h, mips = drawing(color, alpha, smaller=False)
        list_.append((key, w, h, mips[0]))
    return packed(list_)


def packed(list_):
    o, data = Out(b"TRI1"), bytearray()
    o.i(len(list_))
    for key, w, h, raw in list_:
        o.text(key).i(87, w, h)
        o += struct.pack("<q", len(data))
        o.i(len(raw))
        data += raw
    return bytes(o + data)


def gun_shape(name):
    """White on nothing, for the lists of weapons and of the killed."""
    g = guns.Gun(name)
    (guns.knife if name == "Knife" else guns.SHAPES[g.p["kind"]])(g)
    return padded(*half(*picture_of(g, 768, knife=name == "Knife", only="shape")))[1]


# ---- the drawings
def drawings():
    """name: picture"""
    out = {}
    S = Sheet
    grid = lambda w, h: ((np.arange(w)[None] + .5) / w * np.ones((h, 1)), (np.arange(h)[:, None] + .5) / h * np.ones((1, w)))
    white = lambda a, color=(1., 1., 1.): drawing(np.broadcast_to(np.asarray(color, float), (*a.shape, 3)), clamp(a))

    x, y = grid(64, 256)
    out["hit_side"] = white((1 - x) ** 2.2 * np.sin(np.pi * y) ** .5)
    x, y = grid(256, 64)
    out["hit_bottom"] = white(y ** 2.2 * np.sin(np.pi * x) ** .6)
    s = S(384, 96)
    arc = np.hypot(s.x, s.y - 7.) - 6.6
    s.put(np.maximum(np.abs(arc) - .17, np.abs(s.x) - 2.7 + .5 * np.abs(s.y)))
    s.a *= clamp(1.25 - (np.abs(s.x) / 3) ** 2)
    out["damage"] = s.done()
    s = S(320, 64)
    s.put(s.shape((-1.1, .5), (0., -.75), (1.1, .5), (0., .08)))
    for side in (-1, 1):
        s.put(s.shape((side * 1.5, .55), (side * 1.15, -.1), (side * 3.9, .55)), .7)
    out["threat"] = s.done()
    x, y = grid(256, 80)
    out["backing"] = white(x ** 1.4 * .75, (0., 0., 0.))
    x, y = grid(256, 96)
    out["low"] = white(np.exp(-((x - .5) / .28) ** 2) * y ** 1.3)
    s = S(412, 112)
    s.put(np.abs(s.y - .93) - .018, .5)
    s.a *= clamp((s.x + 3.7) / 5)
    s.put(s.shape((3.25, .93), (3.45, .70), (3.65, .93), (3.45, 1.16)))
    out["outline"] = s.done()
    s = S(56, 160)
    s.put(s.line(.55, -2.6, .55, 2.6, .05), .5).put(s.shape((.30, 0.), (.55, -.35), (.80, 0.), (.55, .35)))
    s.put(s.line(-.1, -.35, -.1, .35, .06), .6)
    out["ornament"] = s.done()
    s = S(64)
    for q in (-.5, 0., .5):
        s.put(s.box(q, .25, .28, .95, .05)).put(s.disc(q, -.3, .14)).put(s.shape((q - .14, -.25), (q - .11, -.55), (q, -.85), (q + .11, -.55), (q + .14, -.25)))
        s.cut(np.abs(s.y - .5) - .04)
    out["ammo"] = s.done()
    shield = lambda s, k: s.shape((-.78 * k, -.72 * k), (0., -.95 * k), (.78 * k, -.72 * k), (.72 * k, .18 * k), (0., .96 * k), (-.72 * k, .18 * k))
    s = S(128)
    whole, inner = s.cover(shield(s, 1.)), s.cover(shield(s, .80))
    out["shield"] = drawing(np.dstack([clamp(whole - inner), whole * 0, s.cover(shield(s, .68))]))
    s = S(64)
    s.put(shield(s, .92)).cut(np.maximum(shield(s, .70), -shield(s, .58)))
    out["armor"] = s.done()
    s = S(256)
    s.put(np.abs(s.y + .93) - .012, .6)
    s.a *= clamp(1 - np.abs(s.x))
    s.put(s.shape((-.10, -.93), (0., -.99), (.10, -.93), (0., -.87)))
    out["top_line"] = s.done()
    x, y = grid(176, 80)
    out["top_score"] = white(.25 + .75 * x)
    s = S(64, 80)
    s.put(s.shape((-1.1, -1.3), (1.1, -1.3), (.25, 1.3), (-1.1, 1.3)))
    out["top_end"] = s.done()
    s = S(64, 128)
    s.put(s.shape((-1., -2.1), (1.1, -2.1), (1.1, 1.8), (-.35, 1.8), (-1., 1.2)))
    out["top_clock"] = s.done()
    out["top_life"] = white(np.ones((16, 64)))
    s = S(64)
    for q in (-.38, 0., .38):  # forward
        s.put(np.maximum(np.abs(s.y + .9 * np.abs(s.x) - q - .25) - .10, np.abs(s.x) - .62))
    out["attackers"] = s.done()
    s = S(64)
    s.put(np.maximum(shield(s, .9), -shield(s, .66))).put(s.line(0, -.42, 0, .42, .15)).put(s.line(-.36, -.08, .36, -.08, .15))
    out["defenders"] = s.done()
    s = S(16, 72)
    s.put(s.shape((-1., -4.5), (1., 0.), (-1., 4.5)))
    out["feed_point"] = s.done()
    s = S(64)
    s.put(s.shape((-.9, 0.), (-.2, -.7), (.05, -.7), (-.6, 0.), (.05, .7), (-.2, .7)))
    out["feed_me"] = s.done()
    s = S(64)
    s.put(np.hypot(s.x / .55, (s.y + .12) / .66) * .6 - .6).put(s.box(0, .55, .62, .55, .15))
    s.cut(s.ring(0, -.15, .30, .10)).cut(s.line(-.5, -.15, .5, -.15, .08)).cut(s.line(0, -.65, 0, .35, .08))
    out["feed_head"] = s.done()
    s = S(64)
    for a, b in ((-.55, .45), (-.0, .45), (.55, .45)):
        s.put(s.box(.15, a, .45, b, .03))
    s.cut(s.box(0, 0, 2., .26)).put(s.line(-.85, 0, .5, 0, .13)).put(s.shape((.45, -.30), (.92, 0.), (.45, .30)))
    out["feed_wall"] = s.done()
    x, y = grid(128, 8)
    out["feed_line"] = white(1 - x)
    # fire: sixteen moments of it, a noise that repeats, twelve of smoke, and where it stays
    parts = []
    for f in range(16):
        n = clouds(128, 5, 40 + f, 4)
        x, y = grid(128, 128)
        parts.append(step(.52, .78, n + .35 * y - .1) * np.sin(np.pi * x))
    out["fire_flames"] = white(np.vstack([np.hstack(parts[r * 4:r * 4 + 4]) for r in range(4)]))
    n = clouds(256, 6, 91, 5)
    out["fire_noise"] = drawing(np.repeat(n[..., None], 3, 2))
    parts = [step(.45, .95, clouds(128, 3, 120 + f, 4)) * .5 for f in range(12)]
    out["fire_smoke"] = white(np.vstack([np.hstack(parts[r * 4:r * 4 + 4]) for r in range(3)]))
    x, y = grid(128, 64)
    out["fire_shape"] = drawing(np.repeat(((1 - x) ** .8 * np.sin(np.pi * y) ** .7)[..., None], 3, 2))
    s = S(64)
    s.put(s.box(-.75, 0, .22, 1.7)).put(s.box(-.45, -.75, .7, .2)).put(s.box(-.45, .75, .7, .2))
    out["caps"] = s.done()
    r = np.random.default_rng(5)
    bars = np.repeat(r.random((32, 16)) > .55, 4, 0).repeat(16, 1)[:128, :256] * np.repeat(r.random((64, 1)) > .3, 2, 0)
    out["glitch"] = white(bars * 1.)
    x, y = grid(256, 32)
    out["banner"] = white(np.sin(np.pi * x) ** .8)
    s = S(64)
    s.put(s.box(0, 0, 1.94, 1.94, .28))
    out["key"] = s.done()
    for name, which in (("mouse", 0), ("mouse_left", 1), ("mouse_right", 2), ("mouse_wheel", 3)):
        s = S(128)
        body, split = s.box(0, 0, .86, 1.28, .42), s.y + .10
        wheel = s.box(0, -.32, .13, .34, .065)
        if not which:
            s.put(np.maximum(body, -(body + .08))).put(np.maximum(np.abs(split) - .035, body)).put(np.maximum(np.abs(s.x) - .03, np.maximum(body, split)))
        elif which == 3:
            s.put(wheel)
        else:
            s.put(np.maximum(np.maximum(body + .10, split + .05), (s.x if which == 1 else -s.x) + .06)).cut(wheel - .05)
        out[name] = s.done()
    for most, now in ((1, 1), (2, 1), (2, 2)):
        s = S(128, 32)
        for q in range(now):
            mid = 0. if most == 1 else -1.0 + 2. * q
            s.put(s.shape((mid - .75, 0.), (mid - .55, -.35), (mid + .75, -.35), (mid + .55, .35), (mid - .75, .35)))
        out[f"charge:{most}_{now}"] = s.done()
    s = S(128, 32)
    s.put(np.maximum(np.abs(s.y - .8) - .05, np.abs(s.x) - 2.2), .5)
    out["charge_base"] = s.done()
    out["ability_split"] = white(np.ones((4, 32)) * .4)
    x, y = grid(128, 128)
    out["ultimate"] = white(np.exp(-((x - .5) / .22) ** 2 - ((y - .5) / .30) ** 2))
    s = S(64)
    s.put(s.ring(0, 0, .62, .2))
    out["ability_kill"] = s.done()
    # the abilities: a cloud that turns, what lifts, what runs, and the blades
    s = S(128)
    t = np.arctan2(s.y, s.x)
    r_ = np.hypot(s.x, s.y)
    swirl = np.abs((r_ * 2.1 - t / np.pi * .5) % 1 - .5) - .24
    s.put(np.maximum(swirl * .4, r_ - .82)).put(s.ring(0, 0, .86, .07))
    out[f"ability:{AGENT}:0"] = s.done()
    s = S(128)
    for q, k in ((-.30, 1.), (.18, .78), (.60, .55)):
        s.put(np.maximum(np.abs(s.y - q + .2 - .75 * np.abs(s.x)) - .11, np.abs(s.x) - .66 * k))
    out[f"ability:{AGENT}:1"] = s.done()
    s = S(128)
    for q, a, b in ((-.46, -.35, .45), (0., -.85, .88), (.46, -.55, .55)):
        s.put(s.shape((a, q + .07), (a, q - .01), (b - .28, q - .05), (b - .36, q - .20), (b, q + .03), (b - .36, q + .26), (b - .28, q + .11)))
    out[f"ability:{AGENT}:2"] = s.done()
    for name, many in ((f"ability:{AGENT}:3", 5), (f"prompt:{AGENT}:3:0", 1), (f"prompt:{AGENT}:3:1", 3), ("kill:Jett:X", 1)):
        s = S(128)
        for q in range(many):
            a = (q - (many - 1) / 2) * .48
            u, v = s.x * math.cos(a) + (s.y - .75) * math.sin(a), -s.x * math.sin(a) + (s.y - .75) * math.cos(a)
            f = S(128)
            f.x, f.y = u, v
            s.put(f.shape((0., -1.55), (.11, -1.15), (.07, -.62), (.16, -.55), (.05, -.48), (.04, -.1), (-.04, -.1), (-.05, -.48), (-.16, -.55), (-.07, -.62), (-.11, -1.15)))
        out[name] = s.done()
    s = S(128, 64)
    s.put(np.maximum(np.abs(s.y + .5 + .1 * np.abs(s.x)) - .03, np.abs(s.x) - 1.5), .8).put(s.shape((-.14, -.52), (0., -.66), (.14, -.52), (0., -.38)))
    out["prompt_crown"] = s.done()
    x, y = grid(128, 128)
    out["prompt_sides"] = white((np.abs(x - .5) > .482) * (1 - y) * .8 + .35 * (1 - y) * (np.abs(x - .5) < .482), (.8, .9, 1.))
    s = S(120, 24)
    s.put(np.maximum(np.abs(s.y) - .07, np.abs(s.x) - 4.2), .7)
    out["prompt_base"] = s.done()
    for name, across, rows, seed in (("ability_back", 6, 2, 300), ("ability_front", 4, 4, 340)):
        parts, many = [], across * rows
        for f in range(many):
            x, y = grid(128, 64)
            k = f / (many - 1)
            n = clouds(128, 5, seed + f // 2, 4)[:64]
            sparks = step(.66, .80, n + .25 * (1 - np.abs(y - 1 + k))) if name == "ability_front" else step(.35, .9, n) * .7
            parts.append(sparks * math.sin(math.pi * (.08 + .92 * k)) * np.sin(np.pi * x) * np.sin(np.pi * y))
        a = np.vstack([np.hstack(parts[r * across:(r + 1) * across]) for r in range(rows)])
        out[name] = drawing(np.repeat(a[..., None], 3, 2))
    s = S(48)
    s.put(s.line(-.5, -.25, 0, .3, .2)).put(s.line(0, .3, .5, -.25, .2))
    out["chat_arrow"] = s.done()
    for name, k in (("spike", 1.), ("spike_planted", -1.)):  # a lantern that burns from the inside
        s = S(128)
        s.y = s.y * k
        s.put(s.shape((-.30, -.70), (.30, -.70), (.58, .15), (.20, .88), (-.20, .88), (-.58, .15))).cut(s.shape((-.13, -.42), (.13, -.42), (.27, .12), (0., .62), (-.27, .12)))
        s.put(s.shape((0., -.25), (.11, .1), (0., .38), (-.11, .1))).put(s.box(0, -.84, .72, .11, .04))
        out[name] = s.done((1., 1., 1.) if k > 0 else (1., .45, .2))
    s = S(840, 158)
    s.put(s.line(-5.0, -.72, -1.2, -.72, .025), .7).put(s.line(-1.2, -.72, -.9, -.4, .025), .7).put(s.line(-.9, -.4, 2.6, -.4, .02), .3)
    s.put(s.shape((-5.1, -.72), (-5.0, -.84), (-4.9, -.72), (-5.0, -.6))).put(s.line(-5.0, -.5, -5.0, .7, .025), .5)
    out["shop_frame"] = s.done()
    s = S(64, 256)
    s.put(s.line(0, -3.5, 0, 3.5, .06), .6).put(s.shape((-.35, 0.), (0., -.5), (.35, 0.), (0., .5)))
    out["shop_side"] = s.done()
    s = S(100, 190)
    s.put(np.hypot(s.x / .26, (s.y + 1.45) / .32) * .28 - .28)
    for d in (s.shape((-.58, -1.0), (.58, -1.0), (.40, .15), (-.40, .15)), s.line(-.72, -.85, -.80, .25, .22), s.line(.72, -.85, .80, .25, .22), s.line(-.24, .3, -.30, 1.75, .30),
              s.line(.24, .3, .30, 1.75, .30)):
        s.put(d)
    out["shop_doll"] = s.done()
    s = S(256)
    a = np.arctan2(s.y, s.x)
    s.put(s.ring(0, 0, .9, .015), .6).put(np.maximum(s.ring(0, 0, .82, .03), .2 - np.abs(np.sin(a * 2))))
    for q in range(48):
        u, v = math.cos(q * math.pi / 24), math.sin(q * math.pi / 24)
        s.put(s.line(u * .94, v * .94, u * .985, v * .985, .012), .5)
    out["shop_doll_ring"] = s.done()
    out.update(agent())
    return out


def agent():
    """The player's own: a runner with a hood, a scarf and a lamp over the heart."""
    s = Sheet(256)
    sky = (s.y + 1) / 2
    back = np.dstack([.10 + .25 * sky, .20 + .18 * sky, .30 + .05 * sky])
    color, a = back.copy(), np.zeros_like(s.a)

    def put(d, tone, light=.0):
        nonlocal color, a
        k = s.cover(d)
        shade = (1 - .35 * clamp(s.x + .2) + light * clamp(-s.y))[..., None] * np.array(tone)
        color = color * (1 - k[..., None]) + clamp(shade) * k[..., None]
        a = np.maximum(a, k)
    put(s.shape((-.86, 1.1), (-.70, .52), (-.25, .28), (.25, .28), (.70, .52), (.86, 1.1)), (.13, .17, .24))  # shoulders
    put(s.shape((-.50, .40), (-.56, -.25), (-.34, -.72), (.02, -.90), (.38, -.70), (.56, -.22), (.50, .40), (.0, .62)), (.16, .36, .42))  # hood
    put(s.shape((-.36, .30), (-.40, -.20), (-.22, -.52), (.02, -.60), (.25, -.50), (.40, -.18), (.36, .30), (0., .52)), (.05, .07, .10))  # its shadow
    put(s.shape((-.30, .18), (-.31, -.14), (.31, -.14), (.30, .18), (0., .44)), (.80, .58, .44))  # face
    put(s.shape((-.34, .46), (-.34, .06), (0., .18), (.34, .06), (.34, .46), (0., .66)), (.86, .30, .16))  # scarf over the mouth
    put(s.shape((-.5, .44), (.5, .38), (.95, .70), (.55, .74), (0., .68), (-.55, .70)), (.74, .22, .12))
    for side in (-1, 1):
        put(s.shape((side * .22, -.02), (side * .07, .03), (side * .20, .055)), (.98, .98, .95))
        put(s.line(side * .25, -.09, side * .06, -.045, .035), (.10, .07, .06))
    put(s.disc(0, .86, .12), (1., .80, .40), .5)
    return {"agent:" + AGENT: drawing(color, a), "face:" + AGENT: drawing(color, np.maximum(a, 0)), "agent:Jett": drawing(color, a), "face:Jett": drawing(color, a)}


# ---- sounds of the menus: wood, glass and small bells
def sounds(o):
    bell = lambda f, t=.5, tau=.14: c.mixed((c.tone(t, f, tau), .7, 0), (c.tone(t, f * 2.76, tau * .4), .25, 0), (c.tone(t, f * 5.4, tau * .2), .12, 0))
    tick = lambda f, tau=.012: c.mixed((c.tone(.1, f, tau), .8, 0), (c.fade(c.high(c.noise(.1, int(f)), 3000), .004), .3, 0))
    wood = lambda f: c.mixed((c.tone(.16, f, .03), .9, 0), (c.tone(.16, f * 2.4, .012), .4, 0), (c.fade(c.low(c.noise(.16, int(f)), 2500), .008), .7, 0))

    def air(a, b, seconds, seed):
        n = c.noise(seconds, seed)
        s = c.low(n, lambda t: a + (b - a) * t / seconds, 2)
        return [x * math.sin(math.pi * i / len(s)) ** 1.5 for i, x in enumerate(s)]
    chord = lambda notes, gap, tau: c.mixed(*((bell(f, 1.8, tau), .5, gap * q) for q, f in enumerate(notes)))
    list_ = (
        ("CountdownSound", bell(880, .5, .10), .5), ("RoundWon", chord((523, 659, 784, 1047), .11, .5), .7), ("RoundLost", chord((440, 415, 330, 220), .16, .6), .7),
        ("ChatTick", tick(2100), .25), ("MenuHover", tick(1500), .16), ("MenuClick", c.mixed((wood(420), .9, 0), (bell(1180, .3, .05), .35, .01)), .45),
        ("SubtabHover", tick(1750), .14), ("GunHover", tick(1150), .2), ("GunSelect", c.mixed((c.click(7, 1700, .012, .15), .7, 0), (wood(300), .8, .03)), .45),
        ("SkinEquip", c.mixed((c.click(9, 2300, .02, .2), .6, 0), (chord((784, 1175, 1568), .05, .25), .7, .05)), .5), ("AgentHover", tick(1300), .18),
        ("AgentChoose", chord((392, 587, 784), .06, .35), .5), ("ShopOpen", c.mixed((air(300, 3000, .28, 1), 2., 0), (wood(360), .5, .12)), .4),
        ("ShopClose", c.mixed((air(3000, 300, .24, 2), 2., 0), (wood(260), .5, .08)), .35), ("ShopHover", tick(1350), .15),
        ("ShopBuy", c.mixed((c.click(12, 1500, .02, .2), .8, 0), (bell(988, .5, .1), .5, .05), (bell(1318, .5, .12), .5, .12)), .5),
        ("ListOpen", wood(520), .3), ("PanelOpen", c.mixed((air(200, 2200, .3, 3), 2., 0), (bell(660, .4, .08), .25, .1)), .35),
        ("PanelClose", air(2200, 200, .25, 4), .3), ("SkinTurned", c.click(15, 900, .01, .1), .25), ("MapEntered", chord((262, 392, 523, 784), .09, .7), .7))
    o.i(len(list_))
    for name, s, loud in list_:
        c.write_event(o, "Original_Menu_" + name, [c.pcm(s, loud)])


def hud_file(views):
    """views: (name, colours) of the pictures of the maps."""
    o, all_ = Out(b"TRUl"), drawings()
    for name in (*guns.GUNS, "Knife"):
        a = gun_shape(name)
        white = drawing(np.ones((*a.shape, 3)), a)
        all_["gun:" + name] = all_["kill:" + name] = white
    all_.update((name, drawing(a)) for name, a in views)
    o.i(len(all_))
    for name, (form, w, h, mips) in all_.items():
        o.text(name).i(0, form, w, h, len(mips))
        for m in mips:
            o.i(len(m))
            o += m
    o.i(len(FONTS))
    for name, file in FONTS:
        o.text(name).text(SYSTEM + file)
    sounds(o)
    return bytes(o)


def read_bmp(file, w=1024, h=576):
    """A picture that the game saved, made smaller."""
    with open(file, "rb") as f:
        d = f.read()
    start, = struct.unpack_from("<I", d, 10)
    sw, sh, _, bits = struct.unpack_from("<iiHH", d, 18)
    line = (sw * bits // 8 + 3) // 4 * 4
    a = np.frombuffer(d, np.uint8, line * abs(sh), start).reshape(abs(sh), line)[:, :sw * bits // 8].reshape(abs(sh), sw, bits // 8)[..., (2, 1, 0)]
    a = (a if sh < 0 else a[::-1]) / 255.
    k = max(1, min(sw // w, abs(sh) // h))
    a = a[:abs(sh) // k * k, :sw // k * k]
    a = a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, 3).mean((1, 3))
    y, x = (np.arange(h) + .5) * a.shape[0] / h, (np.arange(w) + .5) * a.shape[1] / w
    return a[y.astype(int)][:, x.astype(int)]


def views_in(folder):
    """What tools/mac/views.py left there: <what>_<map>.bmp, as mode_Skins.bmp."""
    if not os.path.isdir(folder):
        return []
    return [(f[:-4].replace("_", ":", 1), read_bmp(os.path.join(folder, f))) for f in sorted(os.listdir(folder)) if f.endswith(".bmp")]
