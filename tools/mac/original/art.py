"""Painted surfaces, all drawn by code. They repeat without seams, with the relief already in the colour, because the map shader has no
relief of its own. Colours are as seen on a screen, from 0 to 1. Needs numpy.
"""
import numpy as np


def ramp(k): return k * k * (3 - 2 * k)
def clamp(a): return np.clip(a, 0, 1)
def step(a, b, x): return ramp(clamp((x - a) / (b - a)))
def mix(a, b, k): return a + (b - a) * k
def rgb(c): return np.array(c, dtype=float).reshape(1, 1, 3)
def paint(under, colour, k): return mix(under, rgb(colour) if len(np.shape(colour)) == 1 else colour, k[..., None])


def noise(n, fx, fy, seed):
    """Soft random hills, fx by fy of them, from 0 to 1."""
    g = np.random.default_rng(seed).random((fy, fx))
    x, y = np.arange(n) * fx / n, np.arange(n) * fy / n
    i, j = x.astype(int), y.astype(int)
    u, v = ramp(x - i)[None], ramp(y - j)[:, None]
    i1, j1 = (i + 1) % fx, (j + 1) % fy
    return mix(mix(g[np.ix_(j, i)], g[np.ix_(j, i1)], u), mix(g[np.ix_(j1, i)], g[np.ix_(j1, i1)], u), v)


def clouds(n, f, seed, octaves=5, fy=None, keep=.5):
    fy, out, a, total = fy or f, 0, 1., 0.
    for o in range(octaves):
        if f << o > n or fy << o > n:
            break
        out = out + a * noise(n, f << o, fy << o, seed * 31 + o)
        total += a
        a *= keep
    return out / total


def cells(n, f, seed, loose=.8):
    """Distance to the border between the nearest stones, and the number of the stone."""
    r = np.random.default_rng(seed)
    at = .5 + (r.random((f, f, 2)) - .5) * loose
    p = np.arange(n) * f / n
    x, y = np.meshgrid(p, p)
    i, j = x.astype(int), y.astype(int)
    first, second, which = np.full((n, n), 9.), np.full((n, n), 9.), np.zeros((n, n), int)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            a, b = (i + di) % f, (j + dj) % f
            d = np.hypot(i + di + at[b, a, 0] - x, j + dj + at[b, a, 1] - y)
            near = d < first
            second = np.where(near, first, np.minimum(second, d))
            which = np.where(near, b * f + a, which)
            first = np.where(near, d, first)
    return second - first, which


def relief(h, strength=1.):
    """Light from above and the left over a height, around 1."""
    dy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    return np.clip(1 + (dy * .8 + dx * .45) * strength, .45, 1.6)[..., None]


def strokes(n, seed):
    """The uneven hand of a wide brush."""
    return clouds(n, 6, seed, 3) * .6 + clouds(n, 32, seed + 1, 2, 5) * .25 + clouds(n, 5, seed + 2, 2, 40) * .15


def plaster(n, base, under, seed, worn=.5):
    """Lime wash over bricks, with sun-bleached patches, drips and places where it fell."""
    s = strokes(n, seed)
    c = rgb(base) * (.80 + .40 * s[..., None])
    c = paint(c, np.array(base) * .55 + .45, .5 * step(.54, .74, clouds(n, 4, seed + 5)))
    c = paint(c, np.array(base) * .62, .45 * step(.56, .8, clouds(n, 20, seed + 8, 3, 2)))
    fell = clouds(n, 3, seed + 11, 6) + .05 * clouds(n, 40, seed + 12, 2)
    edge = .60 + .12 * (1 - worn)
    hole = step(edge, edge + .012, fell)
    rim = step(edge - .02, edge, fell) * (1 - hole)
    c = paint(c, np.array(base) * .45 + .5, rim * .7)
    b = brick(n, under, seed + 20, raw=True)
    c = mix(c, b * .9, hole[..., None])
    crack, _ = cells(n, 5, seed + 30)
    line = (1 - step(.0, .012, crack)) * step(.5, .62, clouds(n, 4, seed + 31))
    c = paint(c, np.array(base) * .4, line * .6)
    return clamp(c * relief(clouds(n, 24, seed + 40, 4) * .5 - hole * .35, 1.3))


def brick(n, base, seed, rows=12, across=5, raw=False):
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p * across, p * rows)
    wave = (clouds(n, 8, seed, 3) - .5)
    y = y + wave * .18
    r = np.floor(y).astype(int) % rows
    x = x + .5 * (r % 2) + wave * .06
    k = np.floor(x).astype(int) % across
    fx, fy = x % 1, y % 1
    edge = np.minimum(np.minimum(fx, 1 - fx) * rows / across * .42 * 2, np.minimum(fy, 1 - fy))
    body = step(.03, .13, edge)
    tone = np.random.default_rng(seed + 1).random((rows, across, 2))[r, k]
    c = rgb(base) * (.66 + .56 * tone[..., :1]) * (.86 + .28 * clouds(n, 24, seed + 2, 4)[..., None])
    c = paint(c, np.array(base)[[0, 1, 2]] * np.array([.75, .82, 1.1]), .5 * (tone[..., 1] > .78))
    mortar = (np.array(base) * .35 + .42) * .92
    c = mix(rgb(mortar) * (.85 + .3 * clouds(n, 40, seed + 3, 3)[..., None]), c, body[..., None])
    if not raw:
        c = paint(c, mortar, .5 * step(.62, .72, clouds(n, 3, seed + 4, 5)))
    return clamp(c * relief(body * .55 + .25 * clouds(n, 50, seed + 5, 3), .8))


def blocks(n, base, seed, rows=4, across=3, gap=.035):
    """Big cut stone."""
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p * across, p * rows)
    r = np.floor(y).astype(int) % rows
    x = x + np.array([0, .5, .25, .7, .1, .6])[r % 6] * (rows % 6 != 1)
    k = np.floor(x).astype(int) % across
    fx, fy = x % 1, y % 1
    chip = (clouds(n, 16, seed, 4) - .5) * .09
    edge = np.minimum(np.minimum(fx, 1 - fx) * rows / across, np.minimum(fy, 1 - fy)) + chip
    body = step(gap * .4, gap * 1.7, edge)
    tone = np.random.default_rng(seed + 1).random((rows, across))[r, k][..., None]
    c = rgb(base) * (.82 + .3 * tone) * (.78 + .44 * strokes(n, seed + 2)[..., None])
    c = paint(c, np.array(base) * .5 + .48, .5 * step(.1, .0, np.abs(edge - gap * 2.2) * 6))
    c = mix(rgb(np.array(base) * .62), c, body[..., None])
    return clamp(c * relief(body * .28 + .30 * clouds(n, 20, seed + 3, 5), 1.))


def cobble(n, base, seed, f=9, moss=0.):
    d, which = cells(n, f, seed, .62)
    body = step(.02, .13, d + (clouds(n, 20, seed + 1, 3) - .5) * .08)
    tone = np.random.default_rng(seed + 2).random(f * f)[which][..., None]
    c = rgb(base) * (.68 + .5 * tone) * (.82 + .36 * strokes(n, seed + 3)[..., None])
    joint = mix(rgb(np.array(base) * .62), rgb((.25, .33, .14)), moss * step(.4, .6, clouds(n, 5, seed + 4))[..., None])
    c = mix(joint, c, body[..., None])
    if moss:
        c = paint(c, (.36, .44, .2), moss * .7 * step(.56, .7, clouds(n, 4, seed + 5, 6)))
    return clamp(c * relief(np.minimum(d, .3) * .9 + .2 * clouds(n, 40, seed + 6, 3), 1.1))


def earth(n, base, seed, grass=None):
    c = rgb(base) * (.7 + .6 * clouds(n, 6, seed, 6)[..., None])
    d, which = cells(n, 22, seed + 1)
    pick = np.random.default_rng(seed + 2).random(22 * 22)[which]
    c = paint(c, np.array(base) * .5 + .4, .7 * (pick > .86) * step(.12, .3, d))
    h = clouds(n, 30, seed + 3, 3)
    if grass:
        blade = clouds(n, 90, seed + 4, 2, 24)
        g = rgb(grass) * (.55 + .9 * blade[..., None])
        k = step(.42, .56, clouds(n, 4, seed + 5, 6) + .12 * (blade - .5))
        c = mix(c, g, k[..., None])
        h = h + k * blade
    return clamp(c * relief(h * .6, 1.))


def planks(n, base, seed, across=5, upright=True):
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p * across, p)
    k = np.floor(x).astype(int) % across
    fx = x % 1
    r = np.random.default_rng(seed)
    tone, slide = r.random(across)[k][..., None], r.integers(0, n, across)[k]
    rows = np.arange(n)[:, None]
    grain = clouds(n, 64, seed + 1, 3, 3)[(rows + slide) % n, np.arange(n)[None]]
    edge = step(.015, .07, np.minimum(fx, 1 - fx))
    c = rgb(base) * (.72 + .4 * tone) * (.66 + .68 * grain[..., None])
    c = paint(c, np.array(base) * .45 + .45, .4 * step(.55, .75, clouds(n, 5, seed + 2, 4, 2)))
    end = np.abs((y * 2 + r.random(across)[k]) % 1 - .5)
    nail = step(.03, .02, np.hypot((fx - .5) * 1. - np.sign(fx - .5) * .3, (end - .46) * across * .5 * 1.))
    c = c * (.3 + .7 * edge[..., None]) * (1 - .6 * nail[..., None])
    c = c * relief(edge * .4 + grain * .4, 1.)
    return clamp(c if upright else c.transpose(1, 0, 2)[:, ::-1])


def roof(n, base, seed, across=8, rows=7):
    """Rounded tiles, each row over the one below."""
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p * across, p * rows)
    r = np.floor(y).astype(int)
    x = x + .5 * (r % 2) * (rows % 2 == 0)
    k = np.floor(x).astype(int) % across
    fx, fy = x % 1 - .5, y % 1
    arch = np.sqrt(np.clip(1 - (fx * 2) ** 2, 0, 1))
    tone = np.random.default_rng(seed).random((rows, across, 2))[r % rows, k]
    light = (.42 + .62 * arch) * (.58 + .50 * step(0, .8, fy)) * (1 + .30 * step(.86, .95, fy)) * (1 - .55 * step(.10, .0, fy))
    light = light * (1 + .22 * np.sin(fx * 5 - .5))
    c = rgb(base) * (.72 + .5 * tone[..., :1]) * (.8 + .4 * clouds(n, 16, seed + 1, 4)[..., None])
    c = paint(c, (.55, .53, .42), .5 * (tone[..., 1] > .86))
    c = paint(c, (.38, .40, .24), .45 * step(.6, .75, clouds(n, 4, seed + 2, 5)))
    return clamp(c * light[..., None] * 1.15)


def metal(n, base, seed, panels=2, rust=.4, rivets=True):
    p = (np.arange(n) + .5) / n * panels
    x, y = np.meshgrid(p, p)
    fx, fy = x % 1, y % 1
    edge = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
    c = rgb(base) * (.84 + .3 * strokes(n, seed)[..., None])
    line = step(.012, .02, edge)
    bright = step(.02, .03, edge) * step(.055, .03, edge)
    c = paint(c * (.35 + .65 * line[..., None]), np.array(base) * .5 + .5, bright * (.25 + .5 * clouds(n, 24, seed + 1, 3)))
    if rivets:
        q = .5 - np.abs(.5 - (x * 4) % 1), .5 - np.abs(.5 - (y * 4) % 1)
        dot = step(.13, .08, np.hypot((x * 4) % 1 - .5, (y * 4) % 1 - .5)) * (edge < .16) * (edge > .07)
        c = c * (1 - .1 * dot[..., None]) * relief(dot * .7, 1.)
        del q
    k = clouds(n, 6, seed + 3, 6) + .16 * step(.1, .0, edge)
    r = step(.66 - .12 * rust, .74 - .12 * rust, k) * min(1, rust * 2)
    c = mix(c, rgb((.42, .20, .09)) * (.6 + .8 * clouds(n, 30, seed + 4, 4)[..., None]), r[..., None])
    return clamp(c * relief(clouds(n, 40, seed + 5, 3) * .12 - r * .12, 1.))


def weave(n, a, b, seed, stripes=6):
    """Striped cloth, with folds."""
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p, p)
    k = step(.46, .54, np.abs((x * stripes) % 1 - .5) * 2)
    c = mix(rgb(a), rgb(b), k[..., None]) * (.84 + .24 * np.sin(x * 2 * np.pi * stripes * .5 + 2 * noise(n, 4, 4, seed))[..., None] * .5
                                              + .2 * clouds(n, 60, seed + 1, 2)[..., None])
    return clamp(c * (.9 + .2 * strokes(n, seed + 2)[..., None]))


def mosaic(n, colours, seed, f=16):
    """Small glazed tiles in a pattern of stars."""
    p = (np.arange(n) + .5) / n * f
    x, y = np.meshgrid(p, p)
    i, j = x.astype(int), y.astype(int)
    u, v = (i % 8) - 3.5, (j % 8) - 3.5
    ring = np.minimum(np.abs(u) + np.abs(v), np.maximum(np.abs(u), np.abs(v)) * 1.45)
    which = (ring * 1.1).astype(int) % len(colours)
    edge = np.minimum(np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1))
    body = step(.04, .11, edge)
    tone = np.random.default_rng(seed).random((f, f))[j, i]
    c = np.array(colours)[which] * (.78 + .4 * tone[..., None])
    c = mix(rgb((.62, .58, .5)), c, body[..., None])
    return clamp(c * relief(body * .4, 1.) * (.9 + .2 * strokes(n, seed + 1)[..., None]))


def leaves(n, base, seed, many=520):
    """Crossing leaves with holes between them: the last channel is the shape."""
    r = np.random.default_rng(seed)
    c, a = np.ones((n, n, 3)) * rgb(np.array(base) * .45), np.zeros((n, n))
    y, x = np.mgrid[0:n, 0:n] / n
    for k in range(many):
        depth = k / many
        d, t = .47 * np.sqrt(r.random()), r.random() * 7
        cx, cy, turn, size = .5 + d * np.cos(t), .5 + d * np.sin(t), r.random() * 6.3, .05 + .03 * r.random()
        x0, x1, y0, y1 = (int(max(0, (v - size) * n)) if s else int(min(n, (v + size) * n)) for v, s in ((cx, 1), (cx, 0), (cy, 1), (cy, 0)))
        if x1 <= x0 or y1 <= y0:
            continue
        u, v = x[y0:y1, x0:x1] - cx, y[y0:y1, x0:x1] - cy
        p, q = (u * np.cos(turn) + v * np.sin(turn)) / size, (-u * np.sin(turn) + v * np.cos(turn)) / size
        leaf = np.abs(q) < .42 * np.clip(1 - p * p, 0, 1)
        tone = (.45 + .75 * depth) * (.8 + .4 * r.random()) * (1 + .25 * np.sign(q)) * (1 - .35 * (np.abs(q) < .04))
        hue = np.array(base) * np.array([1 + .5 * (r.random() > .8), 1, .8 + .4 * r.random()])
        c[y0:y1, x0:x1] = np.where(leaf[..., None], clamp(tone[..., None] * hue), c[y0:y1, x0:x1])
        a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], leaf)
    return np.concatenate([c, a[..., None]], 2)


def window(n, glass, frame, seed, lit=0.):
    """A window with its bars: the sky in the glass, or the light of the room."""
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p, p)
    sky = mix(rgb(glass), rgb(np.array(glass) * .35), step(.1, 1, y)[..., None])
    sky = paint(sky, np.array(glass) * .4 + .6, .5 * step(.03, .0, np.abs(((x + y * .8) * 1.3) % 1 - .5) - .07))
    room = mix(rgb((1., .80, .42)), rgb((.85, .42, .14)), (np.hypot(x - .5, (y - .55)) * 1.4)[..., None])
    room = paint(room, (.35, .16, .08), .55 * step(.5, .52, clouds(n, 3, seed, 2) * (y > .5)))
    c = mix(sky, room, lit)
    bar = (np.abs(x - .5) < .028) | (np.abs(y - .36) < .022) | (np.abs(y - .68) < .022) | (np.minimum(x, 1 - x) < .045) | (np.minimum(y, 1 - y) < .03)
    c = np.where(bar[..., None], rgb(frame) * (.85 + .3 * strokes(n, seed + 1)[..., None]), c)
    return clamp(c)


def door(n, base, seed):
    c = planks(n, base, seed, 4)
    p = (np.arange(n) + .5) / n
    x, y = np.meshgrid(p, p)
    for k in (.16, .82):
        band = step(.035, .03, np.abs(y - k))
        c = paint(c, (.16, .15, .16), band)
        c = paint(c, (.45, .42, .4), band * (np.hypot((x * 6) % 1 - .5, (y - k) * 6) < .1))
    ring = np.abs(np.hypot(x - .82, y - .52) - .035) < .009
    return clamp(paint(c, (.72, .55, .25), ring * 1.))


def banner(n, ground, ink, seed, kind=0):
    """Cloth with a sign of this project."""
    p = (np.arange(n) + .5) / n * 2 - 1
    x, y = np.meshgrid(p, p)
    r, a = np.hypot(x, y), np.arctan2(y, x)
    if kind == 0:  # a lantern among waves
        sign = (np.abs(np.hypot(x * 1.5, y + .15) - .42) < .05) | ((np.abs(x) < .05) & (y < -.5)) | (np.hypot(x * 1.5, y + .15) < .2)
        sign = sign | ((np.abs(y - .62 - .05 * np.sin(x * 12)) < .035) | (np.abs(y - .76 - .05 * np.sin(x * 12 + 1)) < .03)) & (np.abs(x) < .7)
    elif kind == 1:  # a sun cut by a pick
        sign = (r < .3) | ((np.abs(r - .55) < .1) & (np.cos(a * 12) > .2))
        sign = sign & (np.abs(x - y * .6) > .05)
    else:  # a bird made of folds
        sign = (np.abs(y + np.abs(x) * .8 - .15) < .16 * (1.1 - np.abs(x))) | ((np.abs(x) < .1 * (1 - y)) & (y > 0) & (y < .6))
    c = rgb(ground) * np.ones((n, n, 1))
    c = paint(c, np.array(ink), sign * 1.)
    c = paint(c, np.array(ink), ((np.abs(np.maximum(np.abs(x), np.abs(y)) - .9) < .02)) * 1.)
    fold = .88 + .2 * np.sin(x * 7 + 2 * noise(n, 3, 3, seed))
    return clamp(c * fold[..., None] * (.86 + .28 * strokes(n, seed + 1)[..., None]))


def water(n, base, seed):
    d, _ = cells(n, 7, seed, 1.)
    d2, _ = cells(n, 11, seed + 1, 1.)
    c = rgb(base) * (.75 + .5 * clouds(n, 4, seed + 2, 4)[..., None])
    c = paint(c, np.array(base) * .45 + .55, .55 * step(.07, .0, d + .05 * clouds(n, 16, seed + 3, 3)))
    return clamp(paint(c, np.array(base) * .6 + .4, .35 * step(.05, .0, d2)))


def sky(w, h, top, low, glow, sun, cloud, shade, seed, cover=.5, stars=0.):
    """The whole dome: x goes around and y from straight up to the horizon and a bit under. sun: direction."""
    a = (np.arange(w) + .5) / w * 2 * np.pi
    e = np.pi / 2 - (np.arange(h) + .5) / h * (np.pi / 2 + .12)
    az, el = np.meshgrid(a, e)
    d = np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)], -1)
    s = np.array(sun) / np.linalg.norm(sun)
    near = clamp(d @ s)
    up = clamp(d[..., 2])
    c = mix(rgb(low), rgb(top), (up ** .55)[..., None])
    c = paint(c, glow, clamp(near ** 6 * .75 * (1 - up) ** 1.5 + near ** 40 * .4))
    if stars:
        r = np.random.default_rng(seed)
        at = r.random((h, w)) > .9988
        c = c + (at * r.random((h, w)) * up * stars)[..., None]

    def field(x, y, seed):  # clouds over a flat layer, seen from below
        out, k, f = 0, 1., 1.
        r = np.random.default_rng(seed)
        for _ in range(6):
            g = r.random((64, 64))
            u, v = x * f + r.random() * 64, y * f + r.random() * 64
            i, j = np.floor(u).astype(int), np.floor(v).astype(int)
            fu, fv = ramp(u - i), ramp(v - j)
            out = out + k * mix(mix(g[j % 64, i % 64], g[j % 64, (i + 1) % 64], fu), mix(g[(j + 1) % 64, i % 64], g[(j + 1) % 64, (i + 1) % 64], fu), fv)
            k, f = k * .5, f * 2.05
        return out / 1.97

    flat = 1 / (np.maximum(d[..., 2], 0) + .16)
    x, y = d[..., 0] * flat * 1.7, d[..., 1] * flat * 1.7
    f = field(x, y, seed)
    toward = field(x + s[0] * .16, y + s[1] * .16, seed)
    k = step(.60 - .2 * cover, .70 - .2 * cover, f) * step(.0, .10, d[..., 2])
    light = clamp(.5 + (f - toward) * 5 + near * .2)
    body = mix(rgb(shade), rgb(cloud), step(.3, .8, light)[..., None])
    body = paint(body, glow, clamp(near ** 5) * .6)
    c = mix(c, body, (k * .94)[..., None])
    disc = step(.9993, .9996, d @ s)
    return clamp(paint(c, (1., .97, .88), disc))


def texture(a, srgb=True):
    """To the form of the files, with its smaller copies."""
    a = np.asarray(a, float)
    h, w = a.shape[:2]
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1))], 2)
    mips, m = [], a[..., [2, 1, 0, 3]]
    mw, mh, grows = w, h, a.min() >= 0 and a[..., 3].min() < .5
    while True:
        out = m
        if grows and mips:  # leaves would vanish in the distance
            out = m.copy()
            out[..., 3] = clamp(out[..., 3] * 1.35)
        mips.append((clamp(out) * 255 + .5).astype(np.uint8).tobytes())
        if mw == 1 and mh == 1:
            return (87, int(srgb), w, h, mips)
        if mh > 1:
            m = (m[0::2] + m[1::2]) / 2
            mh //= 2
        if mw > 1:
            m = (m[:, 0::2] + m[:, 1::2]) / 2
            mw //= 2
