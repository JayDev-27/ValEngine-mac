"""The enemy of this project: the Wickguard, a sentinel with a lantern for a head, in glazed plates over a long coat.

It looks along x. Everything it does is worked out here, from where its feet, its hips and its gun have to be.
"""
import math

from . import art
from . import core as c
from . import guns
from .core import Materials, Mesh, ONE, Out, Skeleton, X, Y, Z

FPS = 24
WAYS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
THIGH, SHIN, UPPER, FORE = 44., 43., 29., 27.
SIDES = {"R": 1., "L": -1.}
STAND = dict(hips=(0., 0., 95.), lean=(0., 0., 0.), feet={"R": (-9., 13., 9.), "L": (11., -12., 9.)}, toes={"R": 0., "L": 0.})
CROUCH = dict(hips=(-4., 0., 58.), lean=(0., -12., 0.), feet={"R": (-26., 15., 9.), "L": (20., -13., 9.)}, toes={"R": -28., "L": 0.})


class Body:
    """The skeleton, and the places of all its bones for a posture."""

    def __init__(self):
        s = self.s = Skeleton()
        names = [("Root", None), ("Pelvis", "Root")]
        for k in "RL":
            names += [(k + "_Hip", "Pelvis"), (k + "_Knee", k + "_Hip"), (k + "_Foot", k + "_Knee"), (k + "_Toe", k + "_Foot")]
        names += [("Coat_B", "Pelvis"), ("Spine1", "Pelvis"), ("Spine2", "Spine1"), ("Neck", "Spine2"), ("Head", "Neck"), ("MasterWeaponAim", "Spine2"),
                  ("R_Weapon_HandTarget", "MasterWeaponAim"), ("L_Weapon_HandOffset", "MasterWeaponAim"),
                  ("R_Hand_IKpv_IUE", "Spine2"), ("L_Hand_IKpv_IUE", "Spine2")]
        for k in "RL":
            names += [(k + "_Shoulder", "Spine2"), (k + "_Elbow", k + "_Shoulder"), (k + "_Hand", k + "_Elbow")]
        names.append(("R_WeaponPoint", "R_Hand"))
        self.hold = ((ONE, (30., 9., 143.)), (-3.6, 1.1, -3.6), (16., -3.6, -2.))  # the gun, and the two wrists in it
        rest = self.world([n for n, _ in names], **STAND)
        for (n, p), (q, at) in zip(names, rest):
            s.add(n, p, at, q)
        self.below = [i for i, n in enumerate(s.names) if not self.is_upper(i)]
        self.above = [i for i in range(len(s.names)) if i not in self.below]

    def is_upper(self, i):
        while i >= 0:
            if self.s.names[i] == "Spine1":
                return True
            i = self.s.parents[i]
        return False

    def world(self, names, hips, lean, feet, toes, turn=ONE, hold=None, drop=0., reach_left=None, limp=0., coat=0.):
        """turn: of the chest over the hips; drop: the gun goes down; limp: the arms hang."""
        gun, right, left = hold or self.hold
        w = {"Root": (ONE, (0., 0., 0.))}
        base = c.euler(*lean)
        w["Pelvis"] = (base, hips)
        for k, side in SIDES.items():
            hip = c.add(hips, c.rot(base, (0., 10.5 * side, -3.)))
            knee, foot = c.bend(hip, feet[k], THIGH, SHIN, c.unit((1., .16 * side, .1)))
            w[k + "_Hip"] = (c.frame(c.sub(knee, hip), X), hip)
            w[k + "_Knee"] = (c.frame(c.sub(foot, knee), X), knee)
            q = c.euler(0, toes[k], 7 * side)
            w[k + "_Foot"] = (q, foot)
            w[k + "_Toe"] = (q, c.add(foot, c.rot(q, (13., 0., -4.))))
        w["Coat_B"] = (c.qmul(base, c.euler(0, -coat)), c.add(hips, c.rot(base, (-8., 0., 4.))))
        up = c.qmul(base, turn)
        half = c.qmul(base, c.slerp(ONE, turn, .5))
        s1 = c.add(hips, c.rot(base, (0., 0., 13.)))
        s2 = c.add(s1, c.rot(half, (1., 0., 20.)))
        w["Spine1"], w["Spine2"] = (half, s1), (up, s2)
        neck = c.add(s2, c.rot(up, (0., 0., 25.)))
        w["Neck"] = (up, neck)
        w["Head"] = (up, c.add(neck, c.rot(up, (1.5, 0., 8.))))
        chest0 = (ONE, (1., 0., 128.))  # where the chest is at rest: the gun goes with it
        place = c.inside(c.within(gun, chest0), (up, s2))
        place = (place[0], c.add(place[1], (0., 0., -drop)))
        w["MasterWeaponAim"] = (up, s2)
        targets = {"R": c.add(place[1], c.rot(place[0], right)), "L": c.add(place[1], c.rot(place[0], reach_left or left))}
        w["R_Weapon_HandTarget"] = (place[0], targets["R"])
        w["L_Weapon_HandOffset"] = (place[0], targets["L"])
        for k, side in SIDES.items():
            a = c.add(s2, c.rot(up, (0., 19. * side, 17.)))
            pole = c.rot(up, (-.15, .55 * side, -1.))
            hang = c.add(a, c.rot(up, (14., 16. * side, -48.)))
            goal = c.lerp(targets[k], hang, limp)
            e, hand = c.bend(a, goal, UPPER, FORE, pole)
            w[k + "_Shoulder"] = (c.frame(c.sub(e, a), Z), a)
            w[k + "_Elbow"] = (c.frame(c.sub(hand, e), Z), e)
            w[k + "_Hand"] = (place[0], hand)
            w[k + "_Hand_IKpv_IUE"] = (ONE, c.add(a, c.mul(pole, 60.)))
        w["R_WeaponPoint"] = (place[0], c.sub(w["R_Hand"][1], c.rot(place[0], right)))
        return [w[n] for n in names]

    def pose(self, **k):
        return self.s.local(self.world(self.s.names, **k))


# ---- its looks
def materials():
    m = Materials()
    cloth = m.picture(art.texture(art.clamp(art.rgb((.15, .17, .27)) * (.7 + .6 * art.clouds(256, 40, 3, 2, 90)[..., None]) * (.8 + .4 * art.strokes(256, 9)[..., None]))))
    glaze = art.rgb((.90, .87, .80)) * (.86 + .22 * art.strokes(256, 5)[..., None])
    line, _ = art.cells(256, 4, 12, 1.)
    glaze = art.paint(glaze, (.74, .50, .22), (1 - art.step(.0, .018, line)) * art.step(.48, .55, art.clouds(256, 3, 8)))  # cracks mended with gold
    ceramic = m.picture(art.texture(glaze))
    copper = m.picture(art.texture(art.metal(128, (.70, .42, .26), 6, 1, .15, False)))
    leather = m.picture(art.texture(art.clamp(art.rgb((.27, .18, .13)) * (.6 + .8 * art.clouds(128, 20, 7, 4)[..., None]))))
    sash = m.picture(art.texture(art.weave(128, (.78, .24, .16), (.60, .15, .12), 8, 4)))
    return m, dict(cloth=m.add("Coat", (1., 1., 1.), cloth, m.surface(0., .9, .2)), plate=m.add("Glaze", (1., 1., 1.), ceramic, m.surface(0., .28, .9)),
                   copper=m.add("Copper", (1., 1., 1.), copper, m.surface(.9, .35)), leather=m.add("Leather", (1., 1., 1.), leather, m.surface(0., .7)),
                   sash=m.add("Sash", (1., 1., 1.), sash, m.surface(0., .9, .2)), flame=m.add("Flame", (1., .62, .22), -1, m.surface(0., .8), options=64),
                   dark=m.add("Shade", (.02, .02, .03), -1, m.surface(0., .8, .2)))


def figure(b, k):
    """Each piece is drawn where it is at rest, on its bone."""
    m, s = Mesh(), b.s
    m.texel = 34.
    rest = {n: s.rest[i] for i, n in enumerate(s.names)}

    def on(bone, material):
        m.bone, m.material, m.place = s[bone], k[material], rest[bone]
        return m

    def free(material):
        m.material, m.place = k[material], (ONE, (0., 0., 0.))
        return m

    w = lambda *q: tuple((s[n], v) for n, v in q)
    # legs: cloth under plates
    for side, y in SIDES.items():
        hip, knee, foot = (rest[side + n][1] for n in ("_Hip", "_Knee", "_Foot"))
        free("cloth").capsule(hip, knee, 9.2, 6.4, 14, (w((side + "_Hip", 1.)), w((side + "_Hip", .5), (side + "_Knee", .5))))
        m.capsule(knee, foot, 6.3, 4.4, 14, (w((side + "_Hip", .5), (side + "_Knee", .5)), w((side + "_Knee", 1.))))
        # here x goes down the limb and z to the front
        on(side + "_Hip", "plate").blob((19., 3.5 * y, 4.5), (15., 6.5, 5.5), sides=16, rows=10, power=.8)
        on(side + "_Hip", "copper").tube((32., 0, 0), (35., 0, 0), 8.0, 7.7, 16)
        on(side + "_Knee", "plate").blob((0., 0., 5.5), (6.5, 5.6, 4.2), power=.8)
        m.side([(7., 1.), (35., 1.5), (36., 6.2), (20., 8.4), (8., 7.6)], -4.8, 4.8, 2.)
        on(side + "_Knee", "copper").side([(10., 7.5), (33., 6.), (33., 7.), (20., 9.3), (10., 8.4)], -.9, .9, .3)
        on(side + "_Foot", "leather").blob((1.5, 0., -1.), (8., 5.4, 8.), power=.75)
        m.side([(-8., -9.), (12., -9.), (13., -2.), (2., 3.), (-7., 2.)], -5., 5., 1.6)
        on(side + "_Toe", "leather").blob((3., 0., -1.), (9.5, 5.2, 4.4), power=.7)
        on(side + "_Toe", "copper").blob((9., 0., -.6), (4.6, 4.6, 3.6), power=.75)
    # the coat: long tails that follow the legs a little
    free("cloth").blob((0., 0., 97.), (12.5, 16.5, 12.), sides=20, rows=10, power=.85, weight=lambda p: w(("Pelvis", 1.)))
    rows, n = 6, 22
    grid = []
    for r in range(rows + 1):
        h, line = r / rows, []
        for q in range(n + 1):
            a = math.radians(38 + 284 * q / n)  # open in front
            wide = 1 + .55 * h + .07 * h * math.sin(a * 9)
            p = (math.cos(a) * 14.5 * wide - 3 * h, math.sin(a) * 18 * wide, 106 - 62 * h)
            side = "R" if p[1] > 0 else "L"
            leg = .55 * h * max(0., min(1., abs(p[1]) / 14)) * (1 if math.cos(a) > -.6 else .45)
            tail = .9 * h * max(0., -math.cos(a)) * (1 - leg)
            line.append(m.vertex(p, (math.cos(a), math.sin(a) * .8, .25), (q / n * 3, h * 2), w((side + "_Hip", leg), ("Coat_B", tail), ("Pelvis", 1 - leg - tail))))
        grid.append(line)
    for r in range(rows):
        for q in range(n):
            m.tri(grid[r][q], grid[r][q + 1], grid[r + 1][q])
            m.tri(grid[r][q + 1], grid[r + 1][q + 1], grid[r + 1][q])
    on("Pelvis", "sash").tube((0., 0., 5.), (0., 0., 13.), 15.5, 15.2, 22, False)
    on("Pelvis", "copper").side([(13.5, 4.), (18., 5.), (18.5, 9.), (18., 13.), (13.5, 14.)], -4.5, 4.5, 1.)
    on("Pelvis", "sash").side([(13.8, -24.), (15.8, -24.), (16.6, 5.), (14.6, 5.)], -4., 3., .6)
    for y in (-1, 1):
        on("Pelvis", "leather").box((-2., y * 17.5 - 3., -7.), (8., y * 17.5 + 3., 5.), 1.2)
    # chest
    free("cloth").tube((0., 0., 106.), (1., 0., 130.), 13.5, 15.5, 22, False, (w(("Pelvis", .5), ("Spine1", .5)), w(("Spine2", 1.))))
    on("Spine2", "cloth").blob((0., 0., 8.), (12.5, 18.5, 17.), sides=22, rows=12, power=.82)
    on("Spine2", "plate").blob((3.8, 0., 7.), (11.5, 15.8, 13.5), sides=22, rows=12, power=.74)
    on("Spine2", "plate").blob((-4.5, 0., 9.), (11., 15.5, 14.), sides=20, rows=10, power=.74)
    on("Spine1", "plate").blob((3.5, 0., 9.), (11.5, 12.4, 6.5), sides=20, rows=8, power=.72)
    on("Spine2", "copper").tube((13.6, 0., 8.), (16.4, 0., 8.), 5.2, 4.4, 8, True, None, 3.)
    on("Spine2", "flame").blob((15.0, 0., 8.), (1.6, 2.9, 2.9), sides=10, rows=8)
    for y in (-1, 1):
        on("Spine2", "copper").side([(12.5, 13.), (14.8, 12.), (12., 20.), (9., 22.)], y * 6., y * 8., .4)
    on("Spine2", "leather").box((-19., -9.5, -6.), (-12., 9.5, 17.), 2.)  # a pack with its oil
    for y in (-5.2, 5.2):
        on("Spine2", "copper").tube((-20.5, y, -4.), (-20.5, y, 15.), 3.4, 3.4, 12)
        on("Spine2", "flame").tube((-20.5, y, 4.), (-20.5, y, 7.), 3.55, 3.55, 12, False)
    # a short cloak over the left shoulder
    on("Spine2", "sash")
    grid = []
    for r in range(6):
        h, line = r / 5, []
        for q in range(13):
            a = math.radians(-172 + 164 * q / 12)
            wide = 1 + .25 * h + .05 * math.sin(a * 11) * h
            line.append(m.vertex((math.cos(a) * 14.5 * wide, math.sin(a) * (20 + 6 * h) * wide, 23 - 31 * h), (math.cos(a), math.sin(a), .5), (q / 4, h)))
        grid.append(line)
    for r in range(5):
        for q in range(12):
            m.tri(grid[r][q], grid[r][q + 1], grid[r + 1][q])
            m.tri(grid[r][q + 1], grid[r + 1][q + 1], grid[r + 1][q])
    on("Spine2", "cloth").tube((0., 0., 20.), (0., 0., 30.), 11., 7.5, 18, False)
    on("Spine2", "copper").tube((0., 0., 24.), (0., 0., 26.5), 10.4, 9.4, 18)
    # arms
    for side, y in SIDES.items():
        a, e, h = (rest[side + n][1] for n in ("_Shoulder", "_Elbow", "_Hand"))
        free("cloth").capsule(a, e, 6.6, 5.1, 14, (w((side + "_Shoulder", 1.)), w((side + "_Shoulder", .5), (side + "_Elbow", .5))))
        m.capsule(e, h, 5.0, 3.7, 14, (w((side + "_Shoulder", .5), (side + "_Elbow", .5)), w((side + "_Elbow", 1.))))
        on(side + "_Shoulder", "plate").blob((3.5, 1.5 * y, 1.5), (9.5, 8.2, 8.0), sides=18, rows=10, power=.82)
        on(side + "_Shoulder", "copper").tube((11.5, 0., 0.), (13.5, 0., 0.), 7.3, 7.0, 16)
        on(side + "_Elbow", "plate").blob((13., 0., 0.), (11., 5.6, 5.6), sides=16, rows=10, power=.75)
        on(side + "_Elbow", "copper").tube((22.5, 0., 0.), (25., 0., 0.), 4.9, 4.6, 16)
        m.bone, m.material, m.place = s[side + "_Hand"], k["leather"], rest[side + "_Hand"]
        if side == "R":  # closed on the grip, as seen in the space of the gun
            m.blob((1., .6, 1.), (3.4, 3.0, 4.6), c.euler(0, 12), 14, 8, .8)
            for f in range(3):
                z = 1. - f * 2.1
                m.capsule((2.4, 1.6, z), (6.4, .8, z), 1.15)
                m.capsule((6.4, .8, z), (5.6, -2.6, z), 1.1, .95)
            m.capsule((2.6, 1.6, 3.), (8.6, .6, 2.8), 1.1, .9)
            m.capsule((.6, -1.6, 4.), (5.8, -2.7, 4.2), 1.25, 1.)
        else:
            m.blob((4.6, 2.4, 1.2), (5.2, 3.3, 2.2), c.euler(0, 0, 8), 14, 8, .8)
            for f in range(4):
                x = 3.6 + f * 2.1
                m.capsule((x, 4.6, 1.8), (x + .4, 6.9, 3.4), 1.1)
                m.capsule((x + .4, 6.9, 3.4), (x + .3, 6.2, 6.6), 1.05, .85)
            m.capsule((2.4, .8, 2.), (6., .4, 5.6), 1.25, .95)
    # the head: a lantern under a wide cap
    on("Neck", "leather").tube((0., 0., -3.), (1.5, 0., 7.), 5.2, 4.8, 14)
    q = on("Head", "copper")
    q.tube((0., 0., -.5), (0., 0., 2.5), 7.6, 8.8, 10)
    on("Head", "flame").tube((0., 0., 2.4), (0., 0., 15.5), 6.2, 7.4, 10, False)
    on("Head", "plate").blob((-3.2, 0., 9.), (7.2, 8.6, 8.8), sides=18, rows=10, power=.78)
    for a in (-66, -24, 24, 66):  # the bars in front of the light
        t = math.radians(a)
        on("Head", "copper").tube((8.2 * math.cos(t), 8.2 * math.sin(t), 1.5), (9.2 * math.cos(t), 9.2 * math.sin(t), 16.5), .95, .95, 8)
    on("Head", "copper").tube((0., 0., 8.3), (0., 0., 9.7), 8.9, 8.9, 18, False)
    on("Head", "plate").tube((0., 0., 15.5), (0., 0., 18.), 13.5, 11.5, 20)
    on("Head", "plate").tube((0., 0., 18.), (0., 0., 23.), 10.8, 4.2, 20)
    on("Head", "copper").tube((0., 0., 15.), (0., 0., 15.8), 13.9, 13.9, 20)
    on("Head", "copper").tube((0., 0., 23.), (0., 0., 25.5), 2.6, 1.2, 10)
    on("Head", "sash").side([(-11., 4.), (-9.5, 4.), (-10.5, 16.), (-12., 16.)], -2.5, 2.5, .4)
    m.place = (ONE, (0., 0., 0.))
    return m


# ---- movements
def steps(way, travel, lift, hips, lean, t, crouched=False):
    """The posture at the fraction t of a stride toward an angle."""
    a = math.radians(way * 45)
    dx, dy = math.cos(a), math.sin(a)
    feet, toes = {}, {}
    for k, side in SIDES.items():
        f = (t + (.5 if k == "L" else 0)) % 1
        if f < .5:
            s, z, toe = 1 - f * 4, 0., 0.
        else:
            u = (f - .5) * 2
            s, z, toe = -math.cos(math.pi * u), math.sin(math.pi * u) ** .8 * lift, -38 * math.sin(math.pi * min(1, u * 1.5)) * (1 if not crouched else .5)
        if .38 < f < .5:
            z, toe = (f - .38) * 40, -(f - .38) * 190
        gap = 9. if abs(dy) < .5 else 12.
        feet[k] = (dx * travel * s / 2 - 2., gap * side + dy * travel * s / 2, 9. + z)
        toes[k] = toe * (1 if dx > -.3 else -.45)
    bob = 2.2 * math.cos(4 * math.pi * t) * (.5 if crouched else 1)
    sway = 2. * math.cos(2 * math.pi * t)
    return dict(hips=(hips[0] + dx * 3, hips[1] + sway, hips[2] + bob), lean=(3.5 * dy * lean / 8 + 1.5 * math.cos(2 * math.pi * t), -lean * dx, 5 * math.cos(2 * math.pi * t + 1.6) * dx),
                feet=feet, toes=toes, coat=10 * max(0., dx) * travel / 90)


def fall(b, part, side, k):
    """Hit from a side, it goes down to the other, first on its knees."""
    a = {"Front": math.pi, "Back": 0., "Right": -math.pi / 2, "Left": math.pi / 2}[side]
    away = (math.cos(a), math.sin(a), 0.)
    bend = c.smooth(k / .30) * (1 - .75 * c.smooth((k - .30) / .45))
    down = c.smooth((k - .10) / .62) ** 1.6
    jolt = math.sin(math.pi * min(1, k / .35)) * (26 if part == "Head" else 14 if part == "Body" else 4)
    p = dict(STAND)
    lower = (34 if part != "Leg" else 46) * bend
    p.update(hips=c.add((0., 0., 95. - lower), c.mul(away, -6 * bend)), lean=(0., 0., 0.),
             turn=c.turn(c.cross(Z, away), jolt + 10 * down), limp=c.smooth(k / .5), coat=14 * bend)
    world = b.world(b.s.names, **p)
    q = c.turn(c.cross(Z, away), 86 * down)
    out = []
    for n, (r, t) in zip(b.s.names, world):
        if n == "Root":
            out.append((r, t))
            continue
        t = c.rot(q, t)
        out.append((c.qunit(c.qmul(q, r)), (t[0], t[1], max(4., t[2] + 13 * down))))
    return b.s.local(out)


def write_clip(o, b, seconds, frames, bones, additive=0):
    o.i(additive).f(seconds).i(len(frames), len(bones), *bones)
    for _ in range(2):
        for f in frames:
            for i in bones:
                o.bone(f[i])


def clips(b, held):
    """(name, seconds, frames, bones, additive) for all it can do."""
    out, n = [], len(b.s.names)
    still = lambda p, k: {**p, "hips": c.add(p["hips"], (0., 0., .7 * math.sin(2 * math.pi * k)))}
    film = lambda pose, count: [pose(k / (count - 1)) for k in range(count)]
    out.append(("Idle_LB", 3., film(lambda k: b.pose(**still(STAND, k)), 13), b.below, 0))
    out.append(("CrouchIdle_LB", 3., film(lambda k: b.pose(**still(CROUCH, k)), 13), b.below, 0))
    for w, name in enumerate(WAYS):
        out.append((f"Walk{name}_LB", .84, film(lambda k: b.pose(**steps(w, 62., 9., (0., 0., 92.), 3., k)), 21), b.below, 0))
        out.append((f"Run{name}_LB", .66, film(lambda k: b.pose(**steps(w, 92., 20., (0., 0., 90.), 9., k)), 17), b.below, 0))
        out.append((f"CrouchWalk{name}_LB", .9, film(lambda k: b.pose(**steps(w, 46., 8., (-3., 0., 60.), 12., k, True)), 21), b.below, 0))
    out.append(("Jump_LB", .7, film(lambda k: b.pose(hips=(0., 0., 95.), lean=(0., -5., 0.), coat=-16 * math.sin(math.pi * k),
                                                     feet={"R": (-16., 12., 9. + 24 * math.sin(math.pi * min(1, k * 1.2) * .5)), "L": (14., -11., 9. + 15 * math.sin(math.pi * min(1, k * 1.2) * .5))},
                                                     toes={"R": -35., "L": -22.}), 12), b.below, 0))
    kneel = dict(hips=(-6., 0., 50.), lean=(0., -16., 0.), feet={"R": (-34., 14., 11.), "L": (18., -12., 9.)}, toes={"R": -50., "L": 0.})

    def toward(k):
        mix = lambda u, v: c.lerp(u, v, c.smooth(k))
        return dict(hips=mix(STAND["hips"], kneel["hips"]), lean=mix(STAND["lean"], kneel["lean"]), feet={s: mix(STAND["feet"][s], kneel["feet"][s]) for s in "RL"},
                    toes={s: kneel["toes"][s] * c.smooth(k) for s in "RL"}, drop=42. * c.smooth(k))
    out.append(("DefusalStart_LB", .5, film(lambda k: b.pose(**toward(k)), 12), b.below, 0))
    out.append(("DefusalLoop_LB", 2., film(lambda k: b.pose(**still(kneel, k)), 9), b.below, 0))
    out.append(("DefusalStart_UB", .5, film(lambda k: b.pose(**toward(k)), 12), b.above, 0))
    out.append(("DefusalLoop_UB", 2., film(lambda k: b.pose(**{**toward(1.), "drop": 42 + 1.5 * math.sin(2 * math.pi * k)}), 9), b.above, 0))
    spine = [b.s["Spine1"], b.s["Spine2"], b.s["Neck"], b.s["Head"]]
    nothing = lambda: [c.bone((ONE, (0., 0., 0.)), (0., 0., 0.)) for _ in range(n)]

    def turned(degrees, of):  # the turns that are added to each bone, in the space of the model
        f = nothing()
        for i, share in of:
            f[i] = (c.slerp(ONE, degrees, share), (0., 0., 0.), (0., 0., 0.))
        return f
    breathe = lambda k: turned(c.turn(Y, -1.1 * math.sin(2 * math.pi * k)), [(spine[1], 1.), (spine[0], .5)])
    out.append(("Idle_UB", 3.2, film(breathe, 13), sorted(spine[:2]), 1))
    for part, hard in (("Body", 9.), ("Head", 17.), ("Leg", 5.)):
        for side, axis in (("Front", (0., -1., 0.)), ("Back", (0., 1., 0.)), ("Right", (1., 0., 0.)), ("Left", (-1., 0., 0.))):
            shape = lambda k: math.sin(math.pi * min(1., k * 1.05) ** .45)
            of = [(spine[3], 1.), (spine[2], .7)] if part == "Head" else [(spine[0], .5), (spine[1], 1.), (spine[2], 1.), (spine[3], 1.)]
            for small, much in (("", 1.), ("_Small", .55)):
                out.append((f"HitReact_{part}_{side}{small}", .36, film(lambda k: turned(c.turn(axis, hard * much * shape(k)), of), 10), sorted(i for i, _ in of), 1))
            out.append((f"Death_{part}_{side}", 1.25, film(lambda k: fall(b, part, side, k), 30), list(range(n)), 0))
    # aiming: all of the chest turns, half of it from the waist
    for w, (yaw, pitch) in enumerate(((0, 89), (89, 89), (89, 0), (89, -89), (0, -89), (-89, -89), (-89, 0), (-89, 89))):
        q = c.qmul(c.turn(Z, yaw), c.turn(Y, -pitch))
        f = turned(q, [(i, .5 if i == spine[0] else 1.) for i in b.above])
        for gun in held:
            for pre in ("", "Crouch"):
                out.append((f"{gun}{pre}Aim{WAYS[w]}_UB", 0., [f], b.above, 1))
    aim = b.s["MasterWeaponAim"]
    for gun, (hold, kick, mag) in held.items():
        p = [b.pose(**STAND, hold=hold)]
        out.append((gun + "IdlePose_UB", 0., p, b.above, 0))
        out.append((gun + "CrouchPose_UB", 0., p, b.above, 0))

        def shot(k):
            f = nothing()
            e = math.exp(-k * 5) * min(1., k * 12)
            f[aim] = (c.turn(Y, -2.6 * kick * e), (-4.2 * kick * e, 0., .5 * kick * e), (0., 0., 0.))
            f[spine[1]] = (c.turn(Y, -1.5 * kick * e), (0., 0., 0.), (0., 0., 0.))
            return f
        out.append((gun + "FireAdd", .24, film(shot, 9), sorted((aim, spine[1])), 2))

        def reload(k):
            left = hold[2]
            at = [(0, *left), (.16, *mag), (.30, mag[0] - 10, mag[1] - 8, mag[2] - 26), (.48, mag[0] - 10, mag[1] - 8, mag[2] - 26), (.60, *mag), (.68, *mag), (.85, *left), (1, *left)]
            tilt = c.smooth(k / .15) * (1 - c.smooth((k - .75) / .2))
            gun_ = (c.qmul(hold[0][0], c.euler(-18 * tilt, 16 * tilt, -6 * tilt)), c.add(hold[0][1], (0., 0., -5. * tilt)))
            return b.pose(**STAND, hold=(gun_, hold[1], left), reach_left=guns.track(at, k))
        out.append((gun + "Reload_UB", 2.2, film(reload, 34), b.above, 0))
    return out


def bot_file():
    b = Body()
    m, k = materials()
    paint = guns.Paint((.44, .20, .10), m)
    o, held = Out(b"TRB8"), {}
    o_guns = Out()
    for name in guns.GUNS:
        g = guns.Gun(name, paint)
        kind = g.p["kind"]
        guns.SHAPES[kind](g)
        x, z = g.muzzle
        g.mark("Muzzle", (x, 0, z))
        o_guns.text(name)
        c.write_model(o_guns, g.skeleton, g.mesh)
        o_guns.i(0, 0)  # the magazine and the sights are in the gun
        mag = g.skeleton["Magazine_Main"]
        frames = [g.skeleton.moved(Magazine_Main=(ONE, (-8 * c.smooth(u), -5 * c.smooth(u), -38 * c.smooth(u)))) for u in
                  (0, 0, 0, 0, .0, .5, 1, 1, 1, 1, 1, 1, 1, .5, 0, 0, 0, 0, 0, 0, 0, 0, 0)]
        for seconds, film in ((2.2, [[f[mag]] for f in frames]), (.12, [[g.skeleton.moved(Slide=(ONE, (-g.slide_back * u, 0., 0.)))[g.skeleton["Slide"]]] for u in (0, 1, 1, .5, 0)])):
            bone = mag if seconds > 1 else g.skeleton["Slide"]
            o_guns.i(1, 0).f(seconds).i(len(film), 1, bone)
            for f in film:
                o_guns.bone(f[0])
        o_guns.f(0., 0.).i(int(g.p.get("quiet", False)))
        short = kind in ("pistol", "revolver", "sawed")
        place = (c.euler(0, 0, 0), (47., 5., 146.) if short else (27., 9., 142.))
        kick = {"sniper": 2.2, "pump": 2., "double": 2.2, "revolver": 1.7, "sawed": 2., "lever": 1.7, "auto_shotgun": 1.5}.get(kind, 1.)
        mx, mz = g.mag_at
        held[name] = ((place, (-3.6, 1.1, -3.6), guns.Arms.wrist_of(g.left, g.left_style)), kick, (mx - 7., -3.4, mz - 9.))
    body = figure(b, k)
    m.write(o)
    c.write_model(o, b.s, body)
    o.i(len(guns.GUNS))
    o += o_guns
    o.i(len(b.s.names))
    for n, p in zip(b.s.names, b.s.parents):
        o.text(n).i(p)
    for _ in range(2):
        for bone in b.s.local(b.s.rest):
            o.bone(bone)
    boxes = [("Head", 1, (0., 0., 4.), (0., 0., 15.), 9.5), ("Neck", 0, (0., 0., -2.), (0., 0., 5.), 6.), ("Spine2", 0, (0., -8., 9.), (0., 8., 9.), 14.5),
             ("Spine1", 0, (0., -3., 6.), (0., 3., 10.), 14.), ("Pelvis", 0, (0., -6., 1.), (0., 6., 1.), 12.5)]
    for s in "RL":
        boxes += [(s + "_Hip", 2, (4., 0., 0.), (THIGH - 2, 0., 0.), 8.6), (s + "_Knee", 2, (0., 0., 1.), (SHIN - 4, 0., 1.), 7.), (s + "_Foot", 2, (-2., 0., -3.), (14., 0., -4.), 5.6),
                  (s + "_Shoulder", 0, (0., 0., 0.), (UPPER, 0., 0.), 6.8), (s + "_Elbow", 0, (0., 0., 0.), (FORE, 0., 0.), 5.6)]
    o.i(len(boxes))
    for bone, region, a, e, r in boxes:
        o.i(b.s[bone], region).f(*a, *e, r)
    all_ = clips(b, held)
    unique, names = [], []
    seen = {}
    for name, seconds, frames, bones, additive in all_:
        key = (id(frames[0]), seconds, additive)
        if key not in seen:
            seen[key] = len(unique)
            unique.append((seconds, frames, bones, additive))
        names.append((name, seen[key]))
    o.i(len(unique))
    for seconds, frames, bones, additive in unique:
        write_clip(o, b, seconds, frames, bones, additive)
    o.i(len(names))
    for name, which in names:
        o.text(name).i(which)
    # a thud on cloth, a bell on the lantern, and the glass that breaks
    thud = [c.pcm(c.mixed((c.fade(c.low(c.noise(.12, q), 900, 2), .025), 2., 0), (c.tone(.12, lambda t: 150 - 500 * t, .03), .8, 0), (c.click(q + 9, 1900, .01, .08), .3, 0)), .6) for q in (1, 2, 3)]
    bell = [c.pcm(c.mixed((c.tone(.38, f, .07), .8, 0), (c.tone(.38, f * 2.42, .04), .5, 0), (c.tone(.38, f * 3.9, .022), .35, 0), (c.fade(c.high(c.noise(.05, q), 3000), .006), .8, 0)), .7)
            for q, f in ((4, 1480), (5, 1560))]
    glass = c.pcm(c.mixed((c.tone(.7, 1480, .10), .6, 0), *((c.tone(.3, 2100 + 530 * q % 2600, .035), .30, .03 + .021 * q) for q in range(9)), (c.fade(c.high(c.noise(.3, 8), 3500), .05), .5, .01),
                          (c.tone(.6, lambda t: 220 - 130 * t, .14), .8, 0)), .75)
    o.i(3)
    c.write_event(o, "Original_Bot_Hit", thud)
    c.write_event(o, "Original_Bot_Head", bell)
    c.write_event(o, "Original_Bot_Kill", [glass])
    for seed, (name, p) in enumerate(guns.GUNS.items()):
        o.i(1)
        c.write_event(o, f"Original_Bot_{name}", [guns.shot_sound(p["boom"], p.get("quiet", False), 700 + seed)], .8)
        o.f(*(math.exp(-q / (7 if p.get("quiet") else 15)) for q in range(41)))
    return bytes(o)
