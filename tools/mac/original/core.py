"""What every original file is made of: bytes, rotations, meshes, skeletons, pictures and sounds. Only the standard library.

Space: x forward, y right, z up, in centimetres. Matrices act on row vectors, with the translation in the last row.
"""
import math
import random
import struct

Z, Y, X = (0., 0., 1.), (0., 1., 0.), (1., 0., 0.)
ONE = (0., 0., 0., 1.)
SOLID, CUTOUT, CLEAR, SKY = 1, 2, 3, 4  # how a material is drawn


class Out(bytearray):
    """Little-endian bytes, as FileReader takes them."""

    def i(self, *v):
        self += struct.pack(f"<{len(v)}i", *v)
        return self

    def f(self, *v):
        self += struct.pack(f"<{len(v)}f", *v)
        return self

    def text(self, s):
        b = s.encode()
        self.i(len(b))
        self += b
        return self

    def bone(self, b):
        return self.f(*b[0], *b[1], *b[2])


# ---- vectors and rotations
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def size(a): return math.sqrt(dot(a, a))
def lerp(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))
def smooth(k): k = min(1., max(0., k)); return k * k * (3 - 2 * k)


def unit(a):
    n = size(a)
    return mul(a, 1 / n) if n > 1e-9 else Z


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qinv(q): return (-q[0], -q[1], -q[2], q[3])


def qunit(q):
    n = math.sqrt(sum(c * c for c in q)) or 1
    return tuple(c / n for c in q)


def turn(axis, degrees):
    a = math.radians(degrees) / 2
    return (*mul(unit(axis), math.sin(a)), math.cos(a))


def euler(roll=0., pitch=0., yaw=0.):
    """Pitch over zero lifts the front, yaw turns it to the right, roll lowers the right side."""
    return qmul(turn(Z, yaw), qmul(turn(Y, -pitch), turn(X, roll)))


def rot(q, v):
    u = q[:3]
    t = mul(cross(u, v), 2)
    return add(add(v, mul(t, q[3])), cross(u, t))


def slerp(a, b, k):
    d = sum(x * y for x, y in zip(a, b))
    s = -1 if d < 0 else 1
    return qunit(tuple(x * (1 - k) + y * s * k for x, y in zip(a, b)))


def frame(x, z):
    """The rotation whose x goes along x, and its z as close to z as it can."""
    x = unit(x)
    y = unit(cross(z, x))
    z = cross(x, y)
    m = (x, y, z)
    t = m[0][0] + m[1][1] + m[2][2]
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return qunit(((m[1][2] - m[2][1]) / s, (m[2][0] - m[0][2]) / s, (m[0][1] - m[1][0]) / s, s / 4))
    i = max(range(3), key=lambda e: m[e][e])
    j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(max(1e-9, 1 + m[i][i] - m[j][j] - m[k][k])) * 2
    q = [0., 0., 0., (m[j][k] - m[k][j]) / s]
    q[i], q[j], q[k] = s / 4, (m[i][j] + m[j][i]) / s, (m[i][k] + m[k][i]) / s
    return qunit(tuple(q))


# ---- skeletons: a place is (rotation, position); a bone of a file also has a scale
def inside(child, parent): return (qunit(qmul(parent[0], child[0])), add(parent[1], rot(parent[0], child[1])))
def within(world, parent): return (qunit(qmul(qinv(parent[0]), world[0])), rot(qinv(parent[0]), sub(world[1], parent[1])))
def bone(place, scale=(1., 1., 1.)): return (place[0], place[1], scale)


def inverse_matrix(place):
    q = qinv(place[0])
    rows = [rot(q, e) for e in (X, Y, Z)]
    t = rot(q, mul(place[1], -1))
    return [*rows[0], 0., *rows[1], 0., *rows[2], 0., *t, 1.]


class Skeleton:
    """Bones with their rest in the space of the model."""

    def __init__(self):
        self.names, self.parents, self.rest = [], [], []

    def add(self, name, parent=None, at=(0., 0., 0.), q=ONE):
        self.names.append(name)
        self.parents.append(-1 if parent is None else self.names.index(parent))
        self.rest.append((q, at))
        return len(self.names) - 1

    def __getitem__(self, name): return self.names.index(name)

    def local(self, world):
        """World places to bones inside their parents."""
        return [bone(w if p < 0 else within(w, world[p])) for w, p in zip(world, self.parents)]

    def moved(self, **moves):
        """The rest with some bones moved: name = (rotation, shift), both in the space of the model; what hangs from them follows."""
        world = []
        for i, (q, at) in enumerate(self.rest):
            p = self.parents[i]
            w = (q, at) if p < 0 else inside(within((q, at), self.rest[p]), world[p])
            if self.names[i] in moves:
                r, d = moves[self.names[i]]
                w = (qunit(qmul(r, w[0])), add(w[1], d))
            world.append(w)
        return self.local(world)


def bend(a, c, l1, l2, pole):
    """The elbow between a and c, toward the pole, and the end that the arm really reaches."""
    d = sub(c, a)
    far = size(d)
    d = unit(d)
    reach = min(far, (l1 + l2) * .999)
    x = (l1 * l1 - l2 * l2 + reach * reach) / (2 * reach)
    y = math.sqrt(max(0., l1 * l1 - x * x))
    side = sub(pole, mul(d, dot(pole, d)))
    return add(add(a, mul(d, x)), mul(unit(side), y)), add(a, mul(d, reach))


# ---- meshes
class Mesh:
    """Triangles by material. Each vertex belongs to one bone, or is shared by two."""

    def __init__(self):
        self.p, self.n, self.uv, self.w, self.tris = [], [], [], [], {}
        self.material, self.bone, self.place = 0, 0, (ONE, (0., 0., 0.))
        self.texel = 20.  # centimetres in each turn of the texture

    def vertex(self, p, n, uv=None, w=None):
        q, t = self.place
        self.p.append(add(rot(q, p), t))
        self.n.append(unit(rot(q, n)))
        if uv is None:
            a = max(range(3), key=lambda e: abs(n[e]))
            uv = ((p[1], -p[2]), (p[0], -p[2]), (p[0], p[1]))[a]
            uv = (uv[0] / self.texel, uv[1] / self.texel)
        self.uv.append(uv)
        self.w.append(w or ((self.bone, 1.),))
        return len(self.p) - 1

    def tri(self, a, b, c):
        """The corners turn so that cross(b - a, c - a) goes against the normal, like the boxes of the collision."""
        n = add(add(self.n[a], self.n[b]), self.n[c])
        if dot(cross(sub(self.p[b], self.p[a]), sub(self.p[c], self.p[a])), n) > 0:
            b, c = c, b
        self.tris.setdefault(self.material, []).extend((a, b, c))

    def face(self, points, uvs=None):
        """A flat convex polygon; its normal is given by the order, counted as the right hand does."""
        n = (0., 0., 0.)
        for i in range(1, len(points) - 1):
            n = add(n, cross(sub(points[i], points[0]), sub(points[i + 1], points[0])))
        if size(n) < 1e-7:
            return
        v = [self.vertex(p, n, uvs[i] if uvs else None) for i, p in enumerate(points)]
        for i in range(1, len(v) - 1):
            self.tri(v[0], v[i], v[i + 1])

    def box(self, low, high, bevel=0.):
        x0, y0, z0 = low
        x1, y1, z1 = high
        self.side([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, bevel)

    def side(self, outline, y0, y1, bevel=0.):
        """A convex outline seen from the side (x, z), counterclockwise, with the thickness y0 to y1 and worn edges."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        if area < 0:
            outline = outline[::-1]
        inner = shrink(outline, bevel) if bevel else outline
        y0, y1 = min(y0, y1), max(y0, y1)
        n = len(outline)
        self.face([(x, y0, z) for x, z in inner])
        self.face([(x, y1, z) for x, z in inner[::-1]])
        for i in range(n):
            a, b, ia, ib = outline[i], outline[(i + 1) % n], inner[i], inner[(i + 1) % n]
            self.face([(a[0], y0 + bevel, a[1]), (a[0], y1 - bevel, a[1]), (b[0], y1 - bevel, b[1]), (b[0], y0 + bevel, b[1])])
            if bevel:
                self.face([(ia[0], y0, ia[1]), (a[0], y0 + bevel, a[1]), (b[0], y0 + bevel, b[1]), (ib[0], y0, ib[1])])
                self.face([(ib[0], y1, ib[1]), (b[0], y1 - bevel, b[1]), (a[0], y1 - bevel, a[1]), (ia[0], y1, ia[1])])

    def tube(self, a, b, ra, rb=None, sides=16, caps=True, weights=None, hole=0.):
        """A cylinder or cone from a to b. hole: the radius of an opening at the end b."""
        rb = ra if rb is None else rb
        d = unit(sub(b, a))
        u = unit(cross(d, Z if abs(d[2]) < .9 else X))
        v = cross(d, u)
        slope = (ra - rb) / max(1e-6, size(sub(b, a)))
        wa, wb = weights or (None, None)
        rings = []
        for p, r, w, k in ((a, ra, wa, 0.), (b, rb, wb, 1.)):
            ring = []
            for s in range(sides + 1):
                t = 2 * math.pi * s / sides
                o = add(mul(u, math.cos(t)), mul(v, math.sin(t)))
                ring.append(self.vertex(add(p, mul(o, r)), add(o, mul(d, slope)), (s / sides * 2, k * size(sub(b, a)) / self.texel), w))
            rings.append(ring)
        for s in range(sides):
            self.tri(rings[0][s], rings[0][s + 1], rings[1][s])
            self.tri(rings[0][s + 1], rings[1][s + 1], rings[1][s])
        if not caps:
            return
        for p, r, n, w, inner in ((a, ra, mul(d, -1), wa, 0.), (b, rb, d, wb, hole)):
            if r < 1e-6:
                continue
            edge = [add(mul(u, math.cos(2 * math.pi * s / sides)), mul(v, math.sin(2 * math.pi * s / sides))) for s in range(sides)]
            outer = [self.vertex(add(p, mul(e, r)), n, None, w) for e in edge]
            if inner:
                near = [self.vertex(add(p, mul(e, inner)), n, None, w) for e in edge]
                deep = add(p, mul(d, -max(1.5, inner * 3)))
                wall = [self.vertex(add(p, mul(e, inner)), mul(e, -1), None, w) for e in edge]
                far = [self.vertex(add(deep, mul(e, inner)), mul(e, -1), None, w) for e in edge]
                end = [self.vertex(add(deep, mul(e, inner)), n, None, w) for e in edge]
                for s in range(sides):
                    t = (s + 1) % sides
                    self.tri(outer[s], outer[t], near[s])
                    self.tri(outer[t], near[t], near[s])
                    self.tri(wall[s], wall[t], far[s])
                    self.tri(wall[t], far[t], far[s])
                for s in range(1, sides - 1):
                    self.tri(end[0], end[s], end[s + 1])
            else:
                for s in range(1, sides - 1):
                    self.tri(outer[0], outer[s], outer[s + 1])

    def blob(self, centre, radii, q=ONE, sides=14, rows=8, power=1., weight=None):
        """An ellipsoid; power under 1 makes it squarer. weight(point) gives the bones of each vertex."""
        def sq(v): return math.copysign(abs(v) ** power, v)
        grid = []
        for r in range(rows + 1):
            b = math.pi * (r / rows - .5)
            line = []
            for s in range(sides + 1):
                a = 2 * math.pi * s / sides
                e = (sq(math.cos(b)) * sq(math.cos(a)), sq(math.cos(b)) * sq(math.sin(a)), sq(math.sin(b)))
                k = 2 - power
                n = (math.copysign(abs(math.cos(b)) ** k * abs(math.cos(a)) ** k, math.cos(a)) / radii[0],
                     math.copysign(abs(math.cos(b)) ** k * abs(math.sin(a)) ** k, math.sin(a)) / radii[1],
                     math.copysign(abs(math.sin(b)) ** k, math.sin(b)) / radii[2])
                p = add(centre, rot(q, (e[0] * radii[0], e[1] * radii[1], e[2] * radii[2])))
                line.append(self.vertex(p, rot(q, n), (s / sides * 2, r / rows), weight(p) if weight else None))
            grid.append(line)
        for r in range(rows):
            for s in range(sides):
                self.tri(grid[r][s], grid[r][s + 1], grid[r + 1][s])
                self.tri(grid[r][s + 1], grid[r + 1][s + 1], grid[r + 1][s])

    def capsule(self, a, b, ra, rb=None, sides=12, weights=None):
        """A rounded limb: a finger, an arm, a leg."""
        rb = ra if rb is None else rb
        wa, wb = weights or (None, None)
        self.tube(a, b, ra, rb, sides, False, weights)
        q = frame(sub(b, a), Z if abs(unit(sub(b, a))[2]) < .9 else X)
        self.blob(a, (ra, ra, ra), q, sides, 6, 1., (lambda p: wa) if wa else None)
        self.blob(b, (rb, rb, rb), q, sides, 6, 1., (lambda p: wb) if wb else None)

    def sections(self):
        """(indices, [(material, start, total)])"""
        idx, out = [], []
        for m in sorted(self.tris):
            out.append((m, len(idx), len(self.tris[m])))
            idx += self.tris[m]
        return idx, out


def shrink(outline, by):
    """A convex counterclockwise outline with every side moved in."""
    n = len(outline)
    lines = []
    for i in range(n):
        a, b = outline[i], outline[(i + 1) % n]
        dx, dz = b[0] - a[0], b[1] - a[1]
        far = math.hypot(dx, dz) or 1
        lines.append(((a[0] - dz / far * by, a[1] + dx / far * by), (dx / far, dz / far)))
    out = []
    for i in range(n):
        (p, d), (q, e) = lines[i - 1], lines[i]
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1e-6:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
        out.append((p[0] + d[0] * t, p[1] + d[1] * t))
    return out


def write_model(o, skeleton, mesh):
    o.i(len(skeleton.names))
    for name, parent, b, w in zip(skeleton.names, skeleton.parents, skeleton.local(skeleton.rest), skeleton.rest):
        o.text(name).i(parent).bone(b).f(*inverse_matrix(w))
    idx, sections = mesh.sections()
    o.i(len(mesh.p), len(idx), len(sections))
    for p, n, uv, w in zip(mesh.p, mesh.n, mesh.uv, mesh.w):
        w = (*w, *(((0, 0.),) * (4 - len(w))))
        o += struct.pack("<8f4B4f", *p, *n, *uv, *(b for b, _ in w), *(k for _, k in w))
    for n, uv in zip(mesh.n, mesh.uv):
        t = unit(cross(Z if abs(n[2]) < .9 else X, n))
        o += struct.pack("<15f4B", *t, *n, 1., *(uv * 4), 255, 255, 255, 255)
    o += struct.pack(f"<{len(idx)}I", *idx)
    for s in sections:
        o.i(*s)


# ---- pictures and materials
def texture(w, h, pixel, srgb=True):
    """BGRA with its smaller copies. pixel(x, y) gives r, g, b or r, g, b, a from 0 to 1."""
    rows = bytearray()
    for y in range(h):
        for x in range(w):
            c = pixel(x, y)
            a = c[3] if len(c) > 3 else 1
            rows += bytes(max(0, min(255, round(v * 255))) for v in (c[2], c[1], c[0], a))
    return image(w, h, bytes(rows), srgb)


def image(w, h, bgra, srgb=True, smaller=True):
    mips = [bytes(bgra)]
    mw, mh = w, h
    while smaller and (mw > 1 or mh > 1):
        last, nw, nh = mips[-1], max(1, mw // 2), max(1, mh // 2)
        b = bytearray(nw * nh * 4)
        for y in range(nh):
            r0, r1 = min(mh - 1, 2 * y) * mw * 4, min(mh - 1, 2 * y + 1) * mw * 4
            for x in range(nw):
                c0, c1 = min(mw - 1, 2 * x) * 4, min(mw - 1, 2 * x + 1) * 4
                for k in range(4):
                    b[(y * nw + x) * 4 + k] = (last[r0 + c0 + k] + last[r0 + c1 + k] + last[r1 + c0 + k] + last[r1 + c1 + k]) >> 2
        mips.append(bytes(b))
        mw, mh = nw, nh
    return (87, int(srgb), w, h, mips)


class Materials:
    def __init__(self):
        self.textures, self.list, self.surfaces = [], [], {}
        self.paints = {}  # the programs of the effects, by the place of their material: see fx.py

    def surface(self, metal, rough, shine=.5):
        key = (metal, rough, shine)
        if key not in self.surfaces:
            self.textures.append(texture(1, 1, lambda x, y: key, False))
            self.surfaces[key] = len(self.textures) - 1
        return self.surfaces[key]

    def picture(self, t):
        self.textures.append(t)
        return len(self.textures) - 1

    def add(self, name, tint, color=-1, mra=-1, mode=SOLID, options=0, tint2=(0., 0., 0.), ao=(0., 0., 0.), power=1., glow=0.):
        self.list.append((name, mode, color, -1, mra, tint, options, tint2, ao, power, glow))
        return len(self.list) - 1

    def write(self, o, paints=True):
        o.i(len(self.textures))
        for form, srgb, w, h, mips in self.textures:
            o.i(form, srgb, w, h, len(mips))
            for m in mips:
                o.i(len(m))
                o += m
        o.i(len(self.list))
        for name, mode, color, normal, mra, tint, options, tint2, ao, power, glow, *shine in self.list:
            o.text(name).i(mode, color, normal, mra).f(*tint).i(shine[0] if shine else -1, -1, -1, options).f(*tint2, *ao, power, glow)
        if paints:
            from .fx import write_paint
            o.i(len(self.list))
            for n in range(len(self.list)):
                if n in self.paints:
                    write_paint(o, self.paints[n])
                else:
                    o.i(0)


# ---- sounds
RATE = 44100


def noise(seconds, seed):
    r = random.Random(seed)
    return [r.uniform(-1, 1) for _ in range(int(seconds * RATE))]


def low(s, cut, turns=1):
    """Keeps what is under the cut; cut may be a function of the time."""
    for _ in range(turns):
        y, out = 0., []
        for i, x in enumerate(s):
            c = cut(i / RATE) if callable(cut) else cut
            y += (x - y) * (1 - math.exp(-2 * math.pi * c / RATE))
            out.append(y)
        s = out
    return s


def high(s, cut): return [a - b for a, b in zip(s, low(s, cut))]
def fade(s, tau, attack=.0005): return [x * min(1, i / RATE / attack) * math.exp(-i / RATE / tau) for i, x in enumerate(s)]


def tone(seconds, pitch, tau, shape=math.sin):
    """pitch: of the time, or a number."""
    a, out = 0., []
    for i in range(int(seconds * RATE)):
        t = i / RATE
        a += 2 * math.pi * (pitch(t) if callable(pitch) else pitch) / RATE
        out.append(shape(a) * math.exp(-t / tau) * min(1, t / .001))
    return out


def mixed(*parts):
    """Parts are (sound, gain, start)."""
    n = max(int(at * RATE) + len(s) for s, _, at in parts)
    out = [0.] * n
    for s, g, at in parts:
        k = int(at * RATE)
        for i, x in enumerate(s):
            out[k + i] += x * g
    return out


def pcm(s, peak=.9, drive=0.):
    if drive:
        s = [math.tanh(x * drive) for x in s]
    top = max(1e-9, max(abs(x) for x in s))
    n = len(s)
    tail = min(n, int(.01 * RATE))  # the end goes to silence, so it does not click
    return struct.pack(f"<{n}h", *(round(x / top * peak * 32767 * min(1, (n - 1 - i) / tail)) for i, x in enumerate(s)))


def write_event(o, name, sounds, gain=1., lag=0.):
    """One voice, with a variation for each sound (16-bit, one channel)."""
    o.text(name).i(1).f(gain, lag, 0., 0.).i(len(sounds))
    for s in sounds:
        o.i(1, RATE, len(s) // 2)
        o += s


def click(seed, pitch=2400, body=.02, seconds=.12):
    """Metal on metal: a magazine, a bolt."""
    return mixed((fade(high(noise(seconds, seed), 1500), body), .8, 0), (tone(seconds, pitch, body), .35, 0),
                 (tone(seconds, pitch * 1.52, body * .7), .25, 0), (tone(seconds, pitch * .31, body * 1.6), .5, 0))
