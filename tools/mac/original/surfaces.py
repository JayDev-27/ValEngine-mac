"""Surfaces with true relief, roughness and metal, for the lighting of `lit` (scene_shader.h) and `finish` (model_shader.h).

Each one is a Surface: its colour without any light in it, its height in centimetres, and how rough and how metallic it is. They repeat
without seams. Sizes are in centimetres, so a brick is as big as a brick. Needs numpy.
"""
import numpy as np

from .art import cells, clamp, clouds, mix, noise, paint, rgb, step, strokes


class Surface:
    def __init__(self, color, height=None, rough=.8, metal=0., cm=300., glow=None, alpha=None):
        self.color = clamp(color)
        n = self.color.shape[0]
        full = lambda v: np.broadcast_to(np.asarray(v, float), (n, n)).copy()
        self.height, self.rough, self.metal = full(0. if height is None else height), full(rough), full(metal)
        self.cm, self.glow, self.alpha = cm, glow, alpha

    def normal(self):
        """As the shader takes it: how much the surface leans toward each side of the picture."""
        k = self.color.shape[0] / self.cm / 2
        dx = (np.roll(self.height, -1, 1) - np.roll(self.height, 1, 1)) * k
        dy = (np.roll(self.height, -1, 0) - np.roll(self.height, 1, 0)) * k
        s = 1 / np.sqrt(1 + dx * dx + dy * dy)
        return np.stack([.5 - .5 * dx * s, .5 - .5 * dy * s], -1)

    def shade(self):
        """Light that does not reach the joints."""
        n = self.color.shape[0]
        f = np.fft.rfft2(self.height)
        u, v = np.fft.rfftfreq(n), np.fft.fftfreq(n)[:, None]
        out = np.ones((n, n))
        for cm in (1.5, 5.):
            s = cm * n / self.cm
            wide = np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * s * s * (u * u + v * v)), (n, n))
            out *= 1 - clamp((wide - self.height) / cm * 1.1) * .6
        return out

    def files(self):
        """Colour, relief, and metal, roughness and shade."""
        mra = np.stack([self.metal, self.rough, self.shade()], -1)
        return bc1(self.color, True), bc5(self.normal()), bc1(mra, False)


# ---- the compressed forms that graphics cards read: 4 x 4 blocks
def halves(a):
    out = [a]
    while min(a.shape[:2]) > 4:
        a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
        out.append(a)
    return out


def blocks_of(a):
    h, w, k = a.shape
    return a.reshape(h // 4, 4, w // 4, 4, k).transpose(0, 2, 1, 3, 4).reshape(-1, 16, k)


def bc1_level(a):
    b = blocks_of(a).astype(np.float32)
    middle = b.mean(1, keepdims=True)
    d = b - middle
    cov = np.einsum("nik,nil->nkl", d, d)
    axis = np.ones((len(b), 3), np.float32)
    for _ in range(5):
        axis = np.einsum("nkl,nl->nk", cov, axis) + 1e-9
        axis /= np.linalg.norm(axis, axis=1, keepdims=True) + 1e-12
    t = np.einsum("nik,nk->ni", d, axis)
    lo, hi = t.min(1), t.max(1)
    inset = (hi - lo) / 24
    ends = [np.clip(middle[:, 0] + axis * v[:, None], 0, 1) for v in (hi - inset, lo + inset)]
    packed = []
    for e in ends:
        q = np.round(e * np.array([31, 63, 31])).astype(np.uint32)
        packed.append(q[:, 0] << 11 | q[:, 1] << 5 | q[:, 2])
    swap = packed[0] < packed[1]
    c0, c1 = np.where(swap, packed[1], packed[0]), np.where(swap, packed[0], packed[1])
    un = lambda c: np.stack([(c >> 11) / 31, (c >> 5 & 63) / 63, (c & 31) / 31], -1).astype(np.float32)
    p0, p1 = un(c0), un(c1)
    table = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
    far = ((b[:, :, None] - table[:, None]) ** 2).sum(-1)
    pick = np.where((c0 == c1)[:, None], 0, far.argmin(-1)).astype(np.uint32)
    bits = (pick << (2 * np.arange(16, dtype=np.uint32))).sum(1, dtype=np.uint64).astype(np.uint32)
    out = np.empty(len(b), [("a", "<u2"), ("b", "<u2"), ("i", "<u4")])
    out["a"], out["b"], out["i"] = c0, c1, bits
    return out.tobytes()


def bc4_level(a):
    b = blocks_of(a[..., None])[..., 0]
    hi, lo = np.round(b.max(1) * 255).astype(np.uint64), np.round(b.min(1) * 255).astype(np.uint64)
    k = np.round(7 * (hi[:, None] / 255. - b) / np.maximum(1e-6, (hi.astype(float) - lo)[:, None] / 255)).clip(0, 7).astype(np.uint64)
    code = np.where(k == 0, 0, np.where(k == 7, 1, k + 1)).astype(np.uint64)
    code = np.where((hi == lo)[:, None], 0, code).astype(np.uint64)
    bits = np.zeros(len(b), np.uint64)
    for i in range(16):
        bits |= code[:, i] << np.uint64(16 + 3 * i)
    return (bits | hi | lo << np.uint64(8)).astype("<u8")


def packed(a, form, srgb, level):
    """form: as readMaterials (file_reader.h) numbers them."""
    h, w = a.shape[:2]
    return form, int(srgb), w, h, [level(m) for m in halves(np.asarray(a, np.float32))]


def bc1(a, srgb): return packed(clamp(a), 1, srgb, bc1_level)
def bc5(a): return packed(clamp(a), 5, False, lambda m: np.stack([bc4_level(m[..., 0]), bc4_level(m[..., 1])], 1).tobytes())


# ---- helpers
def grid(n, fx, fy):
    p = (np.arange(n) + .5) / n
    return np.meshgrid(p * fx, p * fy)


def grain(n, seed): return np.random.default_rng(seed).random((n, n))
def hue(c, k, seed, n, f=6): return c * (1 + k * (np.stack([clouds(n, f, seed + q, 4) for q in range(3)], -1) - .5) * 2)


def streaks(n, seed, f=26):
    """Where the rain ran down."""
    return step(.50, .80, clouds(n, f, seed, 3, 2)) * step(.35, .7, clouds(n, 3, seed + 1, 4))


# ---- walls
def plaster(n, base, under, seed, worn=.5, cm=340.):
    base = np.array(base)
    broad, fine = clouds(n, 3, seed, 7), clouds(n, 60, seed + 1, 4)
    c = rgb(base) * (.86 + .22 * broad[..., None] + .07 * (grain(n, seed + 2)[..., None] - .5))
    c = hue(c, .05, seed + 3, n)
    c = paint(c, base * .40 + .46, .50 * step(.56, .74, clouds(n, 5, seed + 6, 6)))  # bleached
    c = paint(c, base * .52 * np.array([.96, 1., .96]), .55 * streaks(n, seed + 7))
    h = broad * 1.1 + fine * .16 + grain(n, seed + 2) * .02 + .35 * clouds(n, 9, seed + 9, 3)
    rough = .86 + .08 * fine
    # where it fell, in layers: first the coat of colour, then the one below, then the wall
    fell = clouds(n, 3, seed + 11, 8, keep=.56)
    edge = .64 - .09 * worn
    thin, deep = step(edge, edge + .008, fell), step(edge + .035, edge + .045, fell)
    c = paint(c, (.66, .61, .54), thin)
    c = c * (1 - .12 * (thin * (1 - deep) * fine)[..., None])
    h = h - thin * .5
    wall = brick(n, under, seed + 20, cm)
    c = mix(c, wall.color, deep[..., None])
    h = mix(h, wall.height - 2.1, deep)
    crack, _ = cells(n, 4, seed + 30, 1.)
    crack = crack + .035 * (clouds(n, 30, seed + 32, 4) - .5)
    line = (1 - step(.0, .007, crack)) * step(.50, .60, clouds(n, 3, seed + 31)) * (1 - deep)
    c = paint(c, base * .30, line * .75)
    return Surface(c, h - line * .5, mix(rough, .93, thin), 0., cm)


def brick(n, base, seed, cm=300., high=7.5, long=25.):
    rows, across = 2 * round(cm / high / 2), round(cm / long)
    x, y = grid(n, across, rows)
    x, y = x + .035 * (clouds(n, 20, seed, 3) - .5), y + .16 * (clouds(n, 16, seed + 1, 3) - .5)
    r = np.floor(y).astype(int) % rows
    x = x + .5 * (r % 2)
    k = np.floor(x).astype(int) % across
    fx, fy = x % 1, y % 1
    edge = np.minimum(np.minimum(fx, 1 - fx) * long, np.minimum(fy, 1 - fy) * high) + (clouds(n, 90, seed + 2, 3) - .5) * .7
    body = step(.35, .85, edge)
    t = np.random.default_rng(seed + 3).random((rows, across, 4))[r, k]
    base = np.array(base)
    c = rgb(base) * (.62 + .55 * t[..., :1]) * (1 + (t[..., 1:2] - .5) * np.array([.16, 0, -.18]))
    c = paint(c, base * np.array([.38, .42, .55]), .75 * (t[..., 2] > .90))  # burnt
    pits = clouds(n, 100, seed + 4, 3)
    c = c * (.80 + .40 * pits[..., None])
    c = paint(c, (.74, .70, .64), .40 * step(.58, .75, clouds(n, 5, seed + 5, 6)))  # salt
    mortar = rgb((.56, .53, .48)) * (.78 + .44 * clouds(n, 80, seed + 6, 3)[..., None])
    c = mix(mortar, c, body[..., None])
    h = body * (1.1 + .30 * (t[..., 3] - .5)) + .22 * pits + .10 * grain(n, seed + 7) * (1 - body) - .30 * step(.66, .8, pits) * body
    return Surface(c, h, mix(.95, .80 + .10 * pits, body), 0., cm)


def stone(n, base, seed, cm=260., rows=4, across=3, joint=.9, polish=0.):
    """Cut blocks with worn edges and the marks of the chisel."""
    x, y = grid(n, across, rows)
    r = np.floor(y).astype(int) % rows
    x = x + (np.array([0, .5, .25, .7, .1, .6])[r % 6] if rows > 1 else 0)
    k = np.floor(x).astype(int) % across
    fx, fy = x % 1, y % 1
    wide, tall = cm / across, cm / rows
    away = np.minimum(np.minimum(fx, 1 - fx) * wide, np.minimum(fy, 1 - fy) * tall)
    edge = away + (clouds(n, 40, seed, 5) - .5) * 2.2
    body, curve = step(joint * .5, joint, edge), step(0, joint * 3.5, edge)
    t = np.random.default_rng(seed + 1).random((rows, across, 4))[r, k]
    base = np.array(base)
    veins = clouds(n, 5, seed + 2, 8, 14, .6)
    c = rgb(base) * (.80 + .24 * t[..., :1]) * (.80 + .40 * veins[..., None]) * (1 + (t[..., 1:2] - .5) * np.array([.08, 0., -.12]))
    c = c * (1 - .10 * (grain(n, seed + 3)[..., None] - .5))
    c = paint(c, base * np.array([.46, .47, .44]), .50 * step(.55, .78, clouds(n, 6, seed + 4, 7)))  # soot and lichen
    c = paint(c, (.50, .50, .34), .30 * step(.66, .74, clouds(n, 14, seed + 5, 5)))
    c = mix(rgb(base * .42), c, body[..., None])
    chisel = np.sin((x * wide * (1 + t[..., 2] * .2) + y * tall * (t[..., 2] - .5)) * 2.1 + 3 * clouds(n, 9, seed + 6, 3))
    pits = step(.66, .80, clouds(n, 70, seed + 7, 3))
    h = body * .55 + curve * .8 + (t[..., 3] - .5) * .35 + .55 * (1 - polish) * (clouds(n, 24, seed + 8, 5) - .5) + .05 * (1 - polish) * chisel - .30 * pits
    return Surface(c, h, mix(.95, .84 - .42 * polish + .12 * pits, body), 0., cm)


def cobble(n, base, seed, cm=420., f=23, moss=0., wet=0.):
    d, which = cells(n, f, seed, .72)
    d = d + (clouds(n, 50, seed + 1, 4) - .5) * .10
    body = step(.03, .14, d)
    t = np.random.default_rng(seed + 2).random((f * f, 4))[which]
    base = np.array(base)
    c = rgb(base) * (.62 + .55 * t[..., :1]) * (1 + (t[..., 1:2] - .5) * np.array([.18, .04, -.16]))
    c = c * (.80 + .40 * clouds(n, 60, seed + 3, 4)[..., None])
    earth_ = rgb((.20, .17, .14)) * (.7 + .6 * clouds(n, 90, seed + 4, 2)[..., None])
    green = step(.50, .62, clouds(n, 4, seed + 5, 5)) * moss
    earth_ = mix(earth_, rgb((.17, .22, .09)) * (.6 + .8 * grain(n, seed + 6)[..., None]), green[..., None])
    c = mix(earth_, c, body[..., None])
    c = paint(c, (.20, .25, .11), .6 * green * step(.55, .75, clouds(n, 20, seed + 7, 4)))
    dome = 1 - (1 - clamp(d / .55)) ** 2.4
    h = dome * 2.3 + (t[..., 2] - .5) * .9 + .25 * clouds(n, 80, seed + 8, 3) * body + .8 * clouds(n, 4, seed + 9, 3)
    rough = mix(.96, .62 + .2 * t[..., 3], body)
    if wet:  # after the rain: dark stones, and water standing where it is low
        damp = step(.38, .58, clouds(n, 3, seed + 10, 5)) * wet
        level = 1.55
        pool = damp * step(.10, -.10, h - level * step(.50, .74, clouds(n, 3, seed + 11, 4)) * 1.15)
        c = c * (1 - .45 * damp[..., None])
        rough = mix(mix(rough, .30, damp), .045, pool)
        h = mix(h, level, pool)
    return Surface(c, h, rough, 0., cm)


def paving(n, base, seed, cm=300., rows=6, across=5, wet=0.):
    s = stone(n, base, seed, cm, rows, across, .5, .35)
    if wet:
        damp = step(.42, .62, clouds(n, 3, seed + 30, 5)) * wet
        s.color = clamp(s.color * (1 - .42 * damp[..., None]))
        s.rough = mix(s.rough, .17 + .3 * clouds(n, 30, seed + 31, 3), damp)
    return s


def earth(n, base, seed, green=None, cm=200.):
    c = hue(rgb(base) * (.55 + .9 * clouds(n, 8, seed, 7)[..., None]), .06, seed + 1, n)
    h = 2.2 * clouds(n, 10, seed + 4, 7)
    for q, f in enumerate((40, 24)):
        d, which = cells(n, f, seed + 5 + q)
        pick = np.random.default_rng(seed + 7 + q).random(f * f)[which]
        pebble = (pick > .84) * step(.14, .32, d)
        c = mix(c, rgb((.50, .46, .41)) * (.6 + .7 * ((pick - .84) / .16)[..., None]), pebble[..., None])
        h = h + pebble * clamp(d * 2) * (.9 + q)
    if green:
        blade = clouds(n, 120, seed + 10, 2, 30)
        k = step(.40, .55, clouds(n, 5, seed + 11, 6) + .2 * (blade - .5))
        c = mix(c, rgb(green) * (.35 + 1.1 * blade[..., None]), k[..., None])
        h = h + k * blade * 2.5
    return Surface(c, h, .94, 0., cm)


def planks(n, base, seed, across=5, cm=100., upright=True, painted=None):
    x, y = grid(n, across, 1.)
    k = np.floor(x).astype(int) % across
    fx, wide = x % 1, cm / across
    r = np.random.default_rng(seed)
    t, slide = r.random((across, 3))[k], r.integers(0, n, across)[k]
    at = (np.arange(n)[:, None] + slide) % n
    warp = (clouds(n, 3, seed + 1, 3, 2) * n * .10).astype(int)
    col = (np.arange(n)[None] + warp) % n
    fibre = clouds(n, 90, seed + 2, 3, 3)[at, col]
    rings = .5 + .5 * np.sin(clouds(n, 5, seed + 3, 3, 1)[at, col] * 60)
    base = np.array(base)
    c = rgb(base) * (.66 + .42 * t[..., :1]) * (.58 + .55 * fibre[..., None] + .26 * rings[..., None])
    c = paint(c, (.47, .45, .42), .45 * step(.50, .72, clouds(n, 5, seed + 4, 5, 2)))  # grey from the sun
    away = np.minimum(fx, 1 - fx) * wide
    body = step(.12, .45, away + .25 * (fibre - .5))
    h = body * .55 + .26 * fibre + .12 * rings + .4 * (t[..., 1] - .5) * (fx - .5)
    rough = .72 + .18 * fibre
    if painted is not None:
        worn = step(.56, .64, clouds(n, 7, seed + 5, 6, 3) + .25 * (fibre - .5) + .16 * step(.9, .1, away))
        c = mix(rgb(painted) * (.84 + .22 * clouds(n, 12, seed + 6, 5)[..., None]), c, worn[..., None])
        rough, h = mix(.50, rough, worn), h + .10 * (1 - worn)
    joint = np.abs((y + t[..., 2]) % 1 - .5) * cm
    hole = np.hypot((np.abs(fx - .5) - .32) * wide, joint - 46)
    nail = step(.55, .40, hole)
    c = mix(rgb(base * .12), c, body[..., None])
    c = paint(c, (.22, .17, .14), nail)
    s = Surface(c, h - .15 * nail, mix(.95, rough, body), nail * .6, cm)
    if not upright:
        for name in ("color", "height", "rough", "metal"):
            a = getattr(s, name)
            setattr(s, name, a.transpose(1, 0, 2)[:, ::-1].copy() if a.ndim == 3 else a.T[:, ::-1].copy())
    return s


def bark(n, base, seed, cm=90.):
    ridge = np.abs(clouds(n, 12, seed, 4, 3) - .5) * 2
    c = rgb(base) * (.35 + 1.2 * ridge[..., None] ** .6) * (.8 + .4 * clouds(n, 40, seed + 1, 3)[..., None])
    return Surface(c, 3.2 * step(0, .5, ridge) + .5 * clouds(n, 40, seed + 2, 3), .93, 0., cm)


def roof(n, base, seed, cm=260., across=12, rows=8):
    """Rounded tiles of clay, each row over the one below."""
    x, y = grid(n, across, rows)
    y = y + .05 * (np.random.default_rng(seed).random(across)[np.floor(x).astype(int) % across] - .5)
    r, k = np.floor(y).astype(int) % rows, np.floor(x).astype(int) % across
    fx, fy = x % 1 - .5, y % 1
    t = np.random.default_rng(seed + 1).random((rows, across, 4))[r, k]
    arch = np.sqrt(np.clip(1 - (fx * 2.08) ** 2, 0, 1))
    h = arch * 6.2 + fy * 3.0 + .25 * clouds(n, 50, seed + 2, 4) + .8 * (t[..., 2] - .5) * (1 + fx)
    base = np.array(base)
    c = rgb(base) * (.58 + .62 * t[..., :1]) * (1 + (t[..., 1:2] - .5) * np.array([.1, .0, -.24])) * (.74 + .5 * clouds(n, 40, seed + 3, 5)[..., None])
    c = paint(c, (.56, .54, .45), .55 * step(.60, .72, clouds(n, 12, seed + 4, 6)))  # lichen
    c = paint(c, base * .22, .7 * step(.5, .85, clouds(n, 4, seed + 5, 5)) * (.4 + .6 * (1 - arch)))
    c = c * (.22 + .78 * step(0, .3, arch))[..., None]
    return Surface(c, h, .84, 0., cm)


def metal(n, base, seed, cm=150., panels=2, rust=.4, rivets=True, bare=False, rough=.42):
    """Painted plates that rust from their edges; bare: without paint."""
    x, y = grid(n, panels, panels)
    wide = cm / panels
    fx, fy = x % 1, y % 1
    edge = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) * wide
    hand = strokes(n, seed)
    c = rgb(base) * (.80 + .34 * hand[..., None])
    seam = step(.25, .6, edge) if panels > 1 else np.ones((n, n))
    h = .5 * seam + .10 * clouds(n, 12, seed + 1, 4)
    chips = step(.60, .63, clouds(n, 14, seed + 2, 6) + .24 * step(5, 0, edge) * (panels > 1))
    dot = np.zeros((n, n))
    if rivets:
        u, v = (np.minimum(f, 1 - f) * wide - 4.5 for f in (fx, fy))
        near = np.minimum(np.hypot(u, (y * 5 % 1 - .5) * wide / 5), np.hypot(v, (x * 5 % 1 - .5) * wide / 5))
        dot = np.sqrt(np.clip(1 - (near / 1.4) ** 2, 0, 1))
        h = h + dot * .6
    sheen = np.full((n, n), 1. if bare else 0.)
    k = clouds(n, 6, seed + 3, 7) + .18 * step(8, 0, edge) * (panels > 1)
    eaten = step(.70 - .16 * rust, .76 - .16 * rust, k) * (rust > 0)
    rusty = mix(rgb((.24, .10, .05)), rgb((.50, .25, .11)), clouds(n, 30, seed + 4, 5)[..., None])
    r = rough + .25 * (clouds(n, 24, seed + 5, 5) - .5) + .10 * (grain(n, seed + 6) - .5)
    if not bare:
        c = mix(c, rgb((.45, .44, .42)) * (.8 + .4 * hand[..., None]), chips[..., None])
        sheen = chips * .9
        h = h - .12 * chips
    c = mix(c, rusty, eaten[..., None])
    c = paint(c, np.array(base) * .2, .5 * (1 - seam))
    return Surface(c, h + eaten * .12 * clouds(n, 70, seed + 7, 3), clamp(mix(r, .92, eaten)), sheen * (1 - eaten), cm)


def cloth(n, a, b, seed, stripes=3, cm=130., threads=150):
    x, y = grid(n, 1., 1.)
    k = step(.47, .53, np.abs((x * stripes) % 1 - .5) * 2)
    u, v = np.sin(x * np.pi * threads), np.sin(y * np.pi * threads)
    knit = np.where((np.floor(x * threads) + np.floor(y * threads)) % 2 == 0, np.abs(u), np.abs(v))
    c = mix(rgb(a), rgb(b), k[..., None]) * (.70 + .34 * knit[..., None]) * (.82 + .30 * clouds(n, 5, seed + 1, 6)[..., None])
    c = paint(c, (.75, .70, .62), .25 * step(.5, .8, clouds(n, 3, seed + 2, 4)))
    fold = np.sin(x * 2 * np.pi * stripes + 2.5 * noise(n, 3, 2, seed)) + .5 * np.sin(x * 4 * np.pi * stripes + 3 * noise(n, 4, 2, seed + 3))
    return Surface(c, .05 * knit + .8 * fold, .92, 0., cm)


def mosaic(n, colours, seed, cm=180., f=40):
    """Small glazed tiles in stars, with gold between."""
    x, y = grid(n, f, f)
    i, j = x.astype(int), y.astype(int)
    u, v = (i % 10) - 4.5, (j % 10) - 4.5
    ring = np.minimum(np.abs(u) + np.abs(v), np.maximum(np.abs(u), np.abs(v)) * 1.45)
    which = (ring * 1.05).astype(int) % len(colours)
    wide = cm / f
    edge = np.minimum(np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1)) * wide
    body = step(.18, .42, edge)
    t = np.random.default_rng(seed).random((f, f, 4))[j, i]
    c = np.array(colours)[which] * (.70 + .5 * t[..., :1]) * (.9 + .2 * clouds(n, 20, seed + 1, 3)[..., None])
    c = mix(rgb((.50, .46, .40)) * (.7 + .5 * clouds(n, 90, seed + 2, 2)[..., None]), c, body[..., None])
    gone = t[..., 1] > .985
    c = np.where(gone[..., None], rgb((.45, .41, .36)), c)
    lean = (t[..., 2] - .5) * (x % 1 - .5) + (t[..., 3] - .5) * (y % 1 - .5)
    return Surface(c, body * .35 * (~gone) + lean * .30, mix(.92, .16 + .2 * clouds(n, 12, seed + 3, 4), body * (~gone)), 0., cm)


def window(n, pane, frame, seed, cm=90.):
    """Dark panes that give back the sky, inside a painted frame."""
    x, y = grid(n, 1., 1.)
    lines = np.minimum.reduce([np.abs(x - .5) - .024, np.abs(y - .36) - .018, np.abs(y - .68) - .018, np.minimum(x, 1 - x) - .05, np.minimum(y, 1 - y) - .035])
    bar = step(.004, -.004, lines)
    dirt = step(.45, .8, clouds(n, 6, seed, 5)) * .5 + .5 * step(.06, .0, lines)
    inner = mix(rgb(np.array(pane) * .12), rgb(np.array(pane) * .30), step(.2, 1., y)[..., None])
    drape = step(.20, .16, np.abs(np.abs(x - .5) - .34)) * (.75 + .25 * np.sin(x * 130))
    inner = paint(inner, (.42, .38, .33), .55 * drape)
    c = mix(paint(inner, (.45, .43, .40), .18 * dirt), planks(n, frame, seed + 1, 3, cm, True, frame).color, bar[..., None])
    swell = noise(n, 3, 4, seed + 2) * .25
    return Surface(c, bar * 2.2 * step(-.0, -.018, lines) + swell * (1 - bar), mix(.05 + .25 * dirt, .6, bar), 0., cm)


def door(n, colour, seed, cm=116.):
    s = planks(n, (.40, .27, .17), seed, 5, cm, True, colour)
    x, y = grid(n, 1., 1.)
    frame = step(.0, .01, np.minimum.reduce([x - .07, .93 - x, y - .05, .97 - y]))
    s.height += (1 - frame) * 2.5
    for k in (.17, .80):
        band = step(.030, .026, np.abs(y - k)) * step(.90, .88, x)
        s.color = paint(s.color, (.10, .095, .10), band)
        bolt = np.sqrt(np.clip(1 - (np.hypot((x * 7 % 1 - .5) / 7, y - k) / .012) ** 2, 0, 1)) * band
        s.height, s.rough, s.metal = s.height + band * .7 + bolt * .8, mix(s.rough, .5, band), mix(s.metal, .9, band)
    ring = step(.010, .006, np.abs(np.hypot(x - .82, y - .52) - .035))
    plate = step(.032, .028, np.abs(x - .82)) * step(.075, .07, np.abs(y - .50))
    for k, h in ((plate, .4), (ring, 1.6)):
        s.color, s.height = paint(s.color, (.72, .52, .24), k), s.height + k * h
        s.rough, s.metal = mix(s.rough, .28, k), mix(s.metal, 1., k)
    s.color = clamp(s.color * (1 - .45 * step(.80, 1., y) * clouds(n, 8, seed + 9, 4))[..., None])
    return s


def painted(picture, seed, cm=130.):
    """A picture of art.py on cloth."""
    n = picture.shape[0]
    weave = cloth(n, (1, 1, 1), (1, 1, 1), seed, 2, cm, 120)
    return Surface(picture * (weave.color / .9), weave.height, .9, 0., cm)


def water(n, base, seed, cm=420.):
    h = 2.2 * clouds(n, 7, seed, 4) + .9 * clouds(n, 20, seed + 1, 3, 14)
    c = rgb(base) * (.8 + .4 * clouds(n, 4, seed + 2, 4)[..., None])
    return Surface(c, h, .05, 0., cm)
