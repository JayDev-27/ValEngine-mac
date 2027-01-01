"""Hands with fingers that move by themselves: the ones of the abilities and of whoever defuses the spike (hands/Wushu.hands).

Space of a hand: the fingers along x, the back of the hand up in z and, in the right one, the thumb toward -y. Every pose is written
as for the right hand; the left one is its mirror.
"""
import math

from . import core as c
from . import guns
from .core import Mesh, ONE, Out, Skeleton, Z

EYE, UPPER, FORE, SHOULDER, POLE = guns.EYE, guns.UPPER, guns.FORE, guns.SHOULDER, guns.POLE
# where each finger begins, how much it opens to its side, the length of its bones and how thick it is
FINGERS = {
    "Index": ((8.6, -3.0, .35), -5., (4.5, 2.8, 2.2), 1.02), "Middle": ((9.0, -.95, .55), -1., (4.9, 3.1, 2.3), 1.05),
    "Ring": ((8.6, 1.1, .40), 3., (4.6, 2.9, 2.2), 1.0), "Pinky": ((7.8, 2.95, .0), 8., (3.7, 2.3, 1.9), .90),
}
THUMB = ((2.6, -2.5, -.7), (4.1, 3.2, 2.5), 1.15)
AWAY = (14., 20., -44., 0., -20., 0., 20., 30., 0.)  # a hand that is not seen


class Rig:
    """The bones and their places. A hand is forward, out and up from the eye (cm), roll, pitch and yaw (degrees), and how much the
    thumb and the fingers close and how much they spread (degrees)."""

    def __init__(self, paint):
        self.paint = paint
        self.g = self  # as guns.Arms.limb wants it
        s = self.skeleton = Skeleton()
        s.add("Root")
        s.add("Camera", "Root", (0, 0, EYE))
        for side in "RL":
            s.add(side + "_Shoulder", "Root")
            s.add(side + "_Elbow", side + "_Shoulder")
            s.add(side + "_Hand", side + "_Elbow")
            if side == "R":
                s.add("R_WeaponPoint", "R_Hand")
            for finger in ("Thumb", *FINGERS):
                for k in range(3):
                    s.add(f"{side}_{finger}{k + 1}", f"{side}_{finger}{k}" if k else side + "_Hand")
        rest = (36., 12., -14., 0., 0., 0., 8., 10., 1.)
        s.rest = self.world(rest, rest)

    def hand(self, side, v):
        """(wrist, rotation) in the space of the arms"""
        m = 1 if side == "R" else -1
        return (v[0], m * v[1], EYE + v[2]), c.euler(m * v[3], v[4], m * v[5])

    def world(self, right, left, point=None):
        out = [(ONE, (0., 0., 0.)), (ONE, (0., 0., EYE))]
        for side, v in (("R", right), ("L", left)):
            m = 1 if side == "R" else -1
            at, q = self.hand(side, v)
            a = SHOULDER[side]
            e, w = c.bend(a, at, UPPER, FORE, POLE[side])
            hand = (q, w)
            out += [(c.frame(c.sub(e, a), Z), a), (c.frame(c.sub(w, e), Z), e), hand]
            if side == "R":
                out.append((c.qunit(c.qmul(q, c.qinv(guns.IN_SOCKET))), c.add(w, c.rot(q, (8., 0., -2.8)))) if point is None
                           else (c.qunit(c.qmul(point[0], c.qinv(guns.IN_SOCKET))), point[1]))
            closes, curls, opens = v[6], v[7], v[8]
            (x, y, z), lengths, _ = THUMB
            place = c.inside((c.euler(m * 35, -14 - closes * .35, m * (-52 + closes * .25)), (x, m * y, z)), hand)
            out.append(place)
            for k, length in enumerate(lengths[:2]):
                place = c.inside((c.euler(0, -closes * (.25 + .2 * k), m * closes * (.45 + .25 * k)), (length, 0., 0.)), place)
                out.append(place)
            for i, ((x, y, z), way, lengths, _) in enumerate(FINGERS.values()):
                bends = curls * (1 + .07 * i)
                place = c.inside((c.euler(0, -bends * .85, m * way * opens), (x, m * y, z)), hand)
                out.append(place)
                for k, length in enumerate(lengths[:2]):
                    place = c.inside((c.euler(0, -bends * (1.05 if k == 0 else .7)), (length, 0., 0.)), place)
                    out.append(place)
        return out

    def draw(self):
        m, s, p = Mesh(), self.skeleton, self.paint
        self.mesh = m
        m.texel = 6.
        for side in "RL":
            k = 1 if side == "R" else -1
            m.place = (ONE, (0., 0., 0.))
            guns.Arms.limb(self, side)
            hand = s[side + "_Hand"]
            m.place, m.bone = s.rest[hand], hand
            m.material = p.glove
            m.capsule((-1.4, 0., 0.), (2.2, 0., -.1), 3.0, 2.7, 20)
            m.blob((4.9, 0., -.15), (5.1, 4.25, 1.75), ONE, 26, 14, .78)
            m.blob((3.6, k * -2.5, -1.15), (3.3, 1.75, 1.45), c.euler(0, 0, k * -28), 16, 10, .9)  # ball of the thumb
            m.blob((3.8, k * 2.6, -1.0), (3.4, 1.5, 1.3), ONE, 16, 10, .9)
            m.material = p.pad
            m.blob((4.9, 0., 1.15), (3.3, 3.1, .85), ONE, 20, 8, .62)
            m.blob((-1.8, 0., 0.), (1.9, 3.4, 3.3), ONE, 22, 10, .8)
            m.material = p.accent
            m.blob((-1.6, 0., 0.), (.55, 3.55, 3.45), ONE, 24, 8, .7)
            m.blob((4.9, 0., 1.72), (1.7, .55, .45), ONE, 14, 6, .7)
            for name, (_, lengths, thick) in {"Thumb": THUMB, **{f: v[1:] for f, v in FINGERS.items()}}.items():
                for q in range(3):
                    bone = s[f"{side}_{name}{q + 1}"]
                    m.place, m.bone, m.material = s.rest[bone], bone, p.glove
                    a, b = thick * (1 - .07 * q), thick * (1 - .07 * (q + 1))
                    m.capsule((0., 0., 0.), (lengths[q] - (.55 if q == 2 else 0.), 0., 0.), a, b * (.94 if q == 2 else 1.), 16)
                    m.material = p.pad
                    if q < 2:
                        m.blob((lengths[q] * .52, 0., a * .72), (lengths[q] * .30, a * .72, .42), ONE, 12, 6, .7)
                    if q == 0:
                        m.material = p.accent
                        m.tube((lengths[q] * .90, 0., 0.), (lengths[q] * 1.04, 0., 0.), a * 1.05, a * 1.05, 16)
        m.place = (ONE, (0., 0., 0.))
        return m

    def film(self, seconds, right, left, point=None, fps=30):
        """Poses over the time. right, left: what guns.track takes, or a pose that stays."""
        n = max(2, round(seconds * fps) + 1)
        at = lambda v, t: guns.track(v, t) if isinstance(v, list) else v
        out = []
        for k in range(n):
            t = seconds * k / (n - 1)
            out.append(self.skeleton.local(self.world(at(right, t), at(left, t), point(t) if point else None)))
        return out


def write_clip(o, seconds, frames, bones=None, additive=0):
    """As readClip takes it, for one body."""
    bones = range(len(frames[0])) if bones is None else bones
    o.i(additive).f(seconds).i(len(frames), len(bones), *bones)
    for f in frames:
        for b in bones:
            o.bone(f[b] if isinstance(f, list) else f)


def write_bones(o, s):
    o.i(len(s.names))
    for name, parent, b in zip(s.names, s.parents, s.local(s.rest)):
        o.text(name).i(parent).bone(b)


def hands_file():
    """TRH4: materials, the model, and nothing that moves by itself."""
    paint = guns.Paint((.16, .52, .56))
    rig = Rig(paint)
    o = Out(b"TRH4")
    paint.m.write(o)
    c.write_model(o, rig.skeleton, rig.draw())
    o.i(0, 0, 0, 0)  # held elsewhere, repeated, loose and driven
    o.i(0, 0, 0, 0, 0, 0)  # no effects
    return bytes(o)


def sway(o, size=1.):
    """(name, Out of a clip that is added) of what the whole body does to the hands; the things that float before them follow."""
    def clip(seconds, place, n=17):
        frames = []
        for k in range(n):
            out, up, roll = place(k / (n - 1))
            frames.append((c.euler(roll), (0., out * size, up * size), (0., 0., 0.)))
        q = Out()
        write_clip(q, seconds, frames, [0], 1)
        return q
    wave = lambda k, t=1: math.sin(2 * math.pi * k * t)
    return {
        "idle": clip(3.4, lambda k: (.10 * wave(k), .28 * wave(k + .2), 0.)),
        "run": clip(.66, lambda k: (1.0 * wave(k), -1.1 * abs(wave(k, .5)) + .5 + .25 * wave(k, 2), .7 * wave(k))),
        "walk": clip(.84, lambda k: (.5 * wave(k), -.5 * abs(wave(k, .5)) + .2, .3 * wave(k))),
        "jump": clip(.5, lambda k: (0., -1.8 * math.sin(math.pi * min(1, k * 1.5) * .5) + 3.1 * c.smooth(k), 0.)),
        "jumpland": clip(.42, lambda k: (0., -3.0 * math.sin(math.pi * k ** .55), 0.)),
        "aim.E": clip(.1, lambda k: (1.7, 0., 1.2), 2), "aim.W": clip(.1, lambda k: (-1.7, 0., -1.2), 2),
        "aim.N": clip(.1, lambda k: (0., 1.3, 0.), 2), "aim.S": clip(.1, lambda k: (0., -1.3, 0.), 2),
    }
