"""The arenas of this project. Each starts from a floor plan drawn by hand, below; the builder raises the town over it, dresses the
fronts and bakes the soft shade into the colour of each corner. Needs numpy.

Plan, in cells of four metres (rows go along y, columns along x):
  0 1 2   floor, by level        > < v ^  stairs, toward the side they climb      ~  water       =  bridge
  A-H     buildings, by style    n  covered passage   c crates   t tree   f centrepiece   l stall   s low wall   o columns
"""
import math
import random

import numpy as np

from . import art
from . import surfaces as S
from . import core as c
from .core import CLEAR, CUTOUT, SKY, SOLID, Out

CELL, RISE = 400., 160.
CONCRETE, WATER, METAL, WOOD, GLASS = 1, 4, 5, 6, 8
CORNERS = (0, 3, 1, 0, 2, 3, 4, 5, 7, 4, 7, 6, 0, 1, 5, 0, 5, 4, 2, 7, 3, 2, 6, 7, 0, 6, 2, 0, 4, 6, 1, 3, 7, 1, 7, 5)

SALTLANTERN = dict(
    plan=["AAAABBBBCCCCDDDDAAAA",
          "A1111111c0000000t0CA",
          "A1t1AAA11<00BBB0000A",
          "A111AAA1AA00BBB0c00B",
          "B11c111nnn<0000000BB",
          "BB^BBB11AA00l0CCC0AA",
          "B000BBB^BBB000CCC00A",
          "D0c0000000000f00000C",
          "D000CCC0o000000BBB0C",
          "A0l0CCC0DDD0s00BB0cC",
          "A000000cDDD000000v0A",
          "AAB=BB~~~~~~=~~AA1AA",
          "B00000BB0000000A111B",
          "B0c000000c000t0>1t1B",
          "B00CC0000000000A111B",
          "BBBBBBDDDDDDCCCCAAAA"],
    sun=(-.62, .42, .46), sun_colour=(4.6, 2.35, 1.05), indirect=(1., 1., 1.), exposure=1.25,
    fog=(6e-6, .0009, 0., 2600., .80, .42, .34, .55),
    sky_light=(.30, .34, .62), horizon_light=(.95, .58, .42), ground_light=(.16, .11, .09), lamp=26., start=(6, 14, 0), night=.45, flags=0)

SUNQUARRY = dict(
    plan=["EEEEFFFFFEEEEGGGGEEE",
          "E000000E1111111111EE",
          "E0c00000>1c1FF11t1EE",
          "E000GG0EE111FF1111GE",
          "FF0GGG0EEE11111nn1GE",
          "F000000c0E^EEEE^^EEE",
          "F0l00000000000000c0E",
          "E000FFF00o00o00EE00E",
          "E0c0FFF0000f000EE00F",
          "EE00000000000000000F",
          "EEE0EE0o00o00s0FFF0E",
          "G111<00E0c0000lFFF0E",
          "G1t1EE0EEE00EEE0000G",
          "G11111111111111<000G",
          "G11c11EE111c11EE0c0G",
          "GGGGGGEEEEEEEEEFFFFF"],
    sun=(.48, -.42, .77), sun_colour=(3.7, 3.25, 2.55), indirect=(1., 1., 1.), exposure=1.3,
    fog=(4e-6, .0006, 0., 4000., .70, .80, .88, .5),
    sky_light=(.42, .66, 1.05), horizon_light=(.80, .88, .96), ground_light=(.42, .34, .25), lamp=0., start=(8, 9, 0), night=0., flags=1)


class Town:
    """Triangles by place and by material, and what stops the players."""

    def __init__(self, seed, style):
        self.style, self.albedo, self.lights = style, [], []
        self.r = random.Random(seed)
        self.textures, self.materials, self.index = [], [], {}
        self.parts = {}  # (area, material): vertices and triangles
        self.solid = []  # (three corners, surface)
        self.boxes = []  # for the shade
        self.only_players = []
        self.turn = None  # (cos, sin, centre) of what is being placed

    def material(self, name, look=None, mode=SOLID, glow=False, tint=(1., 1., 1.), surface=CONCRETE, lit=True):
        """look: a Surface, or a plain picture."""
        color = normal = mra = -1
        middle = np.array(tint, float)
        if isinstance(look, S.Surface):
            files = look.files()
            color, normal, mra = range(len(self.textures), len(self.textures) + 3)
            self.textures += [art.texture(np.concatenate([look.color, look.alpha[..., None]], 2)) if look.alpha is not None else files[0], *files[1:]]
            middle = middle * ((look.color * .96 + .04) ** 2.2).mean((0, 1))
        elif look is not None:
            color = len(self.textures)
            self.textures.append(art.texture(look))
        up, down = self.style["sky_light"], self.style["ground_light"]
        x = [1., 0., 1., 1., 1., 0., .6, 1., *up, 0., *down, 0., 1., 1., 1., 0.]
        self.index[name] = len(self.materials)
        self.materials.append((name, mode, (color, normal, mra), tint, 262144 if glow else 8388608 if lit else 0, x, surface))
        self.albedo.append(np.zeros(3) if glow or not lit else middle)

    # ---- drawing
    def placed(self, p):
        if not self.turn:
            return p
        co, si, (x, y) = self.turn
        u, v = p[0] - x, p[1] - y
        return (x + u * co - v * si, y + u * si + v * co, p[2])

    def quad(self, material, a, b, d, e, uvs=None, texel=300., fine=80.):
        """Four corners in order, seen from the side of cross(b - a, e - a). Cut in small squares, so the shade has where to stay."""
        a, b, d, e = (self.placed(p) for p in (a, b, d, e))
        n = c.cross(c.sub(b, a), c.sub(e, a))
        if c.size(n) < 1e-3:
            n = c.cross(c.sub(d, b), c.sub(e, b))
            if c.size(n) < 1e-3:
                return
        n = c.unit(n)
        nu = max(1, min(40, round(max(c.size(c.sub(b, a)), c.size(c.sub(d, e))) / fine)))
        nv = max(1, min(40, round(max(c.size(c.sub(e, a)), c.size(c.sub(d, b))) / fine)))
        middle = c.mul(c.add(a, d), .5)
        part = self.parts.setdefault((int(middle[0] // 1600), int(middle[1] // 1600), self.index[material]), ([], []))
        first, flat = len(part[0]), abs(n[2]) > .8
        along = (-n[1], n[0])
        far = math.hypot(*along) or 1
        for j in range(nv + 1):
            for i in range(nu + 1):
                s, t = i / nu, j / nv
                p = c.lerp(c.lerp(a, b, s), c.lerp(e, d, s), t)
                if uvs:
                    uv = c.lerp(c.lerp(uvs[0], uvs[1], s), c.lerp(uvs[3], uvs[2], s), t)
                elif flat:
                    uv = (p[0] / texel, p[1] / texel)
                else:
                    uv = ((p[0] * along[0] + p[1] * along[1]) / far / texel, -p[2] / texel)
                part[0].append((*p, *n, *uv))
        for j in range(nv):
            for i in range(nu):
                k = first + j * (nu + 1) + i
                part[1].extend((k, k + nu + 1, k + 1, k + 1, k + nu + 1, k + nu + 2))

    def box(self, material, lo, hi, top=None, solid=False, texel=300., skip="", surface=None, fine=80.):
        """skip: faces that nobody sees, among x X y Y z Z."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        p = lambda i: ((x0, x1)[i & 1], (y0, y1)[i >> 1 & 1], (z0, z1)[i >> 2])
        for name, f in (("z", (0, 2, 3, 1)), ("Z", (4, 5, 7, 6)), ("y", (0, 1, 5, 4)), ("Y", (3, 2, 6, 7)), ("x", (2, 0, 4, 6)), ("X", (1, 3, 7, 5))):
            if name not in skip:
                self.quad(top if top and name == "Z" else material, *(p(i) for i in f), texel=texel, fine=fine)
        if solid:
            self.block(lo, hi, self.materials[self.index[material]][6] if surface is None else surface)

    def block(self, lo, hi, surface=CONCRETE, players=False, shade=True):
        v = [self.placed(((lo, hi)[i & 1][0], (lo, hi)[i >> 1 & 1][1], (lo, hi)[i >> 2][2])) for i in range(8)]
        q = CORNERS
        for i in range(0, 36, 3):
            (self.only_players if players else self.solid).append(((v[q[i]], v[q[i + 2]], v[q[i + 1]]), surface))
        if shade and not players:
            self.shade(v)

    def shade(self, v):
        xs, ys, zs = zip(*v)
        self.boxes.append((min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)))

    def slope(self, corners, surface=CONCRETE):
        """A flat piece of floor that is not level, for the feet."""
        a, b, d, e = corners
        for t in ((a, b, d), (a, d, e)):
            n = c.cross(c.sub(t[1], t[0]), c.sub(t[2], t[0]))
            self.solid.append(((t[0], t[2], t[1]) if n[2] > 0 else t, surface))

    def round(self, material, x, y, z0, z1, r0, r1=None, sides=16, cap=None, texel=300., tall=80.):
        r1 = r0 if r1 is None else r1
        if material in ("Lantern", "Paper lamp"):
            self.lights.append(((x, y, (z0 + z1) / 2), r0 * (z1 - z0) * (1. if material == "Lantern" else .5), material))
        ring = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides)]
        for k in range(sides):
            a, b = ring[k], ring[(k + 1) % sides]
            u = [2 * math.pi * r0 * s / sides / texel for s in (k, k + 1)]
            self.quad(material, (x + a[0] * r0, y + a[1] * r0, z0), (x + b[0] * r0, y + b[1] * r0, z0), (x + b[0] * r1, y + b[1] * r1, z1),
                      (x + a[0] * r1, y + a[1] * r1, z1), [(u[0], -z0 / texel), (u[1], -z0 / texel), (u[1], -z1 / texel), (u[0], -z1 / texel)], fine=tall)
            if cap is not None and r1 > 0:
                self.quad(cap or material, (x, y, z1), (x + a[0] * r1, y + a[1] * r1, z1), (x + b[0] * r1, y + b[1] * r1, z1), (x, y, z1), texel=texel)

    def picture(self, material, lo, along, out, w, h, off=1.5):
        """A whole picture on a wall: lo is its lower left corner, seen from the front."""
        p = lambda s, t: (lo[0] + along[0] * w * s + out[0] * off, lo[1] + along[1] * w * s + out[1] * off, lo[2] + h * t)
        self.quad(material, p(0, 0), p(1, 0), p(1, 1), p(0, 1), [(0, 1), (1, 1), (1, 0), (0, 0)])

    # ---- soft shade
    def bake(self, style):
        """The light that comes to each corner from the sky, from the lanterns, and back from every wall and floor they touch."""
        low = np.array([min(b[k] for b in self.boxes) for k in range(3)]) - 200
        high = np.array([max(b[k] for b in self.boxes) for k in range(3)]) + 200
        unit, big = 20., 4  # the sides of a small cube, and how many make the ones that remember the light
        shape = np.minimum(np.ceil((high - low) / unit).astype(int) + 1, 700)
        full = np.zeros(shape, bool)
        for b in self.boxes:
            i = np.clip(np.round((np.array(b[:3]) - low) / unit).astype(int), 0, shape - 1)
            j = np.clip(np.round((np.array(b[3:]) - low) / unit).astype(int), 0, shape)
            full[i[0]:max(j[0], i[0] + 1), i[1]:max(j[1], i[1] + 1), i[2]:max(j[2], i[2] + 1)] = True
        keys = list(self.parts)
        ends = np.cumsum([0] + [len(self.parts[k][0]) for k in keys])
        v = np.concatenate([np.array(self.parts[k][0], np.float32) for k in keys])
        p, n = v[:, :3], v[:, 3:6]
        albedo = np.repeat(np.array([self.albedo[k[2]] for k in keys], np.float32), np.diff(ends), 0)
        near = (np.abs(p[:, 0]) < high[0]) & (np.abs(p[:, 1]) < high[1])

        def blocked(at):
            at = np.round((at - low) / unit).astype(np.int32)
            ok = ((at >= 0) & (at < shape)).all(1)
            at = np.clip(at, 0, shape - 1)
            return ok & full[at[:, 0], at[:, 1], at[:, 2]]

        def free(start, d, steps):
            seen = np.ones(len(start), bool)
            for s in steps:
                left = np.flatnonzero(seen)
                seen[left[blocked(start[left] + (d[left] if d.ndim == 2 else d) * (s[left, None] if np.ndim(s) else s))]] = False
            return seen

        # what shines on its own: the sun, seen or not, and each lantern over what is around
        sun = np.array(c.unit(style["sun"]), np.float32)
        toward = np.clip(n @ sun, 0, None)
        start = p + n * 18
        lit_ = np.zeros(len(p), np.float32)
        some = np.flatnonzero((toward > 0) & near)
        lit_[some] = toward[some] * free(start[some], sun, np.geomspace(20, 6000, 34))
        direct = lit_[:, None] * np.array(style["sun_colour"], np.float32)
        lamps = np.zeros((len(p), 3), np.float32)
        for (x, y, z), much, kind in self.lights:
            at = np.array([x, y, z], np.float32)
            d = at - p
            far = np.sqrt((d * d).sum(1))
            some = np.flatnonzero((far < 1100) & (far > 1))
            e = d[some] / far[some, None]
            facing = np.clip((n[some] * e).sum(1) * .8 + .2, 0, None)
            k = much * style["lamp"] * facing / (far[some] ** 2 + 2500) * np.clip(1 - (far[some] / 1100) ** 2, 0, 1)
            go = np.clip(far[some] - 45, 1, None)
            seen = np.ones(len(some), bool)
            for s in np.linspace(.12, 1., 9):
                seen &= ~blocked(start[some] + e * (go * s)[:, None])
            lamps[some] += (k * seen)[:, None] * np.array((1., .56, .22) if kind == "Lantern" else (1., .38, .14), np.float32)

        # rays over the half of the world in front of each corner; each remembers what it touched
        many, r = 56, np.random.default_rng(1)
        h = (np.arange(many) + .5) / many * 2 - 1
        turn = np.pi * (1 + 5 ** .5) * np.arange(many) + r.random() * 6
        rays = np.stack([np.sqrt(1 - h * h) * np.cos(turn), np.sqrt(1 - h * h) * np.sin(turn), h], 1).astype(np.float32)
        steps = np.geomspace(24, 4200, 24)
        cells_ = shape // big + 1
        place = lambda q: (lambda i: (i[:, 0] * cells_[1] + i[:, 1]) * cells_[2] + i[:, 2])(np.clip(((q - low) / unit / big).astype(np.int32), 0, cells_ - 1))
        horizon, zenith = np.array(style["horizon_light"]), np.array(style["sky_light"])
        sky_ = np.zeros((len(p), 3), np.float32)
        weight, touched = np.full(len(p), 1e-6, np.float32), []
        inner = np.flatnonzero(near)
        for d in rays:
            k = n[inner] @ d
            who = inner[k > .02]
            k = k[k > .02]
            at = np.full(len(who), -1, np.int32)
            left = np.arange(len(who))
            for s in steps:
                q = start[who[left]] + d * s
                hit = blocked(q)
                at[left[hit]] = place(q[hit])
                left = left[~hit]
            weight[who] += k
            above = max(0., d[2])
            sky_[who[left]] += k[left, None] * ((horizon + (zenith - horizon) * above ** .5) if d[2] > -.05 else horizon * .35).astype(np.float32)
            got = at >= 0
            touched.append((d, who[got], k[got], at[got]))
        total = int(np.prod(cells_))
        side = [(n * np.array(e)).sum(1) > .5 for e in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        mine = place(p + n * 2)
        back = np.zeros((len(p), 3), np.float32)
        for _ in range(3):
            leaves = albedo * (direct + lamps + (sky_ + back) / weight[:, None])
            kept = []
            for q in side:
                q = q & near
                count = np.bincount(mine[q], minlength=total)
                kept.append(np.stack([np.bincount(mine[q], leaves[q, e], total) / np.maximum(count, 1) for e in range(3)], 1).astype(np.float32))
                mean = leaves[q].mean(0) if q.any() else 0
                kept[-1][count == 0] = mean * .6
            back[:] = 0
            for d, who, k, at in touched:
                for axis in range(3):
                    if abs(d[axis]) > .01:
                        back[who] += (k * d[axis] ** 2)[:, None] * kept[axis * 2 + (1 if d[axis] > 0 else 0)][at]
        light_ = (sky_ + back) / weight[:, None] + lamps
        light_[~near] = horizon
        # colour and strength, as `vs` of scene_shader.h puts them together again
        strong = np.clip(np.ceil(light_.max(1) / 8 * 255), 1, 255)
        code = np.concatenate([np.clip(np.round(light_ / (strong[:, None] / 255 * 8) * 255), 0, 255), strong[:, None]], 1).astype(np.uint32)
        return {k: code[a:b] for k, a, b in zip(keys, ends, ends[1:])}

    def write(self, style, spawns):
        o = Out(b"TRMa")
        s = style["sun"]
        o.f(*c.unit(s), *style["sun_colour"], *style["indirect"])
        f = style["fog"]
        o.f(f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], 0, 0, 0, 0).i(0)
        o.i(len(spawns))
        for x, y, z, yaw in spawns:
            o.f(x, y, z, yaw)
        o.i(len(self.textures))
        for form, srgb, w, h, mips in self.textures:
            o.i(form, srgb, w, h, len(mips))
            for m in mips:
                o.i(len(m))
                o += m
        o.i(len(self.materials))
        for name, mode, pictures, tint, options, _, _ in self.materials:
            o.text(name).i(mode, *pictures).f(*tint).i(-1, -1, -1, options).f(0, 0, 0, 0, 0, 0, 1, 0)
        for m in self.materials:
            o.f(*m[5])
        shade = self.bake(style)
        groups = {}
        for (x, y, m), part in self.parts.items():
            groups.setdefault((x, y), []).append((m, part, shade[x, y, m]))
        o.i(len(groups))
        colours, starts = [], []
        for (x, y), list_ in groups.items():
            n = sum(len(p[0]) for _, p, _ in list_)
            k = sum(len(p[1]) for _, p, _ in list_)
            o.text(f"Area {x} {y}").i(n, k, len(list_))
            v = np.concatenate([np.array(p[0], np.float32) for _, p, _ in list_])
            o += np.concatenate([v, np.zeros((n, 2), np.float32)], 1).astype("<f4").tobytes()
            at, sections, start = 0, [], 0
            for i, (m, p, _) in enumerate(list_):
                o += (np.array(p[1], np.uint32) + at).astype("<u4").tobytes()
                sections.append((i, start, len(p[1])))
                at += len(p[0])
                start += len(p[1])
            for q in sections:
                o.i(*q)
            starts.append(sum(len(q) for q in colours))
            colours += [q for _, _, q in list_]
        all_ = np.concatenate(colours)
        o.i(len(all_))
        o += (all_[:, 0] | all_[:, 1] << 8 | all_[:, 2] << 16 | all_[:, 3] << 24).astype("<u4").tobytes()
        o.i(len(groups))
        for i, list_ in enumerate(groups.values()):
            o.i(i).f(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1).i(len(list_), *(m for m, _, _ in list_))
            o += bytes(self.materials[m][6] for m, _, _ in list_)
            o.i(starts[i], -1, -1).f(*([0.] * 20))
        for list_ in (self.solid, self.only_players, []):
            o.i(len(list_))
            o += np.array([t for t, _ in list_], "<f4").tobytes()
            o += bytes(s for _, s in list_)
        return bytes(o.i(0, 0, 0))


# ---- what stands in the streets
def crate(t, x, y, z, size, yaw=0., material="Crate"):
    t.turn = (math.cos(yaw), math.sin(yaw), (x, y))
    h = size / 2
    t.box(material, (x - h, y - h, z), (x + h, y + h, z + size), solid=True, skip="z", texel=size, surface=WOOD)
    e = size * .09
    for a in (-1, 1):
        for b in (-1, 1):
            t.box("Trim wood", (x + a * h - (e if a > 0 else 1.5), y + b * h - (e if b > 0 else 1.5), z), (x + a * h + (1.5 if a > 0 else e), y + b * h + (1.5 if b > 0 else e), z + size + 1.5), skip="z", texel=90)
    for q in (0, size - e):
        for b in (-1, 1):
            t.box("Trim wood", (x - h, y + b * h - 1.6, z + q), (x + h, y + b * h + 1.6, z + q + e), texel=90)
            t.box("Trim wood", (x + b * h - 1.6, y - h, z + q), (x + b * h + 1.6, y + h, z + q + e), texel=90)
    t.turn = None


def barrel(t, x, y, z):
    for a, b, r0, r1 in ((0, 32, 31, 38), (32, 68, 38, 38), (68, 100, 38, 31)):
        t.round("Crate", x, y, z + a, z + b, r0, r1, 14, "Crate", 90)
    for h in (12, 32, 66, 86):
        t.round("Iron", x, y, z + h, z + h + 5, 36.5 if h in (12, 86) else 39.5, None, 14, "Iron")
    t.block((x - 32, y - 32, z), (x + 32, y + 32, z + 100), WOOD)


def crates(t, x, y, z):
    r = t.r
    side, turn = r.choice((-1, 1)), r.uniform(-.12, .12)
    crate(t, x + 62 * side, y - 55, z, 120, turn)
    crate(t, x - 66 * side, y - 48, z, 120, -turn * 1.5)
    crate(t, x + 58 * side, y - 50, z + 120, 92, .35)
    crate(t, x + 52 * side, y + 74, z, 100, .1)
    barrel(t, x - 78 * side, y + 66, z)
    barrel(t, x - 5 * side, y + 96, z)


def lamp(t, x, y, z):
    t.round("Iron", x, y, z, z + 22, 17, 13, 10, "")
    t.round("Iron", x, y, z + 22, z + 330, 6, 4.5, 8)
    t.round("Iron", x, y, z + 326, z + 336, 5, 20, 8, "")
    t.round("Lantern", x, y, z + 336, z + 384, 15, 19, 8)
    t.round("Iron", x, y, z + 384, z + 408, 25, 3, 8, "")
    t.block((x - 9, y - 9, z), (x + 9, y + 9, z + 330), METAL, shade=False)


def tree(t, x, y, z):
    r = t.r
    t.round("Trim", x, y, z, z + 58, 118, 112, 12, "Earth", 200)
    t.round("Stone", x, y, z + 50, z + 64, 124, 124, 12)
    for k in range(12):
        a, b = (2 * math.pi * q / 12 for q in (k, k + 1))
        p = lambda q, d, h: (x + math.cos(q) * d, y + math.sin(q) * d, z + h)
        t.quad("Stone", p(a, 100, 64), p(a, 124, 64), p(b, 124, 64), p(b, 100, 64))
    t.block((x - 105, y - 105, z), (x + 105, y + 105, z + 64))
    lean = (r.uniform(-30, 30), r.uniform(-30, 30))
    last = (x, y, z + 40, 24)
    for k in range(1, 5):
        q = (x + lean[0] * (k / 4) ** 1.5 + r.uniform(-6, 6), y + lean[1] * (k / 4) ** 1.5 + r.uniform(-6, 6), z + 40 + 72 * k, 24 - k * 3)
        ring = [2 * math.pi * s / 9 for s in range(10)]
        for s in range(9):
            e = [(u[0] + math.cos(ring[w]) * u[3], u[1] + math.sin(ring[w]) * u[3], u[2]) for u, w in ((last, s), (last, s + 1), (q, s + 1), (q, s))]
            t.quad("Bark", *e, [(s / 3, k), (s / 3 + .33, k), (s / 3 + .33, k - 1), (s / 3, k - 1)])
        last = q
    t.block((x - 16, y - 16, z + 60), (x + 16, y + 16, z + 320), WOOD)
    cx, cy, cz = last[:3]
    for _ in range(30):
        u, v = r.uniform(0, 6.283), r.uniform(-.5, 1)
        d = math.sqrt(1 - v * v) * r.uniform(60, 135)
        p = (cx + math.cos(u) * d, cy + math.sin(u) * d, cz + 62 + v * 78)
        w, a, lean_ = r.uniform(78, 118), r.uniform(0, 3.1416), r.uniform(-.7, .7)
        ax = (math.cos(a) * w, math.sin(a) * w, 0)
        up = (-math.sin(a) * math.sin(lean_) * w, math.cos(a) * math.sin(lean_) * w, math.cos(lean_) * w)
        t.quad("Leaves", *(c.add(p, c.add(c.mul(ax, i), c.mul(up, j))) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))), [(0, 1), (1, 1), (1, 0), (0, 0)], fine=400)


def centrepiece(t, x, y, z, kind):
    """A basin with a lantern tower, or the great sundial of the quarry."""
    t.round("Trim", x, y, z, z + 78, 170, 160, 20, None, 250)
    t.round("Stone", x, y, z + 72, z + 92, 178, 178, 20)
    for k in range(20):
        a, b = (2 * math.pi * q / 20 for q in (k, k + 1))
        p = lambda q, d, h: (x + math.cos(q) * d, y + math.sin(q) * d, z + h)
        t.quad("Stone", p(a, 140, 92), p(a, 178, 92), p(b, 178, 92), p(b, 140, 92))
        t.quad("Mosaic", p(b, 140, 50), p(a, 140, 50), p(a, 140, 92), p(b, 140, 92))
        t.quad("Water", p(a, 0, 66), p(a, 141, 66), p(b, 141, 66), p(b, 0, 66), texel=220)
    t.block((x - 150, y - 150, z), (x + 150, y + 150, z + 92))
    for k in range(4):
        h = z + 60 + k * 62
        t.round("Trim" if k % 2 else "Stone", x, y, h, h + 62, 46 - k * 7, 40 - k * 7, 8, "")
        t.round("Stone", x, y, h + 54, h + 64, 52 - k * 7, 52 - k * 7, 8, "")
    t.block((x - 40, y - 40, z + 60), (x + 40, y + 40, z + 310))
    if kind == 0:
        t.round("Iron", x, y, z + 308, z + 318, 14, 42, 8, "")
        t.round("Lantern", x, y, z + 318, z + 398, 32, 38, 8)
        t.round("Iron", x, y, z + 398, z + 440, 50, 4, 8, "")
    else:
        for k in range(16):
            a, b = (2 * math.pi * q / 16 for q in (k, k + 1))
            f = lambda q, d, s: (x + s, y + math.cos(q) * d, z + 400 + math.sin(q) * d)
            for s in (-7, 7):
                t.quad("Gold", f(a, 62, s), f(a, 92, s), f(b, 92, s), f(b, 62, s))
            t.quad("Gold", f(a, 92, -7), f(b, 92, -7), f(b, 92, 7), f(a, 92, 7))
            t.quad("Gold", f(a, 62, -7), f(b, 62, -7), f(b, 62, 7), f(a, 62, 7))


def stall(t, x, y, z):
    r = t.r
    a = r.choice((0, 1)) * math.pi / 2
    t.turn = (math.cos(a), math.sin(a), (x, y))
    cloth = r.choice(("Cloth A", "Cloth B"))
    t.box("Crate", (x - 150, y - 45, z), (x + 150, y + 45, z + 95), solid=True, skip="z", texel=130)
    t.box("Trim wood", (x - 160, y - 55, z + 95), (x + 160, y + 55, z + 104), texel=120)
    for i in (-145, 145):
        for j in (-85, 85):
            t.box("Trim wood", (x + i - 5, y + j - 5, z), (x + i + 5, y + j + 5, z + (235 if j > 0 else 285)), texel=90)
    n = 8
    for k in range(n):
        u0, u1 = x - 170 + 340 * k / n, x - 170 + 340 * (k + 1) / n
        sag = lambda u: -14 * math.sin(math.pi * (u - x + 170) / 340)
        t.quad(cloth, (u0, y - 115, z + 292 + sag(u0)), (u1, y - 115, z + 292 + sag(u1)), (u1, y + 120, z + 232 + sag(u1)), (u0, y + 120, z + 232 + sag(u0)),
               [(k / n * 2, 0), ((k + 1) / n * 2, 0), ((k + 1) / n * 2, 1), (k / n * 2, 1)])
        for side, h in ((-115, 292), (120, 232)):
            t.quad(cloth, (u0, y + side, z + h + sag(u0) - 26), (u1, y + side, z + h + sag(u1) - 26), (u1, y + side, z + h + sag(u1)), (u0, y + side, z + h + sag(u0)),
                   [(k / n * 2, .2), ((k + 1) / n * 2, .2), ((k + 1) / n * 2, 0), (k / n * 2, 0)])
    for k in range(5):
        u = x - 115 + k * 57
        t.box("Trim wood", (u - 24, y - 34, z + 104), (u + 24, y + 30, z + 122), texel=80)
        for _ in range(7):
            p, q, s = u + r.uniform(-15, 15), y + r.uniform(-24, 20), r.uniform(6, 9)
            t.round(("Fruit A", "Fruit B")[k % 2], p, q, z + 118, z + 118 + s, s * .6, s, 7)
            t.round(("Fruit A", "Fruit B")[k % 2], p, q, z + 118 + s, z + 118 + s * 2, s, s * .4, 7, "")
    t.turn = None


# ---- buildings
STYLES = {  # wall, upper wall, trim, shutters, roof
    "A": ("Wall A", "Wall A", "Stone", "Door A", "tiles"), "B": ("Wall B", "Wall B", "Stone", "Door B", "tiles"),
    "C": ("Brick", "Brick", "Trim", "Door A", "flat"), "D": ("Blocks", "Wall C", "Stone", "Door B", "tiles"),
    "E": ("Blocks", "Blocks", "Stone", "Door A", "flat"), "F": ("Wall A", "Wall A", "Trim", "Door B", "dome"),
    "G": ("Wall B", "Wall B", "Stone", "Door A", "flat"), "H": ("Brick", "Brick", "Trim", "Door B", "flat"),
}


def front(t, x0, y0, along, out, length, z0, z1, style, night, flags):
    """One side of a building, from its left corner as seen from the street."""
    wall, upper, trim, shutter, _ = STYLES[style]
    r = t.r

    def piece(material, s0, s1, a, b, far, near=0., texel=300., skip=""):
        p, q = ((x0 + along[0] * s + out[0] * d, y0 + along[1] * s + out[1] * d) for s, d in ((s0, near), (s1, far)))
        t.box(material, (min(p[0], q[0]), min(p[1], q[1]), a), (max(p[0], q[0]), max(p[1], q[1]), b), texel=texel, skip=skip)

    def flat(material, s0, s1, a, b, off=0., uvs=None, texel=340.):
        p = lambda s, h: (x0 + along[0] * s + out[0] * off, y0 + along[1] * s + out[1] * off, h)
        t.quad(material, p(s0, a), p(s1, a), p(s1, b), p(s0, b), uvs, texel)

    floor = z0 + 330
    flat(wall, 0, length, z0 - 20, min(floor, z1))
    if z1 > floor:
        flat(upper, 0, length, floor, z1)
    piece("Blocks" if wall != "Blocks" else "Trim", 0, length, z0 - 20, z0 + 62, 9, texel=260, skip="z")
    piece(trim, 0, length, z0 + 62, z0 + 72, 13)
    for s in (0, length - 34):  # the corners
        h, k = z0 + 72, 0
        while h < z1 - 60:
            w = 34 if k % 2 else 52
            piece(trim, s if s == 0 else length - w, w if s == 0 else length, h + 1.5, min(h + 46, z1 - 50), 5.5, texel=200)
            h, k = h + 48, k + 1
    piece(trim, 0, length, z1 - 46, z1 - 30, 14)
    piece(trim, 0, length, z1 - 30, z1 - 8, 26)
    for k in range(int(length // 62)):  # the teeth under the cornice
        s = (k + .5) * length / int(length // 62)
        piece(trim, s - 9, s + 9, z1 - 64, z1 - 46, 17)
    levels = []
    h = z0
    while h + 300 < z1 - 30:
        levels.append(h)
        h += 330
    for h in levels[1:]:
        piece(trim, 0, length, h - 12, h + 6, 11)
    bays = max(1, int((length - 60) // 255))
    width = length / bays
    door = r.randrange(bays) if length > 300 else -1
    for n, h in enumerate(levels):
        for b in range(bays):
            m = (b + .5) * width
            if n == 0:
                if b == door:
                    piece(trim, m - 78, m - 58, z0, z0 + 232, 15, texel=200)
                    piece(trim, m + 58, m + 78, z0, z0 + 232, 15, texel=200)
                    piece(trim, m - 88, m + 88, z0 + 232, z0 + 262, 20, texel=200)
                    piece(trim, m - 14, m + 14, z0 + 224, z0 + 274, 25, texel=200)
                    piece(trim, m - 90, m + 90, z0 - 10, z0 + 9, 34, texel=200, skip="z")
                    flat(shutter, m - 58, m + 58, z0 + 9, z0 + 232, 2, [(0, 1), (1, 1), (1, 0), (0, 0)])
                    for side in (-1, 1):
                        light(t, x0 + along[0] * (m + side * 104), y0 + along[1] * (m + side * 104), z0 + 205, along, out)
                    continue
                what = r.random()
                if what < .30:
                    awning(t, x0, y0, along, out, m, min(200, width - 50), z0 + 262, r.choice(("Cloth A", "Cloth B")))
                elif what < .42:
                    flat(f"Banner {r.randrange(3)}", m - 52, m + 52, z0 + 100, z0 + 262, 2, [(0, 1), (1, 1), (1, 0), (0, 0)])
                    continue
                elif what < .58:
                    piece("Iron", m - 48, m + 48, z0 + 96, z0 + 176, 5)
                    for k in range(6):
                        piece("Metal", m - 42, m + 42, z0 + 102 + k * 12, z0 + 108 + k * 12, 8.5, texel=160)
                    pipe(t, x0, y0, along, out, m + 70, z0, z1)
                    continue
                elif what < .68:
                    continue
            a, tall, half = h + 108, 138, 44
            lit = night and r.random() < night
            flat("Window lit" if lit else "Window", m - half, m + half, a, a + tall, 1.5, [(0, 1), (1, 1), (1, 0), (0, 0)])
            piece(trim, m - half - 13, m - half, a - 4, a + tall + 4, 9, texel=180)
            piece(trim, m + half, m + half + 13, a - 4, a + tall + 4, 9, texel=180)
            piece(trim, m - half - 20, m + half + 20, a - 16, a - 2, 21, texel=180)
            piece(trim, m - half - 20, m + half + 20, a + tall + 2, a + tall + 20, 15, texel=180)
            style_ = r.random()
            if style_ < .5 and width > 200:
                for side in (-1, 1):
                    s = m + side * (half + 40)
                    piece("Shutter A" if shutter == "Door A" else "Shutter B", s - 24, s + 24, a, a + tall, 12, 7, texel=70)
            if n and .42 < style_ < .74:
                balcony(t, x0, y0, along, out, m, h + 84)
            elif style_ > .8:
                piece("Crate", m - 50, m + 50, a - 42, a - 18, 27, texel=100)
                for k in range(7):
                    s = m - 42 + k * 14
                    for q in (0, 1):
                        p = lambda i, j: (x0 + along[0] * (s + i * 17) + out[0] * (14 + (i if q else -i) * 9), y0 + along[1] * (s + i * 17) + out[1] * (14 + (i if q else -i) * 9), a - 22 + j)
                        t.quad("Leaves", p(-1, 0), p(1, 0), p(1, 36), p(-1, 36), [(.2, .8), (.8, .8), (.8, .2), (.2, .2)], fine=400)
    if flags and length > 700 and z1 - z0 > 560:
        m = (door + .5) * width
        b = m + width * .5 if door + 1 < bays else m - width * .5
        flat(f"Banner {1 + r.randrange(2)}", b - 62, b + 62, z1 - 330, z1 - 90, 16, [(0, 1), (1, 1), (1, 0), (0, 0)])
        piece("Iron", b - 74, b + 74, z1 - 92, z1 - 86, 19, 13)


def light(t, x, y, z, along, out):
    """A lantern on an arm."""
    p = (x + out[0] * 28, y + out[1] * 28)
    t.box("Iron", (min(x, p[0]) - 2, min(y, p[1]) - 2, z + 44), (max(x, p[0]) + 2, max(y, p[1]) + 2, z + 48))
    t.round("Iron", *p, z + 30, z + 44, 15, 3, 6, "")
    t.round("Lantern", *p, z + 2, z + 30, 8, 12, 6, "")
    t.round("Iron", *p, z - 4, z + 2, 4, 10, 6, "")


def awning(t, x0, y0, along, out, m, w, z, cloth):
    n = 6
    p = lambda s, d, h: (x0 + along[0] * s + out[0] * d, y0 + along[1] * s + out[1] * d, h)
    for k in range(n):
        a, b = m - w / 2 + w * k / n, m - w / 2 + w * (k + 1) / n
        u, v = k / n * w / 130, (k + 1) / n * w / 130
        t.quad(cloth, p(a, 92, z - 44), p(b, 92, z - 44), p(b, 2, z), p(a, 2, z), [(u, 1), (v, 1), (v, 0), (u, 0)])
        t.quad(cloth, p(a, 92, z - 62), p(b, 92, z - 62), p(b, 92, z - 44), p(a, 92, z - 44), [(u, .2), (v, .2), (v, 0), (u, 0)])
    for s in (m - w / 2 + 3, m + w / 2 - 3):
        a, b = p(s - 1., 2, z - 48), p(s + 1., 90, z - 46)
        t.box("Iron", tuple(map(min, a, b)), tuple(map(max, a, b)))


def balcony(t, x0, y0, along, out, m, z):
    def piece(material, s0, s1, a, b, near, far):
        p, q = ((x0 + along[0] * s + out[0] * d, y0 + along[1] * s + out[1] * d) for s, d in ((s0, near), (s1, far)))
        t.box(material, (min(p[0], q[0]), min(p[1], q[1]), a), (max(p[0], q[0]), max(p[1], q[1]), b), texel=200)
    piece("Stone", m - 88, m + 88, z - 14, z, 0, 72)
    for s in (-66, 56):
        piece("Stone", m + s, m + s + 12, z - 40, z - 14, 0, 46)
    piece("Iron", m - 86, m + 86, z + 78, z + 83, 64, 69)
    for s in (-86, 82):
        piece("Iron", m + s, m + s + 4, z + 78, z + 83, 0, 66)
    for k in range(15):
        s = m - 85 + k * 12
        piece("Iron", s, s + 2.6, z, z + 78, 65, 67.6)
    for k in range(5):
        for s in (-86, 83):
            piece("Iron", m + s, m + s + 2.6, z, z + 78, 6 + k * 13, 8.6 + k * 13)


def pipe(t, x0, y0, along, out, s, z0, z1):
    x, y = x0 + along[0] * s + out[0] * 9, y0 + along[1] * s + out[1] * 9
    t.round("Metal", x, y, z0 + 30, z1 - 40, 5.5, None, 8, texel=120, tall=160)
    for h in range(int(z0) + 90, int(z1) - 60, 150):
        t.round("Iron", x, y, h, h + 7, 8, None, 8, "")


def cover(t, x0, y0, x1, y1, z, style):
    """The roof over a rectangle."""
    kind, r = STYLES[style][4], t.r
    if kind == "tiles":
        o, h = 42, min(x1 - x0, y1 - y0) * .30
        x0, y0, x1, y1 = x0 - o, y0 - o, x1 + o, y1 + o
        half = min(x1 - x0, y1 - y0) / 2
        a, b = ((x0 + half, (y0 + y1) / 2, z + h), (x1 - half, (y0 + y1) / 2, z + h)) if x1 - x0 >= y1 - y0 else (((x0 + x1) / 2, y0 + half, z + h), ((x0 + x1) / 2, y1 - half, z + h))
        p = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        slope = math.hypot(half, h)
        for q, e, top, bottom in ((p[0], p[1], a, b), (p[1], p[2], b, b), (p[2], p[3], b, a), (p[3], p[0], a, a)) if x1 - x0 >= y1 - y0 else \
                ((p[0], p[1], a, a), (p[1], p[2], a, b), (p[2], p[3], b, b), (p[3], p[0], b, a)):
            d = c.unit(c.sub(e, q))
            at = lambda v: c.dot(c.sub(v, q), d) / 260
            t.quad("Roof", q, e, bottom, top, [(0, slope / 260), (at(e), slope / 260), (at(bottom), 0), (at(top), 0)], fine=170)
        t.box("Trim wood", (x0, y0, z - 9), (x1, y1, z), texel=140, skip="Z", fine=300)
        if x1 - x0 > 500 and r.random() < .7:
            u, v = r.uniform(a[0], b[0] + 1), (y0 + y1) / 2 - 70
            t.box("Brick", (u - 32, v - 32, z), (u + 32, v + 32, z + h + 95), skip="z", texel=230)
            t.box("Stone", (u - 40, v - 40, z + h + 95), (u + 40, v + 40, z + h + 109))
    else:
        t.quad("Paving", (x0, y0, z - 8), (x1, y0, z - 8), (x1, y1, z - 8), (x0, y1, z - 8), fine=400)
        for lo, hi in (((x0, y0), (x1, y0 + 24)), ((x0, y1 - 24), (x1, y1)), ((x0, y0), (x0 + 24, y1)), ((x1 - 24, y0), (x1, y1))):
            t.box("Trim", (*lo, z - 8), (*hi, z + 52), skip="z", texel=260)
            t.box("Stone", (lo[0] - 6, lo[1] - 6, z + 52), (hi[0] + 6, hi[1] + 6, z + 64))
        if kind == "dome" and min(x1 - x0, y1 - y0) > 500:
            x, y, big = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) * .34
            t.round("Blocks", x, y, z - 8, z + 110, big, big, 20, None, 260)
            t.round("Stone", x, y, z + 110, z + 124, big + 12, big + 12, 20, "")
            for k in range(7):
                a, b = (math.pi / 2 * q / 7 for q in (k, k + 1))
                t.round("Dome", x, y, z + 124 + math.sin(a) * big * .9, z + 124 + math.sin(b) * big * .9, math.cos(a) * big, max(.5, math.cos(b) * big), 24, texel=180)
            t.round("Gold", x, y, z + 122 + big * .9, z + 200 + big * .9, 9, 1, 8)
        else:
            for _ in range(r.randint(0, 3)):
                u, v, s = r.uniform(x0 + 90, x1 - 90), r.uniform(y0 + 90, y1 - 90), r.uniform(45, 75)
                t.box("Metal", (u - s, v - s * .7, z), (u + s, v + s * .7, z + s * 1.3), texel=170, skip="z")
                t.round("Iron", u, v, z + s * 1.3, z + s * 1.3 + 8, s * .55, None, 10, "")


def cable(t, a, b, sag, flags):
    last, n = a, 10
    for k in range(1, n + 1):
        s = k / n
        p = c.add(c.lerp(a, b, s), (0, 0, -4 * sag * s * (1 - s)))
        u = (0, 0, 1.6)
        side = c.mul(c.unit(c.cross(c.sub(p, last), c.Z)), 1.6)
        for e in (u, side):
            t.quad("Iron", c.sub(last, e), c.sub(p, e), c.add(p, e), c.add(last, e), fine=400)
        if k < n:
            if flags:
                w = c.mul(c.unit(c.sub(p, last)), 17)
                t.quad(("Cloth A", "Cloth B")[k % 2], c.add(c.sub(p, w), (0, 0, -40)), c.add(c.add(p, w), (0, 0, -40)), c.add(p, w), c.sub(p, w), [(.1, .3), (.25, .3), (.25, 0), (.1, 0)])
            elif k % 2:
                t.round("Iron", p[0], p[1], p[2] - 12, p[2], 11, 2, 6, "")
                t.round("Paper lamp", p[0], p[1], p[2] - 26, p[2] - 12, 15, 11, 8)
                t.round("Paper lamp", p[0], p[1], p[2] - 42, p[2] - 26, 9, 15, 8)
        last = p


def rectangles(cells):
    """Cuts a set of cells in few rectangles."""
    left = set(cells)
    while left:
        x, y = min(left, key=lambda q: (q[1], q[0]))
        w = 1
        while (x + w, y) in left:
            w += 1
        h = 1
        while all((x + i, y + h) in left for i in range(w)):
            h += 1
        left -= {(x + i, y + j) for i in range(w) for j in range(h)}
        yield x, y, w, h


def town(style, seed, size=1024):
    t = Town(seed, style)
    dusk = style["night"] > 0
    P, half, small = art, size // 2, size // 4
    if dusk:
        a, b, d, tiles, stone = (.72, .50, .36), (.36, .47, .47), (.64, .38, .32), (.56, .29, .20), (.58, .53, .47)
        ground, door_a, door_b = (.40, .38, .37), (.15, .28, .31), (.38, .15, .12)
    else:
        a, b, d, tiles, stone = (.80, .74, .63), (.76, .59, .41), (.72, .64, .52), (.62, .36, .24), (.71, .64, .53)
        ground, door_a, door_b = (.56, .49, .40), (.14, .38, .41), (.17, .26, .42)
    t.material("Wall A", S.plaster(size, a, (.52, .31, .24), seed, .55))
    t.material("Wall B", S.plaster(size, b, (.49, .31, .25), seed + 1, .6))
    t.material("Wall C", S.plaster(size, d, (.50, .32, .26), seed + 2, .4))
    t.material("Brick", S.brick(size, (.52, .31, .24) if dusk else (.66, .48, .35), seed + 3))
    t.material("Blocks", S.stone(size, stone, seed + 4, 260., 4, 3))
    t.material("Stone", S.stone(half, np.array(stone) * .7 + .24, seed + 5, 300., 1, 1, .5, .35))
    t.material("Trim", S.stone(size, np.array(stone) * .95, seed + 6, 260., 6, 4, .7))
    t.material("Ground", S.cobble(size, ground, seed + 7, 420., 23, .6 if dusk else .15, .95 if dusk else 0.))
    t.material("Paving", S.paving(size, np.array(ground) * 1.08, seed + 8, wet=.8 if dusk else 0.))
    t.material("Earth", S.earth(half, (.34, .26, .19), seed + 9, (.22, .30, .10)))
    t.material("Roof", S.roof(size, tiles, seed + 10))
    t.material("Crate", S.planks(half, (.50, .37, .25), seed + 11), surface=WOOD)
    t.material("Trim wood", S.planks(half, (.33, .23, .15), seed + 12, 3), surface=WOOD)
    t.material("Bark", S.bark(small, (.33, .26, .20), seed + 13), surface=WOOD)
    t.material("Metal", S.metal(half, (.22, .36, .37) if dusk else (.18, .40, .44), seed + 14), surface=METAL)
    t.material("Iron", S.metal(small, (.16, .16, .17), seed + 15, 60., 1, .15, False, True, .5), surface=METAL)
    t.material("Gold", S.metal(small, (.85, .62, .30), seed + 16, 60., 1, 0., False, True, .24), surface=METAL)
    t.material("Dome", S.mosaic(size, [(.07, .30, .40), (.10, .43, .47), (.80, .76, .66), (.74, .50, .18)], seed + 17))
    t.material("Mosaic", S.mosaic(half, [(.08, .27, .40), (.80, .75, .64), (.68, .38, .15), (.08, .42, .41)], seed + 18, 120., 30))
    t.material("Cloth A", S.cloth(half, (.62, .17, .12), (.82, .76, .65), seed + 19))
    t.material("Cloth B", S.cloth(half, (.10, .34, .38), (.80, .70, .46), seed + 20))
    t.material("Door A", S.door(half, door_a, seed + 21), surface=WOOD)
    t.material("Door B", S.door(half, door_b, seed + 22), surface=WOOD)
    t.material("Shutter A", S.planks(small, (.40, .27, .17), seed + 23, 7, 70., False, door_a), surface=WOOD)
    t.material("Shutter B", S.planks(small, (.40, .27, .17), seed + 24, 7, 70., False, door_b), surface=WOOD)
    t.material("Window", S.window(half, (.50, .55, .68) if dusk else (.50, .66, .74), (.62, .58, .50), seed + 25), surface=GLASS)
    t.material("Window lit", P.window(half, (.5, .5, .6), (.20, .13, .09), seed + 26, 1.), glow=True, tint=(1.35, 1.15, .95), surface=GLASS)
    for k, (ground_, ink) in enumerate((((.08, .21, .27), (.84, .64, .30)), ((.66, .26, .10), (.86, .79, .62)), ((.80, .76, .68), (.58, .15, .10)))):
        t.material(f"Banner {k}", S.painted(P.banner(half, ground_, ink, seed + 27 + k, k), seed + 27 + k))
    leaf = P.leaves(half, (.27, .38, .12) if not dusk else (.29, .33, .13), seed + 30, 900)
    t.material("Leaves", S.Surface(leaf[..., :3], leaf[..., :3].mean(2) * 6, .55, 0., 180., alpha=leaf[..., 3]), CUTOUT, surface=WOOD)
    t.material("Water", S.water(half, (.05, .11, .12) if dusk else (.05, .24, .26), seed + 31), surface=WATER)
    t.material("Lantern", glow=True, tint=(1.45, .86, .36))
    t.material("Paper lamp", glow=True, tint=(1.5, .66, .24))
    t.material("Fruit A", tint=(.55, .17, .04))
    t.material("Fruit B", tint=(.38, .42, .07))
    if dusk:
        dome = P.sky(4096, 1024, (.17, .22, .46), (.94, .58, .42), (1., .74, .38), style["sun"], (1., .74, .58), (.46, .37, .53), seed, .55, .5)
    else:
        dome = P.sky(4096, 1024, (.12, .38, .74), (.80, .89, .92), (1., .95, .80), style["sun"], (1., .98, .94), (.64, .72, .83), seed, .42)
    t.material("Sky", dome, SKY, lit=False)
    t.material("Far A", mode=SOLID, glow=True, tint=(.33, .21, .27) if dusk else (.44, .55, .66))
    t.material("Far B", mode=SOLID, glow=True, tint=(.52, .32, .31) if dusk else (.56, .68, .80))
    return t


def walkable(plan, level, climbs, start):
    """Every street must be reached on foot, up and down the stairs, from where the player starts."""
    cells = set(level) | {(i, j) for j, row in enumerate(plan) for i, q in enumerate(row) if q in climbs}
    for i, j in cells - set(level):
        a, b = climbs[plan[j][i]]
        low, high = level.get((i - a, j - b)), level.get((i + a, j + b))
        assert low is not None and high == low + 1, f"stairs at column {i}, row {j} go from {low} to {high}"

    def joined(p, q):
        for m, n in ((p, q), (q, p)):
            if m not in level:  # stairs are entered only by their two ends
                a, b = climbs[plan[m[1]][m[0]]]
                return n in ((m[0] + a, m[1] + b), (m[0] - a, m[1] - b))
        return level[p] == level[q]

    seen, ahead = {start[:2]}, [start[:2]]
    while ahead:
        i, j = ahead.pop()
        for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if n in cells and n not in seen and joined((i, j), n):
                seen.add(n)
                ahead.append(n)
    assert seen == cells, f"out of reach: {sorted(cells - seen)}"


def build(style, seed):
    t = town(style, seed)
    plan, r = style["plan"], t.r
    w, h = len(plan[0]), len(plan)
    assert all(len(q) == w for q in plan), [len(q) for q in plan]
    dusk = style["night"] > 0
    at = lambda i, j: plan[j][i] if 0 <= i < w and 0 <= j < h else "A"
    X, Y = -w * CELL / 2, -h * CELL / 2
    around = ((1, 0), (-1, 0), (0, 1), (0, -1))
    level = {(i, j): int(at(i, j)) for j in range(h) for i in range(w) if at(i, j).isdigit()}
    while True:  # what stands on a floor takes its level from the cells around
        more = {}
        for j in range(h):
            for i in range(w):
                if at(i, j) in "ctflson=" and (i, j) not in level:
                    near = [level[i + a, j + b] for a, b in around if (i + a, j + b) in level]
                    if near:
                        more[i, j] = max(set(near), key=near.count)
        if not more:
            break
        level.update(more)
    climbs = {">": (1, 0), "<": (-1, 0), "v": (0, 1), "^": (0, -1)}
    walkable(plan, level, climbs, style["start"])
    top = {}
    for (i, j), v in level.items():
        x, y, z = X + i * CELL, Y + j * CELL, v * RISE
        what = at(i, j)
        floor = "Paving" if v or what in "no" or (i + j) % 7 == 0 and dusk is False else "Ground"
        if what == "=":
            t.box("Blocks", (x - 15, y, z - 40), (x + CELL + 15, y + CELL, z), "Paving", solid=True)
            for s in (x - 15, x + CELL - 15):
                t.box("Trim", (s, y, z), (s + 30, y + CELL, z + 92), solid=True, skip="z")
                t.box("Stone", (s - 5, y, z + 92), (s + 35, y + CELL, z + 104))
            continue
        t.quad(floor, (x, y, z), (x + CELL, y, z), (x + CELL, y + CELL, z), (x, y + CELL, z), texel=420)
        t.block((x, y, z - 200), (x + CELL, y + CELL, z), CONCRETE)
        cx, cy = x + CELL / 2, y + CELL / 2
        if what == "c":
            crates(t, cx, cy, z)
        elif what == "t":
            tree(t, cx, cy, z)
        elif what == "f":
            centrepiece(t, cx, cy, z, 0 if dusk else 1)
        elif what == "l":
            stall(t, cx, cy, z)
        elif what == "s":
            t.box("Trim", (cx - 150, cy - 20, z), (cx + 150, cy + 20, z + 105), solid=True, skip="z")
            t.box("Stone", (cx - 158, cy - 28, z + 105), (cx + 158, cy + 28, z + 118), solid=True)
        elif what == "o":
            t.box("Stone", (cx - 48, cy - 48, z), (cx + 48, cy + 48, z + 34), solid=True, skip="z")
            t.round("Trim", cx, cy, z + 34, z + 330, 34, 29, 14)
            t.block((cx - 30, cy - 30, z), (cx + 30, cy + 30, z + 330))
            for k, s in enumerate((36, 44, 52)):
                t.box("Stone", (cx - s, cy - s, z + 330 + k * 12), (cx + s, cy + s, z + 342 + k * 12))
            lamp_ = z + 366
            t.round("Iron", cx, cy, lamp_, lamp_ + 10, 10, 30, 8, "")
            t.round("Lantern" if dusk else "Gold", cx, cy, lamp_ + 10, lamp_ + 62, 24, 28, 8)
            t.round("Iron", cx, cy, lamp_ + 62, lamp_ + 92, 36, 3, 8, "")
        elif what == "n":  # a passage under a building
            roof = z + 340
            t.box("Trim wood", (x, y, roof), (x + CELL, y + CELL, roof + 30), solid=True, texel=200)
            for k in range(4):
                s = k * 100 + 40
                along_x = at(i + 1, j) not in STYLES or at(i - 1, j) not in STYLES
                lo, hi = ((x + s, y, roof - 26), (x + s + 20, y + CELL, roof)) if along_x else ((x, y + s, roof - 26), (x + CELL, y + s + 20, roof))
                t.box("Trim wood", lo, hi, texel=150)
            top[i, j] = roof + 30
        for a, b in around:  # walls under the edges of the high floors, with a low rail of stone
            n = (i + a, j + b)
            other = at(*n)
            low = level.get(n, None)
            if other in STYLES:
                continue
            if other in climbs:
                d = climbs[other]
                up = (n[0] + d[0], n[1] + d[1]) == (i, j)
                low = v if up else min(v, level.get((n[0] - d[0], n[1] - d[1]), v))
                if (a, b) == d:
                    low = v  # the foot of the stairs
            if other == "~":
                low = -1.1
            if other == "=" or low is None or low >= v:
                continue
            zl = low * RISE
            e = {(1, 0): ((x + CELL, y), (x + CELL, y + CELL)), (-1, 0): ((x, y + CELL), (x, y)), (0, 1): ((x + CELL, y + CELL), (x, y + CELL)), (0, -1): ((x, y), (x + CELL, y))}[a, b]
            t.quad("Blocks", (*e[0], zl), (*e[1], zl), (*e[1], z), (*e[0], z))
            ix, iy = -a * 26, -b * 26
            p = [e[0], e[1], (e[0][0] + ix, e[0][1] + iy), (e[1][0] + ix, e[1][1] + iy)]
            lo, hi = tuple(map(min, *p)), tuple(map(max, *p))
            t.box("Trim", (*lo, z), (*hi, z + 84), solid=True, skip="z")
            t.box("Stone", (lo[0] - 6, lo[1] - 6, z + 84), (hi[0] + 6, hi[1] + 6, z + 97), solid=True)
    for j in range(h):
        for i in range(w):
            what, x, y = at(i, j), X + i * CELL, Y + j * CELL
            if what == "~":
                t.quad("Water", (x, y, -110), (x + CELL, y, -110), (x + CELL, y + CELL, -110), (x, y + CELL, -110), texel=500)
                t.block((x, y, -300), (x + CELL, y + CELL, -112), WATER)
            if what == "=":
                t.quad("Water", (x, y, -110), (x + CELL, y, -110), (x + CELL, y + CELL, -110), (x, y + CELL, -110), texel=500)
            if what not in climbs:
                continue
            a, b = climbs[what]
            lo = level.get((i - a, j - b), 0) * RISE
            hi = level.get((i + a, j + b), 1) * RISE
            n, side = 10, (-b, a)
            mid = (x + CELL / 2, y + CELL / 2)
            p = lambda s, k: (mid[0] + a * (s - .5) * CELL + side[0] * k, mid[1] + b * (s - .5) * CELL + side[1] * k)
            for k in range(n):
                z0, z1 = lo + (hi - lo) * k / n, lo + (hi - lo) * (k + 1) / n
                e = [(*p(k / n, 170), z0), (*p(k / n, -170), z0), (*p(k / n, -170), z1), (*p(k / n, 170), z1)]
                t.quad("Stone", *e, texel=200)
                e = [(*p(k / n, 170), z1), (*p(k / n, -170), z1), (*p((k + 1) / n, -170), z1), (*p((k + 1) / n, 170), z1)]
                t.quad("Paving", *e, texel=300)
            # the feet go over a plane that touches the edge of each step
            first = -1 / n
            t.slope([(*p(first, 200), lo), (*p(first, -200), lo), (*p(1 - 1 / n, -200), hi), (*p(1 - 1 / n, 200), hi)])
            t.slope([(*p(1 - 1 / n, 200), hi), (*p(1 - 1 / n, -200), hi), (*p(1, -200), hi), (*p(1, 200), hi)])
            t.block((x, y, lo - 200), (x + CELL, y + CELL, lo))
            for s in range(5):  # the shade of the steps
                q = [p(s / 5, -170), p((s + 1) / 5, 170)]
                t.shade([(*q[0], lo), (*q[1], lo + (hi - lo) * (s + .5) / 5)])
            for k in (-185, 185):  # the sides climb with the steps
                for s in range(5):
                    q = [p(s / 5, k - 15), p((s + 1) / 5, k + 15)]
                    zt = lo + (hi - lo) * (s + 1) / 5 + 62
                    u, v = tuple(map(min, *q)), tuple(map(max, *q))
                    t.box("Trim", (*u, lo), (*v, zt), solid=True, skip="z")
                    t.box("Stone", (u[0] - 4, u[1] - 4, zt), (v[0] + 4, v[1] + 4, zt + 11), solid=True)
    # buildings
    height = {}
    for letter in STYLES:
        for i, j, a, b in rectangles({(i, j) for j in range(h) for i in range(w) if at(i, j) == letter}):
            near = [level.get((p + u, q + v), 0) for p in range(i, i + a) for q in range(j, j + b) for u, v in around]
            edge = i == 0 or j == 0 or i + a == w or j + b == h
            tall = max(near) * RISE + r.choice((700, 760, 1030, 1090) if edge else (400, 700, 730))
            x, y = X + i * CELL, Y + j * CELL
            t.block((x, y, -200), (x + a * CELL, y + b * CELL, tall))
            t.block((x, y, tall), (x + a * CELL, y + b * CELL, tall + 3000), players=True)
            cover(t, x, y, x + a * CELL, y + b * CELL, tall, letter)
            for p in range(i, i + a):
                for q in range(j, j + b):
                    height[p, q] = (tall, letter, (i, j))
    for (i, j), z in list(top.items()):  # what is over the passages
        near = [height[i + a, j + b] for a, b in around if (i + a, j + b) in height]
        if near:
            height[i, j] = (max(near)[0] - 40, near[0][1], (i, j, "over"))
            x, y = X + i * CELL, Y + j * CELL
            t.block((x, y, z), (x + CELL, y + CELL, height[i, j][0]))
            t.quad("Stone", (x, y, height[i, j][0]), (x + CELL, y, height[i, j][0]), (x + CELL, y + CELL, height[i, j][0]), (x, y + CELL, height[i, j][0]))
    for a, b in around:  # the fronts, in runs along each side
        done = set()
        for (i, j), (tall, letter, who) in sorted(height.items()):
            if (i, j) in done or not (0 <= i + a < w and 0 <= j + b < h):
                continue
            step = (-b, a)
            n, cells = 0, []
            base = lambda p, q: (top[p, q] if (p, q) in top else
                                 -1.1 * RISE if at(p + a, q + b) in "~" else min([level.get((p + a, q + b), 9)] + [level.get((p + a + u, q + b + v), 9) for u, v in around
                                 if at(p + a, q + b) in climbs]) * RISE if (p + a, q + b) not in height else height[p + a, q + b][0])
            start = base(i, j)
            if start >= tall - 60 or start > 1400:
                done.add((i, j))
                continue
            while (i - step[0] * (n + 1), j - step[1] * (n + 1)) in height and height[i - step[0] * (n + 1), j - step[1] * (n + 1)][2] == who \
                    and base(i - step[0] * (n + 1), j - step[1] * (n + 1)) == start:
                n += 1
            p, q = i - step[0] * n, j - step[1] * n
            while (p, q) in height and height[p, q][2] == who and base(p, q) == start:
                cells.append((p, q))
                p, q = p + step[0], q + step[1]
            done.update(cells)
            # seen from the street the left corner comes first
            p, q = cells[0]
            x = X + p * CELL + (CELL if a == 1 else 0 if a == -1 else CELL if step[0] < 0 else 0)
            y = Y + q * CELL + (CELL if b == 1 else 0 if b == -1 else CELL if step[1] < 0 else 0)
            over = (cells[0][0] + a, cells[0][1] + b) in height
            if over:
                t.quad(STYLES[letter][1], (x, y, start), (x + step[0] * CELL * len(cells), y + step[1] * CELL * len(cells), start),
                       (x + step[0] * CELL * len(cells), y + step[1] * CELL * len(cells), tall), (x, y, tall), texel=340)
            else:
                front(t, x, y, step, (a, b), len(cells) * CELL, start, tall, letter, style["night"], style["flags"])
    # lamps by the walls, cables over the streets
    for (i, j), v in sorted(level.items()):
        if at(i, j).isdigit() and (i * 5 + j * 3) % 8 == 0:
            for a, b in around:
                if at(i + a, j + b) in STYLES:
                    lamp(t, X + (i + .5) * CELL + a * 165, Y + (j + .5) * CELL + b * 165, v * RISE)
                    break
    for j in range(1, h - 1):
        for i in range(1, w - 1):
            if at(i, j) not in STYLES and at(i, j - 1) in STYLES and (i * 3 + j) % 4 == 1:
                n = j
                while at(i, n) not in STYLES:
                    n += 1
                if n - j <= 4:
                    z = min(height[i, j - 1][0], height[i, n][0]) - 130
                    if z > level.get((i, j), 0) * RISE + 330:
                        cable(t, (X + (i + .4) * CELL, Y + j * CELL, z), (X + (i + .6) * CELL, Y + n * CELL, z - 20), 50 + 14 * (n - j), not dusk)
    # the world around
    size = 24000.
    n, m = 48, 12
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        for q in range(m):
            e0, e1 = (math.pi / 2 - s / m * (math.pi / 2 + .12) for s in (q + 1, q))
            p = lambda u, v: (size * math.cos(v) * math.cos(u), size * math.cos(v) * math.sin(u), size * math.sin(v))
            t.quad("Sky", p(b, e0), p(a, e0), p(a, e1), p(b, e1), [((k + 1) / n, (q + 1) / m), (k / n, (q + 1) / m), (k / n, q / m), ((k + 1) / n, q / m)], fine=1e9)
    for name, near, tall in (("Far B", 17500, 1500), ("Far A", 12500, 950)):  # hills in the haze, one line behind the other
        waves = [(q, r.uniform(0, 6.283), 1 / q ** .8) for q in (3, 5, 8, 13, 21, 34, 55)]
        high = lambda u: tall * (.55 + .45 * sum(k * math.sin(q * u + o) for q, o, k in waves) / 1.1)
        for k in range(240):
            u, v = (2 * math.pi * q / 240 for q in (k, k + 1))
            t.quad(name, (near * math.cos(v), near * math.sin(v), -900), (near * math.cos(u), near * math.sin(u), -900),
                   (near * math.cos(u), near * math.sin(u), high(u)), (near * math.cos(v), near * math.sin(v), high(v)), fine=1e9)
    t.quad("Far A", (-size, -size, -900), (size, -size, -900), (size, size, -900), (-size, size, -900), fine=1e9)
    sx, sy, yaw = style["start"]
    z = level[sx, sy] * RISE
    spawns = [(X + (sx + .5) * CELL, Y + (sy + .5) * CELL, z + 2, math.radians(yaw)), (X - 300, Y - 300, 0, 0), (-X + 300, -Y + 300, 0, 0)]
    return t, spawns


def map_file(name):
    style = {"Saltlantern": SALTLANTERN, "Sunquarry": SUNQUARRY}[name]
    t, spawns = build(style, 40 if name == "Saltlantern" else 90)
    return t.write(style, spawns)
