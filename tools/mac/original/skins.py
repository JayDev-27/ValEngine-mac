"""The five collections of this project, for every gun and for the knife. Each has its own materials, pieces sculpted over the gun, pieces
that move by themselves, its own way of being drawn and looked at, and its own sounds.

  Emberveil             black volcanic stone, with heat walking through its cracks and plates that float over it
  Tidal Porcelain       white glaze with cobalt waves, mended with gold; the tide shines and runs along it
  Verdigris Clockwork   old copper and brass, with an open movement whose wheels turn
  Aurora Drift          a dark pearl that changes with the eye, with slivers of light around it
  Paperfold             lacquer and folded paper, with a fan that opens when it is taken out
"""
import math

import numpy as np

from . import core as c
from . import guns
from . import surfaces as S
from .art import cells, clamp, clouds, mix, paint, rgb, step, strokes
from .core import ONE, Out

GLOW, LIT = 32, 64
PLAIN, EMBER, PEARL, TIDE, LACQUER = 1, 2, 3, 4, 5  # the kinds of `finish` in model_shader.h
N, CM = 512, 20.


def add(m, name, s, kind=PLAIN, glow=1., tint=(1., 1., 1.)):
    """Puts a Surface among the materials of a gun."""
    color, normal, mra = s.files()
    alpha = s.alpha is not None
    if alpha:  # how much of it is pearl
        from .art import texture
        color = texture(np.concatenate([s.color, np.maximum(s.alpha, .5)[..., None]], 2))
    places = [m.picture(t) for t in (color, normal, mra)]
    shine = m.picture(S.bc1(s.glow, True)) if s.glow is not None else -1
    m.list.append((name, c.SOLID, places[0], places[1], places[2], tint, (GLOW if s.glow is not None else 0) | kind << 16, (0., 0., 0.), (0., 0., 0.), 1., glow,
                   shine))
    return len(m.list) - 1


# ---- what the guns are made of without a skin
def steel(seed, base, rough, worn=.35, metal=1.):
    n = N
    brush = clouds(n, 100, seed, 3, 4)
    c_ = rgb(base) * (.84 + .26 * brush[..., None] + .10 * clouds(n, 5, seed + 1, 6)[..., None])
    line, _ = cells(n, 7, seed + 2, 1.)
    scratch = step(.010, .0, line + .05 * (clouds(n, 6, seed + 3) - .5)) * step(.55, .7, clouds(n, 6, seed + 4)) * worn
    c_ = paint(c_, np.array(base) * .4 + .45, scratch)
    smudge = clouds(n, 6, seed + 5, 5)
    return S.Surface(c_, .004 * brush - .012 * scratch, clamp(rough + .22 * (smudge - .5) + .10 * (brush - .5) - .1 * scratch), metal, CM)


def polymer(seed, base):
    d, which = cells(N, 60, seed, .7)
    tone = clouds(N, 6, seed + 1, 5)
    return S.Surface(rgb(base) * (.85 + .3 * tone[..., None]), .022 * clamp(d * 3), .58 + .18 * (tone - .5), 0., CM)


def painted(seed, base):
    d, _ = cells(N, 90, seed, .9)
    tone = clouds(N, 5, seed + 1, 6)
    line, _ = cells(N, 5, seed + 2, 1.)
    scratch = step(.008, .0, line + .06 * (clouds(N, 7, seed + 3) - .5)) * step(.58, .72, clouds(N, 5, seed + 4))
    return S.Surface(paint(rgb(base) * (.88 + .22 * tone[..., None]), (.6, .6, .6), scratch), .004 * d - .012 * scratch, .42 + .2 * (tone - .5), .1, CM)


def knit(seed, base):
    s = S.cloth(256, base, base, seed, 1, 6., 44)
    s.height = s.height * .5
    return s


def leather(seed, base):
    d, _ = cells(256, 34, seed, .9)
    return S.Surface(rgb(base) * (.72 + .5 * clouds(256, 8, seed + 1, 5)[..., None]), .05 * clamp(d * 4), .58, 0., 8.)


def common(m, accent, seed=5):
    """The places of the materials that every gun asks for."""
    k = {}
    k["dark"] = add(m, "Dark", steel(seed, (.155, .160, .172), .40, .5, .85))
    k["steel"] = add(m, "Steel", steel(seed + 10, (.50, .51, .53), .30))
    k["polymer"] = add(m, "Polymer", polymer(seed + 20, (.175, .18, .19)))
    k["accent"] = add(m, "Accent", painted(seed + 30, tuple(v ** .55 * .88 for v in accent)))
    hands(m, k, seed)
    return k


def hands(m, k, seed=5):
    """Reticles, gloves and what is the same under any skin."""
    k["black"] = m.add("Inside", (.008, .008, .01), -1, m.surface(0., .9, .1))
    k["glow"] = m.add("Lit", (.10, .95, .80), -1, m.surface(0., .8), options=LIT)
    k["brass"] = add(m, "Brass", steel(seed + 40, (.85, .66, .36), .26, .2))
    k["glove"] = add(m, "Glove", leather(seed + 50, (.155, .16, .17)))
    k["pad"] = add(m, "Pad", polymer(seed + 51, (.28, .30, .32)))
    k["sleeve"] = add(m, "Sleeve", knit(seed + 52, (.17, .24, .33)))
    k["red"] = m.add("Reticle", (1., .10, .07), -1, m.surface(0., .8), options=LIT)
    k["lens"] = m.add("Lens", (.02, .05, .09), -1, m.surface(.6, .12), options=PLAIN << 16)


# ---- the materials of the collections
def emberveil(m):
    def rock(seed, f, heat):
        d, which = cells(N, f, seed, .95)
        d = d + (clouds(N, 24, seed + 1, 5) - .5) * .09
        t = np.random.default_rng(seed + 2).random((f * f, 3))[which]
        flow = clouds(N, 14, seed + 3, 6, 5)
        color = rgb((.085, .078, .082)) * (.6 + .7 * t[..., :1]) * (.7 + .6 * flow[..., None])
        edge = step(.11, .03, d)
        color = paint(color, (.20, .11, .08), edge * .7)
        crack = step(.055, .0, d)
        halo = step(.26, .0, d) ** 2 * .22
        lit = (crack + halo) * heat * step(.30, .55, clouds(N, 4, seed + 4, 4))
        lean = (t[..., 1] - .5) * np.sin(np.arange(N) / N * 2 * np.pi * f)[None] * .05
        h = .17 * clamp(d / .22) ** .5 + .05 * flow + lean
        return S.Surface(color, h, .13 + .26 * flow + .3 * edge, .0, CM, glow=np.repeat(lit[..., None], 3, 2))
    k = dict(polymer=add(m, "Basalt", rock(1, 7, 1.), EMBER, 1.7), dark=add(m, "Obsidian", rock(21, 4, .55), EMBER, 1.4),
             steel=add(m, "Burnt steel", steel(41, (.36, .27, .25), .22)), accent=add(m, "Magma", rock(61, 11, 1.), EMBER, 3.2))
    k["piece"], k["trim"] = k["polymer"], add(m, "Ember", S.Surface(rgb((.9, .30, .06)) * (.5 + clouds(N, 6, 3, 5)[..., None]), .1 * clouds(N, 12, 4), .5, 0., CM,
                                              glow=np.repeat((.35 + .65 * clouds(N, 5, 5, 5))[..., None], 3, 2)), EMBER, 2.2)
    return k


def porcelain(m):
    x, y = S.grid(N, 1., 1.)

    def glaze(seed, waves):
        color = rgb((.90, .90, .88)) * (.95 + .07 * clouds(N, 5, seed, 5)[..., None])
        fine, _ = cells(N, 34, seed + 1, 1.)
        color = paint(color, (.62, .66, .68), step(.030, .0, fine) * .22)
        f, glow = 5, np.zeros((N, N))
        blue = np.zeros((N, N))
        if waves:  # scales of water, each row over the last
            for row in range(-1, f * 2 + 2):
                u = (x * f + .5 * (row % 2)) % 1 - .5
                v = (y * f * 2 - row) / 2
                r = np.hypot(u, v - .5)
                inside = (r < .5) & (v < .5)
                line = np.maximum.reduce([step(.030, .018, np.abs(r - q)) for q in (.47, .36, .25, .14)])
                blue = np.where(inside, line, blue)
                glow = np.where(inside, step(.028, .010, np.abs(r - .25)), glow)
            keep = step(.40, .52, clouds(N, 3, seed + 2, 4))
            blue, glow = blue * keep, glow * keep
        ink = mix(rgb((.03, .12, .46)), rgb((.10, .30, .68)), clouds(N, 16, seed + 3, 4)[..., None])
        color = mix(color, ink, (blue * (.72 + .28 * clouds(N, 30, seed + 4, 3)))[..., None])
        d, _ = cells(N, 3, seed + 5, 1.)
        gold = step(.022, .014, d + .05 * (clouds(N, 14, seed + 6, 4) - .5)) * step(.45, .55, clouds(N, 2, seed + 7, 3))
        color = paint(color, (.88, .64, .28), gold)
        lit = (glow * .9)[..., None] * rgb((.10, .55, 1.)) * (1 - gold[..., None])
        return S.Surface(color, .03 * gold + .004 * blue, mix(.16, .24, gold), gold, CM, glow=lit)
    gold = steel(81, (.90, .68, .34), .20, .2)
    k = dict(polymer=add(m, "Porcelain", glaze(1, True), TIDE, 1.3), dark=add(m, "White glaze", glaze(21, False), TIDE, .0), steel=add(m, "Gold leaf", gold),
             accent=add(m, "Cobalt", S.Surface(rgb((.04, .13, .42)) * (.7 + .6 * clouds(N, 6, 44, 5)[..., None]), 0., .12, 0., CM), LACQUER))
    k["piece"], k["trim"] = k["polymer"], k["steel"]
    return k


def verdigris(m):
    def copper(seed, green, base):
        brush = clouds(N, 80, seed, 3, 5)
        k = step(.62 - green * .26, .72 - green * .2, clouds(N, 5, seed + 1, 7))
        color = rgb(base) * (.75 + .4 * brush[..., None])
        color = paint(color, np.array(base) * .32, .7 * step(.03, .0, np.abs(clouds(N, 5, seed + 1, 7) - (.60 - green * .26))))
        patina = mix(rgb((.16, .40, .36)), rgb((.42, .66, .58)), clouds(N, 26, seed + 2, 5)[..., None])
        color = mix(color, patina, k[..., None])
        # engraved lines, as on the back of a watch
        x, y = S.grid(N, 2., 2.)
        u, v = x % 1 - .5, y % 1 - .5
        r, a = np.hypot(u, v), np.arctan2(v, u)
        cut = step(.10, .0, np.abs(np.sin(r * 46 + .9 * np.cos(a * 12)))) * (r < .46) * (1 - k * .8)
        color = color * (1 - .45 * cut[..., None])
        return S.Surface(color, .03 * k * clouds(N, 60, seed + 3, 3) - .035 * cut + .004 * brush, mix(.26 + .14 * brush, .84, k), 1 - k, CM)
    k = dict(polymer=add(m, "Verdigris", copper(1, 1., (.74, .44, .29))), dark=add(m, "Bronze", copper(21, .25, (.46, .33, .22))),
             steel=add(m, "Silvered steel", steel(41, (.70, .69, .66), .20)), accent=add(m, "Brass plate", copper(61, .0, (.86, .66, .34))))
    k["piece"], k["trim"] = k["accent"], k["accent"]
    k["jewel"] = m.add("Ruby", (.75, .02, .06), -1, m.surface(0., .08), options=LACQUER << 16)
    return k


def aurora(m):
    def pearl(seed, much):
        veil = clouds(N, 3, seed, 7, 2)
        bands = .5 + .5 * np.sin(veil * 26)
        color = mix(rgb((.045, .05, .10)), rgb((.13, .08, .22)), veil[..., None])
        star = np.random.default_rng(seed + 1).random((N, N)) > .9993
        star = clamp(star + .5 * (np.roll(star, 1, 0) | np.roll(star, 1, 1) | np.roll(star, -1, 0) | np.roll(star, -1, 1)))
        lit = (step(.80, 1., bands) * .30 * much + star * .8)[..., None] * np.ones(3)
        return S.Surface(color, .006 * bands, .17 + .12 * veil, .35, CM, glow=lit, alpha=.55 + .4 * bands * much)
    k = dict(polymer=add(m, "Night pearl", pearl(3, 1.), PEARL, 1.5), dark=add(m, "Night", pearl(23, .3), PEARL, .9),
             steel=add(m, "Moon silver", steel(41, (.74, .76, .82), .14, .1)))
    light = S.Surface(np.ones((N, N, 3)) * .5, 0., .1, .0, CM, glow=np.ones((N, N, 3)) * (.35 + .65 * clouds(N, 5, 9, 4)[..., None]), alpha=np.ones((N, N)))
    k["accent"] = k["trim"] = add(m, "Aurora", light, PEARL, 1.5)
    k["piece"] = k["accent"]
    return k


def paperfold(m):
    def paper(seed, base, ink, pattern):
        fibre = clouds(N, 110, seed, 2, 9) * .5 + clouds(N, 9, seed + 1, 2, 110) * .5
        color = rgb(base) * (.88 + .18 * fibre[..., None])
        x, y = S.grid(N, 4., 4.)
        u, v = x % 1, y % 1
        tri = np.minimum.reduce([np.abs(u - v), np.abs(u + v - 1), np.minimum(u, 1 - u), np.minimum(v, 1 - v)])
        which = (u > v).astype(int) + 2 * (u + v > 1)
        slope = np.choose(which, [v, 1 - u, u, 1 - v])
        if pattern:
            part = np.random.default_rng(seed + 2).random((4, 4, 4))[y.astype(int) % 4, x.astype(int) % 4, which] > .66
            color = mix(color, rgb(ink) * (.9 + .15 * fibre[..., None]), (part * step(.0, .012, tri))[..., None])
            color = paint(color, (.86, .66, .32), step(.016, .009, tri))
        return S.Surface(color, .13 * slope * bool(pattern) + .006 * fibre, .78, 0., CM)

    def lacquer(seed, base):
        flake = (np.random.default_rng(seed).random((N, N)) > .996) * step(.45, .6, clouds(N, 4, seed + 1, 5))
        flake = clamp(flake + np.roll(flake, 1, 0) + np.roll(flake, 1, 1))
        color = paint(rgb(base) * (.85 + .25 * clouds(N, 4, seed + 2, 5)[..., None]), (.90, .68, .30), flake)
        return S.Surface(color, 0., mix(.24, .3, flake), flake, CM)
    k = dict(polymer=add(m, "Vermilion lacquer", lacquer(1, (.60, .085, .05)), LACQUER), dark=add(m, "Black lacquer", lacquer(21, (.05, .045, .05)), LACQUER),
             steel=add(m, "Pale gold", steel(41, (.88, .74, .48), .22, .15)), accent=add(m, "Folded paper", paper(61, (.90, .86, .77), (.68, .12, .08), True)))
    k["piece"], k["trim"] = k["accent"], k["steel"]
    return k


# ---- pieces over the gun
def span(g):
    """Where the front and the top of each gun are free: x from, x to, height of the middle, half of the width, top."""
    kind, n = g.p.get("kind"), g.p.get("barrel", g.p.get("slide", 16))
    return {"pistol": (4., n - 2., 4., 1.75 if g.p.get("heavy") else 1.5, 5.0), "revolver": (10., n + 4., 4.6, 1.2, 6.2), "smg": (13., 24., 4.3, 1.9, 6.4),
            "rifle": (17., 35., 4.6, 2.05, 6.9), "bullpup": (17., 29., 4.4, 2.1, 6.6), "pump": (4., 15., 3.6, 1.8, 6.2), "lever": (16., 36., 3.6, 1.75, 5.6),
            "double": (16., 36., 3.6, 1.75, 6.), "sniper": (16., 36., 3.6, 1.75, 5.7), "sawed": (9., 20., 2.8, 2., 5.), "auto_shotgun": (17., 31., 4.6, 2.2, 7.),
            "lmg": (24., 37., 5., 2.4, 7.6)}.get(kind, (0., 14., 10., 1.2, 20.))


def plate(g, bone, material, y, outline, thick=.5, bevel=.18):
    g.on(bone, material).side(outline, *sorted((y, y + math.copysign(thick, y))), bevel)


def sliver(m, a, b, wide, up=(0., 0., 1.)):
    """A long crystal from a to b."""
    d = c.unit(c.sub(b, a))
    u = c.unit(c.cross(d, up))
    v = c.cross(u, d)
    mid = c.lerp(a, b, .32)
    ring = [c.add(mid, c.add(c.mul(u, wide * math.cos(t)), c.mul(v, wide * .62 * math.sin(t)))) for t in (k * math.pi * 2 / 5 for k in range(5))]
    centre = c.lerp(a, b, .5)
    for k in range(5):
        p, q = ring[k], ring[(k + 1) % 5]
        for t in ((a, p, q), (b, q, p)):
            n = c.cross(c.sub(t[1], t[0]), c.sub(t[2], t[0]))
            m.face(t if c.dot(n, c.sub(t[0], centre)) > 0 else (t[0], t[2], t[1]))


def gear(m, x, y, z, r, teeth, thick, hole):
    """A wheel that turns around y."""
    step_, out = 2 * math.pi / teeth, math.copysign(1, y)
    ring = []
    for k in range(teeth):
        for t, e in ((.0, r * .86), (.16, r), (.42, r), (.58, r * .86)):
            a = (k + t) * step_
            ring.append((math.cos(a) * e, math.sin(a) * e))
    n = len(ring)
    for side in (y, y + out * thick):
        facing = out if side != y else -out
        for k in range(n):
            a, b = ring[k], ring[(k + 1) % n]
            ia, ib = (c.mul((*v, 0.), hole / math.hypot(*v)) for v in (a, b))
            f = [(x + v[0], side, z + v[1]) for v in (ia, a, b, ib)]
            m.face(f if facing < 0 else f[::-1])
    for k in range(n):
        a, b = ring[k], ring[(k + 1) % n]
        f = [(x + a[0], y, z + a[1]), (x + a[0], y + out * thick, z + a[1]), (x + b[0], y + out * thick, z + b[1]), (x + b[0], y, z + b[1])]
        m.face(f if out > 0 else f[::-1])
    for k in range(3):  # spokes
        a = k * math.pi / 3
        u, w = (math.cos(a), math.sin(a)), (-math.sin(a) * r * .09, math.cos(a) * r * .09)
        f = [(x + u[0] * s * hole * 1.02 + w[0] * q, z + u[1] * s * hole * 1.02 + w[1] * q) for s, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        m.side(f, *sorted((y + out * thick * .2, y + out * thick * .8)))


class Dress:
    """What a collection puts over a gun, and how it moves."""

    def __init__(self, g, which):
        self.g, self.k, self.which = g, g.paint, which
        self.bones, self.spin = {}, {}  # name: (centre, kind, number); name: turns in each lap of the idle
        self.knife = g.left_style == "free"
        getattr(self, which)(*span(g))

    def bone(self, name, at, kind, number=0, parent="Root"):
        self.g.mark(name, at, parent)
        self.bones[name] = (at, kind, number)
        return name

    def carrier(self):
        return "Slide" if self.g.p.get("kind") == "pistol" else "Root"

    def emberveil(self, a, b, z, w, top):
        g, k = self.g, self.k
        if self.knife:
            for q in range(5):
                n = self.bone(f"Shard{q}", (-2.2, 0., 8. + q * 2.6), "float", q)
                sliver(g.on(n, k.piece if q % 2 else k.trim), (-1.9, 0., 6.4 + q * 2.6), (-3.9 - .3 * q, 0., 9.6 + q * 2.6), .55, (0., 1., 0.))
            return
        n = 4
        long = (b - a) / n
        for side in (-1, 1):
            for q in range(n):
                x = a + long * q
                name = self.bone(f"Plate{q}{'R' if side > 0 else 'L'}", (x + long / 2, side * w, z), "float", q * 2 + (side > 0), self.carrier())
                lift = .3 * (q % 2)
                plate(g, name, k.piece, side * (w + .32), [(x + .25, z - 1.3 + lift), (x + long * .78, z - 1.5 + lift), (x + long * .98, z - .1), (x + long * .74, z + 1.2 + lift),
                                                            (x + .1, z + .9)], .42, .16)
                g.on(self.carrier(), k.trim).side([(x + .3, z - .8), (x + long * .85, z - .8), (x + long * .85, z + .7), (x + .3, z + .7)], side * (w - .1), side * (w + .14), .05)
        for q in range(3):
            x = b - 1.5 - q * (b - a) * .24
            name = self.bone(f"Horn{q}", (x, 0, z - 2), "float", q + 9, self.carrier())
            if g.p["kind"] not in ("pistol", "pump"):
                sliver(g.on(name, k.piece), (x, 0., z - 1.6), (x + 3.4, 0., z - 4.3 + .5 * q), .62)

    def porcelain(self, a, b, z, w, top):
        g, k = self.g, self.k
        if self.knife:
            g.on("Root", k.trim).tube((0, 0, 5.1), (.1, 0, 5.9), 1.7, 1.5, 24)
            for q in range(3):
                g.on("Root", k.trim).tube((0, 0, -5.8 + q * 4.4), (0, 0, -5.2 + q * 4.4), 1.62, 1.62, 20)
            return
        where = self.carrier()
        for x in (a + .6, (a + b) / 2, b - 1.):  # rings of gold
            m = g.on(where, k.trim)
            h = 1.55 if g.p["kind"] in ("pistol", "revolver", "lever", "double", "sniper", "sawed", "pump") else 2.3
            m.side([(x, z - h), (x + .7, z - h), (x + .7, z + h * .78), (x, z + h * .78)], -w - .16, w + .16, .14)
        for side in (-1, 1):  # a wave that rolls along each side
            for q in range(3):
                x, r = a + (b - a) * (.10 + .30 * q), (b - a) * .15
                pts = [(x + r * .9 * (t / 9) * 2, z - .9 + 1.9 * math.sin(math.pi * (t / 9) ** .8)) for t in range(10)]
                name = self.bone(f"Wave{q}{'R' if side > 0 else 'L'}", (x + r, side * w, z), "wave", q, where)
                for t in range(9):
                    p, n = pts[t], pts[t + 1]
                    g.on(name, k.accent).side([(p[0], z - .9), (n[0], z - .9), (n[0], n[1]), (p[0], p[1])], side * (w + .02), side * (w + .34 + .22 * math.sin(math.pi * t / 9)), 0.)
                    g.on(name, k.trim).tube((p[0], side * (w + .36), p[1]), (n[0], side * (w + .36), n[1]), .13, .13, 8)

    def verdigris(self, a, b, z, w, top):
        g, k = self.g, self.k
        if self.knife:
            sets, where = [(0., -1.25, 7.2, 1.7, 14), (.3, -1.25, 10., 1.25, 10), (0., 1.25, 7.2, 1.7, 14), (.3, 1.25, 10., 1.25, 10)], "Root"
        else:
            where = self.carrier()
            r = 1.55 if w < 1.8 else 2.0
            x = a + r + .6
            sets = []
            for side in (-1, 1):
                sets += [(x, side * (w + .22), z, r, 16), (x + r * 1.66, side * (w + .30), z + r * .25, r * .74, 12), (x + r * 2.9, side * (w + .22), z - r * .22, r * .62, 10)]
        turn = 1
        for q, (x, y, h, r, teeth) in enumerate(sets):
            name = self.bone(f"Gear{q}", (x, y, h), "turn", 0, where)
            self.spin[name] = turn * 32 / teeth
            turn = -turn
            gear(g.on(name, (k.trim, k.steel, k.trim)[q % 3]), x, y, h, r, teeth, .34, r * .62)
            out = math.copysign(1, y)
            g.on(where, k.dark).tube((x, y - out * .28, h), (x, y - out * .02, h), r * 1.1, r * 1.1, 26)
            g.on(name, k.steel).tube((x, y, h), (x, y + out * .5, h), r * .2, r * .17, 12)
            g.on(where, k.jewel).blob((x, y + out * .5, h), (r * .13, .12, r * .13), sides=10, rows=6)
        if not self.knife:
            for q in range(7):
                x = a + 1 + q * (b - a - 2) / 6
                for side in (-1, 1):
                    g.on(where, k.trim).blob((x, side * (w + .05), z - 1.45), (.24, .16, .24), sides=10, rows=6)

    def aurora(self, a, b, z, w, top):
        g, k = self.g, self.k
        if self.knife:
            for q in range(6):
                t = q * math.pi / 3
                at = (math.cos(t) * 2.9 + .3, math.sin(t) * 2.9, 6.4)
                sliver(g.on(self.bone(f"Sliver{q}", at, "orbit", q), k.piece), (*at[:2], at[2] - 1.1), (*at[:2], at[2] + 1.9), .34, (1., 0., 0.))
            return
        where = self.carrier()
        for side in (-1, 1):
            for q in range(5):
                x = a + 1. + (b - a - 3) * q / 4
                long = 2.6 + 1.6 * math.sin(q * 1.3 + 1)
                y, h = side * (w + .75 + .12 * (q % 2)), z + .5 * math.sin(q * 2.1)
                name = self.bone(f"Sliver{q}{'R' if side > 0 else 'L'}", (x + long / 2, y, h), "drift", q * 2 + (side > 0), where)
                sliver(g.on(name, k.piece if q % 2 else k.steel), (x, y, h), (x + long, y + side * .1, h + .15), .30 + .07 * (q % 3))
            g.on(where, k.accent).box((a + .5, side * w - .06, z - 1.05), (b - 1, side * w + .06, z - .85), .03)

    def paperfold(self, a, b, z, w, top):
        g, k = self.g, self.k
        where = self.carrier()
        if self.knife:
            at, size = (-1.6, 0., 5.), 5.2
            for q in range(6):
                name = self.bone(f"Fan{q}", at, "blade", q)
                m = g.on(name, k.piece)
                m.side([at[::2], (at[0] - size, at[2] + .9), (at[0] - size * 1.02, at[2] - .1), (at[0] - size, at[2] - .9)], .10 * q - .30, .10 * q - .24)
            return
        for side in (-1, 1):
            at = (a + 1.2, side * (w + .18), z - .6)
            size = min(8.5, (b - a) * .72)
            for q in range(6):  # a fan on each side: closed, its blades lie along the gun
                name = self.bone(f"Fan{q}{'R' if side > 0 else 'L'}", at, "blade", q, where)
                y = at[1] + side * .07 * q
                wide = size * .125
                g.on(name, k.piece).side([(at[0], at[2]), (at[0] + size, at[2] - wide), (at[0] + size * 1.03, at[2]), (at[0] + size, at[2] + wide)], y, y + side * .05)
                g.on(name, k.trim).side([(at[0] + size * .93, at[2] - wide * .95), (at[0] + size, at[2] - wide), (at[0] + size * 1.03, at[2]), (at[0] + size, at[2] + wide),
                                         (at[0] + size * .93, at[2] + wide * .95)], y - side * .01, y + side * .07)
            g.on(where, k.trim).tube((at[0], side * w, at[2]), (at[0], at[1] + side * .62, at[2]), .5, .42, 14)
        # cranes' wings at the back of the sight or of the slide
        x = a - 2.
        for side in (-1, 1):
            name = self.bone(f"Wing{'R' if side > 0 else 'L'}", (x, side * w, z + .6), "wing", 0, where)
            m = g.on(name, k.piece)
            p = [(x + 1.8, side * w, z + .5), (x - 1.2, side * (w + .35), z + 1.9), (x - 3.6, side * (w + .7), z + 2.3), (x - 1.4, side * (w + .3), z + .1)]
            for t in ((p[0], p[1], p[3]), (p[1], p[2], p[3])):
                m.face(t)
                m.face(t[::-1])

    # ---- its movements
    def moves(self, action, t, total):
        """Where its own pieces are at the time t of an action, over their rest."""
        out, lap = {}, 2 * math.pi * t / total if action == "parado" else 2 * math.pi * t / 3.2
        k = t / total
        show = math.sin(math.pi * min(1, k * 1.0)) ** .6 if action in ("equipar", "inspecionar") else 0.
        if action == "equipar":
            show = 1 - c.smooth((k - .35) / .6)
        for name, (at, kind, q) in self.bones.items():
            side = math.copysign(1, at[1]) if abs(at[1]) > .01 else 0
            if kind == "float":
                s = math.sin(lap + q * 1.7)
                away = .10 + .10 * s + 1.5 * show
                out[name] = (c.turn((1., .3, .2), 3 * s + 16 * show * (1 if q % 2 else -1)), (-.5 * show if not self.knife else -away, side * away, .5 * show * math.sin(q * 2.)))
            elif kind == "wave":
                out[name] = (ONE, (.35 * math.sin(lap - q * 1.2), 0., .16 * math.sin(lap * 2 - q)))
            elif kind == "turn":
                fast = 1 if action == "parado" else 1 + 2 * show
                turns = self.spin[name] * (1 if action == "parado" else t / 3.2 * fast)
                out[name] = (c.turn(c.Y, 360 * (turns * (t / total if action == "parado" else 1))), (0., 0., 0.))
            elif kind == "orbit":
                a = lap / 6 * 1 + 2 * math.pi * show
                r = math.hypot(*at[:2])
                b = math.atan2(at[1], at[0]) + a
                out[name] = (c.turn(c.Z, math.degrees(a)), (r * math.cos(b) * (1 + .5 * show) - at[0], r * math.sin(b) * (1 + .5 * show) - at[1], .35 * math.sin(lap + q) + 5 * show * math.sin(q * 1.1) ** 2))
            elif kind == "drift":
                s = math.sin(lap + q * 1.1)
                swirl = 2 * math.pi * c.smooth(k) if show else 0.
                r = 2.6 * show
                out[name] = (c.turn(c.X, 25 * s + 220 * show), (.45 * s, side * (.12 + .12 * s + r * (.5 + .5 * math.cos(swirl))), .2 * math.cos(lap + q) + r * math.sin(swirl + q)))
            elif kind == "blade":
                spread = 14 if self.knife else 19
                open_ = (.10 + .05 * math.sin(lap)) + (.95 * show)
                out[name] = (c.turn(c.Y, (-1 if not self.knife else 1) * open_ * spread * (q - (2.5 if self.knife else 0))), (0., 0., 0.))
            elif kind == "wing":
                out[name] = (c.turn(c.X, side * -(8 * math.sin(lap * 2) + 30 * show)), (0., 0., 0.))
        return out


# ---- how it is taken out and looked at; the pieces move with it
POSES = {
    "emberveil": ([(0, -9., 2., -26., 0., 75., 0.), (.38, 2., -1., 3.5, -12., 8., 4.), (.62, 1., 0., 1., 5., -2., 0.)],
                  [(0, 0, 0, 0, 0, 0, 0), (.16, 4., -7., 4.5, -42., 16., -44.), (.40, 4., -8., 5., -55., 22., -50.), (.55, 3., -8., 5.5, 30., 4., 10.), (.80, 2., -9., 4., 62., 12., 30.)]),
    "porcelain": ([(0, -4., 5., -25., 60., -30., 20.), (.40, 0., -1., 2.5, 8., 8., -3.), (.65, 0., 0., .6, -3., 1., 0.)],
                  [(0, 0, 0, 0, 0, 0, 0), (.20, 3., -6., 3., -30., 14., -36.), (.45, 3., -6., 4.5, -48., 8., -46.), (.62, 2., -9., 4.5, 44., 14., 22.), (.84, 2., -9., 4., 64., 8., 30.)]),
    "verdigris": ([(0, -7., 3., -24., -25., -45., 10.), (.32, 1., -2., 3., 18., 10., -4.), (.50, 0., 0., 0., -10., -3., 2.), (.66, 0., 0., .8, 3., 1., 0.)],
                  [(0, 0, 0, 0, 0, 0, 0), (.18, 5., -7., 4., -50., 10., -48.), (.48, 5.5, -7., 4.5, -52., 12., -50.), (.64, 2., -9., 5., 58., 10., 26.), (.84, 2.5, -9., 5., 62., 12., 29.)]),
    "aurora": ([(0, -5., 0., -22., 0., 40., 0.), (.42, 0., -2., 5., -6., 12., 0.), (.70, 0., 0., 1.5, 2., 3., 0.)],
               [(0, 0, 0, 0, 0, 0, 0), (.22, 4., -8., 6., -20., 10., -50.), (.50, 4., -9., 7., -60., 6., -40.), (.70, 3., -9., 6., 40., 10., 20.), (.86, 3., -9., 5., 58., 8., 28.)]),
    "paperfold": ([(0, -6., 6., -24., -50., -25., 25.), (.30, 1., -3., 4., 22., 12., -12.), (.55, 1., -1., 2., -8., 4., 4.)],
                  [(0, 0, 0, 0, 0, 0, 0), (.18, 4., -7., 4., -38., 12., -46.), (.44, 4., -7., 5., -42., 10., -50.), (.60, 3., -9., 6., 50., 18., 24.), (.84, 2., -9., 4.5, 60., 10., 30.)]),
}


def clips(g, arms, dress, stats, events):
    """The movements of the gun, with those of its pieces in them; the arms only change when it is taken out or looked at."""
    draw, look = POSES[dress.which]
    out = []
    total = {"equipar": stats["equipar"][0], "inspecionar": 4.4}
    for k in guns.clips(g, arms, stats, events):
        own = k.name in total and not dress.knife
        if k.model == 0 and not own:
            continue
        seconds = total[k.name] if own else k.seconds
        n = max(len(k.frames), round(seconds * 30) + 1)
        if k.name == "parado":
            seconds, n = 3.2, 97
        frames = []
        if own and k.model == 0:
            keys = [(a * seconds, *v) for a, *v in (draw if k.name == "equipar" else look)] + [(seconds, *guns.STILL)]
            frames = guns.film(arms, seconds, gun=keys, count=n)[0]
        else:
            for q in range(n):
                t = seconds * q / (n - 1)
                here = g.still if own else sample(k.frames, q / (n - 1))
                moves = g.skeleton.moved(**dress.moves(k.name, t, seconds))
                rest = g.still
                frames.append([m if name in dress.bones else h for m, h, name in zip(moves, here, g.skeleton.names)])
                del rest
        sounds = k.sounds
        if k.model == 0 and k.name == "inspecionar":
            sounds = ((.15, events["show"]),)
        out.append(guns.Clip(k.name, k.model, seconds, frames, k.loop, k.enters, k.exits, sounds, k.banners))
    return out


def sample(frames, k):
    x = k * (len(frames) - 1)
    i = min(int(x), len(frames) - 2)
    return [(c.slerp(a[0], b[0], x - i), c.lerp(a[1], b[1], x - i), a[2]) for a, b in zip(frames[i], frames[i + 1])]


# ---- sounds
VOICES = {  # notes that come with the shot, and how the notes of the kills are made
    "emberveil": ((96, 143), .10, lambda f, t: c.mixed((c.tone(t, f * .5, .16), .9, 0), (c.fade(c.low(c.noise(t, int(f)), lambda s: 2600 * math.exp(-s * 9) + 200, 2), .13), 1.6, 0), (c.tone(t, f, .09), .4, 0))),
    "porcelain": ((1760, 2637), .06, lambda f, t: c.mixed((c.tone(t, f * 2, .20), .7, 0), (c.tone(t, f * 5.41, .07), .35, 0), (c.tone(t, f * 8.9, .03), .2, 0))),
    "verdigris": ((820, 1310), .03, lambda f, t: c.mixed((c.tone(t, f * 2, .16), .6, 0), (c.tone(t, f * 6.3, .05), .3, 0), *((c.click(int(f) + q, 2600, .006, .05), .5, .035 * q) for q in range(4)))),
    "aurora": ((660, 990), .14, lambda f, t: c.mixed((c.tone(t, lambda s: f * 2 * (1 + .01 * math.sin(s * 38)), .24, ), .6, 0), (c.tone(t, f * 3, .20), .35, .03), (c.tone(t, f * 4, .16), .25, .06))),
    "paperfold": ((210, 420), .03, lambda f, t: c.mixed((c.tone(t, f, .12), .8, 0), (c.tone(t, f * 2.76, .05), .45, 0), (c.fade(c.high(c.noise(.06, int(f)), 2200), .012), .9, 0))),
}


def write_sounds(o, g, which, seed):
    """The common ones with the voice of the collection over them, and five notes that climb with the kills."""
    common_ = Out()
    places = guns.write_sounds(common_, g, seed)
    notes, tail, voice = VOICES[which]
    extra = [("show", [c.pcm(c.mixed(*((voice(f, .7), .6, .09 * q) for q, f in enumerate((392, 494, 587)))), .35)])]
    extra += [(f"kill{q}", [c.pcm(voice(f, .9), .55)]) for q, f in enumerate((392, 440, 494, 587, 784))]
    if g.p:
        boom, quiet = g.p["boom"], g.p.get("quiet", False)
        sounds = []
        for q in range(3):
            s = guns.shot_samples(boom, quiet, seed * 10 + q + 400)
            top = max(abs(v) for v in s)
            sung = c.mixed(*((c.tone(tail * 4, f * (1 + .012 * q), tail), .5 / (1 + e), 0) for e, f in enumerate(notes)))
            sounds.append(c.pcm(c.mixed((s, 1 / top, 0), (sung, .42, .002), (voice(notes[0], .3), .16, .004)), .62 if quiet else .92, 1.25))
        extra.append(("shot2", sounds))
    n = int.from_bytes(common_[:4], "little")
    o.i(n + len(extra))
    o += common_[4:]
    for q, (name, sounds) in enumerate(extra):
        c.write_event(o, f"Original_{which}_{g.name}_{name}", sounds)
        places[name] = n + q
    return places


COLLECTIONS = {  # which: name, quality, and its materials
    "emberveil": ("Emberveil", "4", emberveil), "porcelain": ("Tidal Porcelain", "3", porcelain), "verdigris": ("Verdigris Clockwork", "3", verdigris),
    "aurora": ("Aurora Drift", "4", aurora), "paperfold": ("Paperfold", "2", paperfold),
}


# the colour of the fire that leaves the barrel
FLASH = {"emberveil": (1., .42, .14), "porcelain": (.45, .78, 1.), "verdigris": (.50, 1., .74), "aurora": (.70, .55, 1.), "paperfold": (1., .84, .58)}


def dressed(name, which, seed=0):
    g = guns.Gun(name, guns.Paint((.1, .4, .45), None, COLLECTIONS[which][2]))
    (guns.knife if name == "Knife" else guns.SHAPES[g.p["kind"]])(g)
    return g, Dress(g, which)


def skin_file(name, which, stats, seed):
    g, dress = dressed(name, which)
    if name != "Knife":
        guns.marks(g)
    g.still = g.skeleton.moved()
    arms = guns.Arms(g)
    fx = guns.effects(g, True, colour=FLASH[which])
    o = Out(b"TRAt")
    g.paint.m.write(o)
    o.i(-1)  # no portrait
    o.i(0)  # no arms
    c.write_model(o, g.skeleton, g.mesh)
    o.i(0)
    guns.write_pieces(o, g, stats)
    guns.write_ammunition(o, g)
    o.i(0)  # layers
    fx.write(o)
    o.i(1, 0, 0)  # one state, never rolled, and nothing that changes its materials
    sounds = Out()
    events = write_sounds(sounds, g, which, seed)
    list_ = clips(g, arms, dress, stats, events)
    o.i(len(list_))
    for k in list_:
        k.write(o)
    o.i(*((events["shot2"],) * 3 if "shot2" in events else (-1, -1, -1)))
    o.i(5, *(events[f"kill{q}"] for q in range(5)))
    o.i(0, 0, 0)  # sounds of effects, lines and voices
    o += sounds
    o.i(0, 0, 0, 0)  # joined, spins, loose pieces, extras
    if name == "Knife":
        o.i(3, 0)
    return bytes(o)


def skins_list(name):
    """<weapon>.skins: the name, what it is known by, and its quality."""
    return "".join(f"{title} {name}\tOriginal/{name}_{which}\t{level}\n" for which, (title, level, _) in COLLECTIONS.items())
