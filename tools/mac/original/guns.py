"""The twenty guns and the knife, drawn by this project: shapes, arms, movements and sounds.

Space of a gun: the barrel along x, the sights up in z, and the origin where the web of the right hand holds the grip.
"""
import math
import random

from . import core as c
from .core import Mesh, Skeleton, Out, Materials, ONE, X, Y, Z

EYE = 167.35  # height of the eyes in the model of the arms
IN_SOCKET = (.5, -.5, .5, .5)  # how the game turns a weapon over the bone of the hand

# kind, length of the barrel, its height, magazine, colour of the accent, loudness and pitch of the shot
GUNS = {
    "Classic": dict(kind="pistol", slide=17, accent=(.10, .42, .46), boom=(150, .09, 5200)),
    "Shorty": dict(kind="sawed", barrel=20, accent=(.50, .22, .08), boom=(85, .16, 3200)),
    "Frenzy": dict(kind="pistol", slide=15, mag=8, accent=(.55, .34, .05), boom=(185, .07, 6200)),
    "Ghost": dict(kind="pistol", slide=19, silencer=13, accent=(.20, .22, .30), boom=(120, .05, 1900), quiet=True),
    "Bandit": dict(kind="pistol", slide=20, heavy=True, accent=(.46, .12, .10), boom=(115, .12, 4300)),
    "Sheriff": dict(kind="revolver", barrel=19, accent=(.44, .29, .14), boom=(95, .17, 4200)),
    "Stinger": dict(kind="smg", barrel=10, mag="box", accent=(.60, .30, .06), boom=(190, .07, 6000)),
    "Spectre": dict(kind="smg", barrel=8, mag="curved", silencer=15, accent=(.16, .26, .42), boom=(140, .05, 2200), quiet=True),
    "Bucky": dict(kind="pump", barrel=44, accent=(.42, .26, .12), boom=(75, .20, 2900)),
    "Judge": dict(kind="auto_shotgun", barrel=26, mag="drum", accent=(.52, .10, .10), boom=(85, .16, 3300)),
    "Bulldog": dict(kind="bullpup", barrel=22, mag="box", accent=(.44, .40, .16), boom=(125, .11, 4700)),
    "Guardian": dict(kind="rifle", barrel=32, mag="short", accent=(.16, .36, .24), boom=(95, .16, 4300)),
    "Phantom": dict(kind="rifle", barrel=16, mag="box", silencer=18, accent=(.14, .32, .44), boom=(115, .07, 2300), quiet=True),
    "Vandal": dict(kind="rifle", barrel=27, mag="curved", accent=(.56, .12, .09), boom=(105, .14, 5000)),
    "Warden": dict(kind="rifle", barrel=30, mag="box", scope="short", accent=(.50, .44, .30), boom=(100, .15, 4500)),
    "Marshal": dict(kind="lever", barrel=50, scope="long", accent=(.42, .24, .11), boom=(90, .18, 4700)),
    "Outlaw": dict(kind="double", barrel=52, scope="long", accent=(.40, .20, .10), boom=(75, .22, 3900)),
    "Operator": dict(kind="sniper", barrel=52, mag="short", scope="long", accent=(.17, .34, .20), boom=(60, .32, 4100)),
    "Ares": dict(kind="lmg", barrel=34, mag="belt", accent=(.36, .36, .18), boom=(100, .13, 4300)),
    "Odin": dict(kind="lmg", barrel=40, mag="belt", big=True, accent=(.54, .36, .08), boom=(85, .15, 3900)),
}
KNIFE = {
    "automatica": [1], "equipar": [.75], "velocidade": [1.], "equipar.instantaneo": [.2], "equipar.rapido": [.25, 1.6],
    "faca": [.25], "mola1": [400, .75], "mola2": [1000, .55], "acompanha": [.8, .8],
    # when it lands, how long it takes, reach, and the damage in front and behind
    "faca.1": [.14, .5, 200, 0, 50, 75, 0], "faca.2": [.14, .5, 200, 0, 50, 75, 0], "faca.3": [.14, .55, 200, 0, 50, 75, 0],
    "faca.alt": [.36, 1.1, 200, 0, 75, 150, 0],
}


class Paint:
    """The materials that every gun asks for by name. looks: the ones of a collection of skins.py, over the common ones."""

    def __init__(self, accent, into=None, looks=None):
        from . import skins
        m = self.m = into or Materials()
        if looks:
            k = looks(m)
            skins.hands(m, k)
        else:
            k = skins.common(m, accent)
        self.__dict__.update(k)


class Gun:
    """A model under construction, with what the movements need to know about it."""

    def __init__(self, name, paint=None):
        self.name, self.p = name, GUNS.get(name, {})
        self.paint = paint or Paint(self.p.get("accent", (.1, .4, .45)))
        self.skeleton, self.mesh = Skeleton(), Mesh()
        self.skeleton.add("Root")
        self.moving = None  # the bone that goes back with the shot
        self.slide_back = 4.
        self.left = (18., 0., 1.)  # where the left hand holds
        self.left_style = "under"
        self.hold = (29., 10.5, -14.5)  # place before the eyes
        self.sight_at = None  # (x, z) of the point of aim
        self.muzzle, self.eject, self.mag_at = None, None, None

    def on(self, bone, material):
        self.mesh.bone, self.mesh.material = (self.skeleton[bone] if bone else 0), material
        return self.mesh

    def mark(self, name, at, parent="Root"):
        self.skeleton.add(name, parent, at)


def grip(g, back=True, tall=10.5):
    m = g.on("Root", g.paint.polymer)
    m.side([(-4.4, -tall), (.6, -tall - .6), (3.0, .6), (-2.2, 1.4)], -1.45, 1.45, .55)
    g.on("Root", g.paint.accent).side([(-3.9, -tall + 1.2), (-.3, -tall + .8), (1.5, -1.5), (-2.2, -1.)], -1.56, 1.56, .2)
    # guard of the trigger
    m = g.on("Root", g.paint.dark)
    m.box((2.6, -.45, -3.4), (8.2, .45, -2.8), .15)
    m.side([(8.0, -3.4), (8.7, -3.1), (8.7, .8), (8.0, .8)], -.45, .45, .15)
    m = g.on("Root", g.paint.steel)
    m.side([(4.6, .8), (4.0, -2.2), (4.6, -2.3), (5.6, .8)], -.3, .3, .1)


def silencer(g, x, z, length, r=1.75):
    g.on("Root", g.paint.polymer).tube((x, 0, z), (x + length, 0, z), r, r, 20, True, None, .6)
    m = g.on("Root", g.paint.accent)
    for k in (1.2, length - 1.8):
        m.tube((x + k, 0, z), (x + k + .7, 0, z), r + .08, r + .08, 20)
    return x + length


def iron(g, rear, front, z):
    """Open sights: two posts and one, with lit dots."""
    m = g.on("Root", g.paint.dark)
    m.box((rear, -1.0, z - 1.3), (rear + 1, -.42, z + .1), .1)
    m.box((rear, .42, z - 1.3), (rear + 1, 1.0, z + .1), .1)
    m.box((front, -.22, z - 1.3), (front + .8, .22, z), .05)
    m = g.on("Root", g.paint.glow)
    m.box((rear - .05, -.8, z - .45), (rear, -.6, z - .2))
    m.box((rear - .05, .6, z - .45), (rear, .8, z - .2))
    m.box((front - .05, -.13, z - .34), (front, .13, z - .08))
    g.sight_at = (rear, z)


def reflex(g, x, base):
    """A window with a point of light."""
    z = base + 3.0
    m = g.on("Root", g.paint.dark)
    m.box((x - 2.4, -1.7, base), (x + 2.6, 1.7, base + 1.), .25)
    m.box((x - .6, -1.95, base + .6), (x + .7, -1.6, z + 1.9), .12)
    m.box((x - .6, 1.6, base + .6), (x + .7, 1.95, z + 1.9), .12)
    m.box((x - .6, -1.95, z + 1.7), (x + .7, 1.95, z + 2.05), .12)
    g.on("Root", g.paint.accent).box((x - 2.0, -1.72, base + .25), (x + 2.2, 1.72, base + .6), .05)
    m = g.on("Root", g.paint.red)
    m.blob((x, 0, z), (.05, .11, .11), sides=10, rows=6)
    g.sight_at = (x, z)


def scope(g, x, base, long):
    z, n = base + 3.2, (15. if long else 9.)
    m = g.on("Root", g.paint.dark)
    m.tube((x - n * .62, 0, z), (x + n * .62, 0, z), 1.45, 1.45, 20, False)
    m.tube((x - n * .62 - 3, 0, z), (x - n * .62, 0, z), 2.0, 1.7, 20, True)
    m.tube((x + n * .62, 0, z), (x + n * .62 + 4.5, 0, z), 1.5, 2.5, 20, True)
    m.box((x - 1.1, -1.1, z + 1.), (x + 1.1, 1.1, z + 2.6), .3)
    m.box((x - .9, 1., z - .9), (x + .9, 2.5, z + .9), .3)
    for k in (-n * .4, n * .4):
        m.box((x + k - .8, -1.1, base - .2), (x + k + .8, 1.1, z - .6), .2)
    g.on("Root", g.paint.accent).tube((x + n * .62 + 3.6, 0, z), (x + n * .62 + 4.3, 0, z), 2.53, 2.56, 20, False)
    g.on("Root", g.paint.lens).tube((x + n * .62 + 4.45, 0, z), (x + n * .62 + 4.55, 0, z), 2.2, 2.2, 20)
    m.tube((x - n * .62 - 3.06, 0, z), (x - n * .62 - 3.0, 0, z), 1.7, 1.7, 20)
    g.sight_at = (x - n * .62 - 3, z)


def magazine(g, kind, x, z):
    """Its own bone, so the reload takes it out."""
    g.mark("Magazine_Main", (x, 0, z))
    g.mag_at = (x, z)
    m = g.on("Magazine_Main", g.paint.polymer)
    if kind == "curved":
        for k in range(5):
            a, b = k / 5, (k + 1) / 5
            fx = lambda t: x + 5.0 * t * t
            fz = lambda t: z - 15 * t
            m.side([(fx(b) - 2.4, fz(b)), (fx(b) + 2.6, fz(b) + 1.2 * b), (fx(a) + 2.6, fz(a) + 1.2 * a), (fx(a) - 2.4, fz(a))], -1.2, 1.2, .25)
        g.on("Magazine_Main", g.paint.accent).side([(x + 2.3, z - 15.8), (x + 8.1, z - 14.2), (x + 8.0, z - 13.0), (x + 2.2, z - 14.6)], -1.4, 1.4, .25)
    elif kind in ("box", "short"):
        d = 14 if kind == "box" else 8
        m.side([(x - 2.6, z - d), (x + 2.8, z - d + .6), (x + 2.6, z), (x - 2.6, z)], -1.25, 1.25, .3)
        g.on("Magazine_Main", g.paint.accent).side([(x - 2.9, z - d - .9), (x + 3.0, z - d - .3), (x + 2.9, z - d + .7), (x - 2.8, z - d + .2)], -1.45, 1.45, .25)
        m = g.on("Magazine_Main", g.paint.dark)
        for k in range(3):
            m.box((x - 1.8, -1.33, z - d * (.3 + .2 * k) - .4), (x + 1.8, 1.33, z - d * (.3 + .2 * k)), .05)
    elif kind == "drum":
        m.tube((x, -3.4, z - 6.2), (x, 3.4, z - 6.2), 6.0, 6.0, 28)
        m.box((x - 2.4, -1.6, z - 3), (x + 2.4, 1.6, z), .2)
        g.on("Magazine_Main", g.paint.accent).tube((x, -3.6, z - 6.2), (x, 3.6, z - 6.2), 3.4, 3.4, 24)
    elif kind == "belt":
        m.box((x - 5.5, -4.6, z - 12), (x + 5.5, 3.6, z), .7)
        g.on("Magazine_Main", g.paint.accent).box((x - 4.2, -4.75, z - 10), (x + 4.2, 3.75, z - 7.6), .2)
        m = g.on("Magazine_Main", g.paint.brass)
        for k in range(6):
            a = k / 5
            m.tube((x - 3.0, -3.4 - .6 * math.sin(a * 3), z + .4 + a * 4.4), (x + 3.0, -3.4 - .6 * math.sin(a * 3), z + .4 + a * 4.4), .42, .2, 10)
    elif kind == "pistol":
        m.side([(x - 4.1, z - 10.6), (x - .5, z - 11.2), (x + 2.6, z), (x - 1.2, z)], -1.0, 1.0, .2)
        g.on("Magazine_Main", g.paint.dark).side([(x - 4.9, z - 12.2), (x + .3, z - 12.9), (x + .6, z - 11.3), (x - 4.5, z - 10.7)], -1.6, 1.6, .25)


def pistol(g):
    p, heavy = g.p, g.p.get("heavy")
    n, w = p["slide"], 1.75 if heavy else 1.5
    top = 5.6 if heavy else 5.0
    grip(g)
    m = g.on("Root", g.paint.polymer)
    m.side([(-3.0, .4), (n - 2.5, .4), (n - 1.6, 2.2), (-3.0, 2.2)], -w + .15, w - .15, .3)
    magazine(g, "pistol", 0, .2)
    if p.get("mag"):
        g.on("Magazine_Main", g.paint.polymer).side([(-5.6, -18), (-1.8, -18.7), (-.2, -12.4), (-4.4, -11.8)], -1.0, 1.0, .2)
    g.mark("Slide", (0, 0, 3))
    g.moving = "Slide"
    m = g.on("Slide", g.paint.steel if heavy else g.paint.dark)
    m.side([(-4.2, 2.3), (n - 1.2, 2.3), (n - .2, 3.2), (n - .4, top), (-3.9, top)], -w, w, .4)
    for k in range(5):
        g.on("Slide", g.paint.black).box((-3.3 + k * .75, -w - .03, 2.9), (-3.0 + k * .75, w + .03, top - .6))
    g.on("Slide", g.paint.accent).box((3.4, -w - .05, 2.9), (n - 3, w + .05, 3.5), .05)
    g.on("Root", g.paint.steel).tube((n - 2, 0, 3.8), (n + .8, 0, 3.8), .75, .75, 16, True, None, .45)
    end = n + .8
    if p.get("silencer"):
        end = silencer(g, n + .6, 3.8, p["silencer"], 1.6)
    m = g.on("Slide", g.paint.dark)
    z = top + 1.15
    m.box((-3.4, -.95, top - .1), (-2.5, -.38, z), .08)
    m.box((-3.4, .38, top - .1), (-2.5, .95, z), .08)
    m.box((n - 2.4, -.2, top - .1), (n - 1.5, .2, z), .05)
    m = g.on("Slide", g.paint.glow)
    m.box((-3.45, -.76, z - .42), (-3.4, -.56, z - .2))
    m.box((-3.45, .56, z - .42), (-3.4, .76, z - .2))
    m.box((n - 2.45, -.12, z - .3), (n - 2.4, .12, z - .08))
    g.sight_at = (-3.4, z)
    g.muzzle, g.eject = (end, 3.8), (4., w, 4.4)
    g.left, g.left_style = (1.0, -1.4, -3.4), "wrap"
    g.hold = (39., 9.5, -12.5)


def revolver(g):
    n = g.p["barrel"]
    grip(g, tall=10)
    g.on("Root", g.paint.steel).side([(-3.2, .6), (9.6, .6), (9.6, 6.0), (-1.2, 6.0), (-3.2, 3.6)], -1.2, 1.2, .35)
    g.mark("Magazine_Main", (4.6, 0, 3.2))
    g.mag_at = (4.6, 3.2)
    m = g.on("Magazine_Main", g.paint.dark)
    m.tube((1.4, 0, 3.2), (7.8, 0, 3.2), 2.35, 2.35, 24)
    for k in range(6):
        a = k * math.pi / 3
        g.on("Magazine_Main", g.paint.brass).tube((1.2, 1.5 * math.sin(a), 3.2 + 1.5 * math.cos(a)), (1.45, 1.5 * math.sin(a), 3.2 + 1.5 * math.cos(a)), .55, .55, 12)
        g.on("Magazine_Main", g.paint.black).side([(3.4, 3.2 + 2.1), (7.9, 3.2 + 2.1), (7.9, 3.2 + 2.42), (3.9, 3.2 + 2.42)], -.35, .35) if k == 0 else None
    g.on("Root", g.paint.steel).side([(9.4, 2.0), (n + 6, 2.6), (n + 6, 6.2), (9.4, 6.0)], -1.15, 1.15, .4)
    g.on("Root", g.paint.accent).box((11, -1.22, 2.9), (n + 4, 1.22, 3.5), .05)
    g.on("Root", g.paint.steel).tube((n + 5.9, 0, 4.7), (n + 6.6, 0, 4.7), .95, .95, 18, True, None, .58)
    g.mark("Slide", (-2.4, 0, 4.4))
    g.moving, g.slide_back = "Slide", 1.2
    g.on("Slide", g.paint.dark).side([(-2.6, 3.6), (-1.2, 4.2), (-1.8, 6.4), (-3.4, 6.9), (-3.6, 6.2)], -.45, .45, .12)
    iron(g, -.8, n + 4.4, 7.3)
    g.muzzle, g.eject = (n + 6.6, 4.7), (4., 1.4, 4.)
    g.left, g.left_style = (1.0, -1.4, -3.4), "wrap"
    g.hold = (38., 9.5, -13.)


def stock(g, x, z, far, accent=True):
    m = g.on("Root", g.paint.polymer)
    m.side([(x - far, z - 8.6), (x - far + 2.4, z - 9.0), (x, z - 2.6), (x, z + .6), (x - far, z + .8)], -1.5, 1.5, .5)
    g.on("Root", g.paint.dark).box((x - far - 1.3, -1.7, z - 9), (x - far + .1, 1.7, z + 1.1), .5)
    if accent:
        g.on("Root", g.paint.accent).side([(x - far + 2.2, z - 6.4), (x - far + 3.6, z - 6.6), (x - 2.4, z - 2.2), (x - 2.4, z - .6), (x - far + 2.2, z - .6)], -1.58, 1.58, .1)


def bolt(g, x, z, y=1.9, back=5.):
    g.mark("Slide", (x, 0, z))
    g.moving, g.slide_back = "Slide", back
    m = g.on("Slide", g.paint.steel)
    m.box((x - 3.2, y - .25, z - .7), (x + 2.6, y + .1, z + .7), .1)
    m.tube((x + 1.8, y, z), (x + 1.8, y + 2.0, z + .2), .42, .5, 12)


def body(g, front, low=.8, top=7.2, w=1.9):
    """The two halves of a receiver, with a rail over it."""
    g.on("Root", g.paint.dark).side([(-4.4, 1.0), (front - 1.5, low), (front, low + 1), (front, 4.4), (-4.4, 4.4)], -w, w, .4)
    g.on("Root", g.paint.polymer).side([(-4.8, 4.3), (front, 4.3), (front, top - .8), (front - 1, top), (-3.4, top), (-4.8, top - 1.4)], -w - .12, w + .12, .5)
    m = g.on("Root", g.paint.dark)
    m.box((-3, -.95, top - .1), (front + 9, .95, top + .45), .1)
    for k in range(int((front + 10) / 1.7)):
        m.box((-2.6 + k * 1.7, -1.05, top + .4), (-1.7 + k * 1.7, 1.05, top + .85), .06)


def handguard(g, a, b, z=4.6, r=2.3):
    m = g.on("Root", g.paint.polymer)
    m.side([(a, z - r), (b - 1.4, z - r), (b, z - r + 1.2), (b, z + r), (a, z + r)], -r * .82, r * .82, .8)
    m = g.on("Root", g.paint.accent)
    m.side([(a + 1.2, z - .2), (b - 2.2, z - .2), (b - 1.4, z + .7), (a + 2.2, z + .7)], -r * .82 - .06, r * .82 + .06, .05)
    m = g.on("Root", g.paint.black)
    for k in range(int((b - a - 3) / 2.6)):
        m.side([(a + 1.6 + k * 2.6, z - 1.5), (a + 3.0 + k * 2.6, z - 1.5), (a + 3.5 + k * 2.6, z - .8), (a + 2.1 + k * 2.6, z - .8)], -r * .82 - .03, r * .82 + .03)


def barrel(g, a, b, z=4.6, r=.85, brake=True):
    g.on("Root", g.paint.steel).tube((a, 0, z), (b, 0, z), r, r, 18, True, None, .45)
    if brake:
        m = g.on("Root", g.paint.dark)
        m.tube((b - 4, 0, z), (b + .2, 0, z), r + .55, r + .55, 18, True, None, .5)
        for k in range(3):
            g.on("Root", g.paint.black).box((b - 3.3 + k * 1.1, -r - .6, z - .25), (b - 2.8 + k * 1.1, r + .6, z + .25))
    return b + .2


def rifle(g):
    p = g.p
    front = 17
    grip(g)
    body(g, front)
    handguard(g, front, front + 19)
    end = barrel(g, front + 18, front + 19 + p["barrel"] * .55, brake=not p.get("silencer"))
    if p.get("silencer"):
        end = silencer(g, end - 1, 4.6, p["silencer"])
    stock(g, -4.6, 4.8, 17)
    magazine(g, p["mag"], 11.4, .9)
    bolt(g, 8, 5.6)
    if p.get("scope"):
        scope(g, 7, 7.9, False)
    else:
        reflex(g, 6, 7.9)
    g.muzzle, g.eject = (end, 4.6), (9., 2.2, 5.2)
    g.left = (front + 8., 0., 2.2)


def smg(g):
    p = g.p
    grip(g)
    body(g, 13, top=6.6, w=1.75)
    handguard(g, 13, 24, 4.3, 2.1)
    end = barrel(g, 23, 24 + p["barrel"] * .5, 4.3, .75, not p.get("silencer"))
    if p.get("silencer"):
        end = silencer(g, end - 1, 4.3, p["silencer"], 1.7)
    m = g.on("Root", g.paint.steel)
    for y in (-1.1, 1.1):
        m.tube((-4, y, 4.6), (-17, y, 4.6), .38, .38, 10)
    g.on("Root", g.paint.accent).box((-18.4, -1.6, -1.6), (-16.8, 1.6, 5.8), .5)
    magazine(g, p["mag"], 9.4, .9)
    bolt(g, 7, 5.2, 1.75, 4)
    reflex(g, 5, 7.3)
    g.muzzle, g.eject = (end, 4.3), (8., 2., 4.8)
    g.left = (19., 0., 2.)
    g.hold = (31., 10.5, -13.8)


def bullpup(g):
    p = g.p
    grip(g)
    g.on("Root", g.paint.polymer).side([(-25, -3.2), (-21, -4.2), (-5, .6), (10, .6), (18, 2.2), (18, 6.4), (10, 7.2), (-20, 7.2), (-25, 5.8)], -2.0, 2.0, .7)
    g.on("Root", g.paint.accent).side([(-22, 1.6), (-6, 2.4), (6, 2.4), (8, 4.2), (-22, 4.2)], -2.08, 2.08, .1)
    g.on("Root", g.paint.dark).box((-26.4, -1.8, -3.6), (-24.8, 1.8, 6.2), .5)
    m = g.on("Root", g.paint.dark)
    m.box((-8, -.95, 7.1), (16, .95, 7.6), .1)
    handguard(g, 17, 29, 4.4, 2.2)
    end = barrel(g, 28, 29 + p["barrel"] * .5, 4.4)
    magazine(g, p["mag"], -12, -.6)
    bolt(g, 10, 5.8, 2.0)
    reflex(g, 4, 7.5)
    g.muzzle, g.eject = (end, 4.4), (-10., 2.2, 4.8)
    g.left = (22., 0., 2.1)


def long_gun(g):
    """Pump and lever guns, and the sniper."""
    p, kind = g.p, g.p["kind"]
    n = p["barrel"]
    wood = kind in ("pump", "lever", "double")
    furniture = g.paint.accent if wood else g.paint.polymer
    if wood:
        g.on("Root", furniture).side([(-27, -11), (-24, -12), (-3, -5.2), (1.4, .8), (-3, 3.2), (-27, .6)], -1.6, 1.6, .7)
        g.on("Root", g.paint.dark).box((-28.4, -1.7, -11.8), (-26.8, 1.7, 1.2), .5)
        m = g.on("Root", g.paint.steel)
        m.box((2.6, -.4, -3.4), (8.2, .4, -2.9), .12)
        m.side([(8.0, -3.4), (8.6, -3.2), (8.6, .9), (8.0, .9)], -.4, .4, .12)
        m.side([(4.6, .8), (4.0, -2.2), (4.6, -2.3), (5.6, .8)], -.3, .3, .1)
    else:
        grip(g)
        stock(g, -3.6, 4.4, 24)
        g.on("Root", g.paint.polymer).box((-20, -1.4, 5.0), (-8, 1.4, 6.6), .5)
    g.on("Root", g.paint.dark).side([(-4, .7), (15, .7), (16, 2), (16, 6.2), (-2, 6.2), (-4, 3.4)], -1.75, 1.75, .45)
    z = 4.6
    if kind == "double":
        for y in (-1.15, 1.15):
            m = g.on("Root", g.paint.steel)
            m.tube((15, y, z), (16 + n * .9, y, z), 1.1, 1.05, 18, True, None, .75)
        end = 16 + n * .9
    else:
        end = barrel(g, 15, 16 + n, z, 1.15 if kind in ("pump", "sniper") else .9, kind == "sniper")
    if kind == "pump":
        g.on("Root", g.paint.dark).tube((15, 0, 2.2), (12 + n, 0, 2.2), 1.05, 1.05, 16)
        g.mark("Slide", (28, 0, 2.2))
        g.moving, g.slide_back = "Slide", 8.
        m = g.on("Slide", furniture)
        m.side([(22, .4), (36, .4), (37, 1.4), (37, 3.4), (22, 3.4)], -1.9, 1.9, .7)
        for k in range(6):
            g.on("Slide", g.paint.black).box((23.4 + k * 2.1, -1.95, .8), (24.0 + k * 2.1, 1.95, 3.0))
        g.left = (29., 0., .6)
    else:
        m = g.on("Root", furniture)
        m.side([(15.5, 1.0), (36, 2.0), (37.4, 3.0), (37.4, 4.4), (15.5, 4.4)], -1.7, 1.7, .7)
        g.left = (26., 0., 1.6)
        bolt(g, 6, 5.0, 1.8, 7.)
    if kind == "lever":
        m = g.on("Slide", g.paint.steel)
        m.box((.4, -.35, -5.6), (8.4, .35, -5.0), .12)
        m.side([(8.2, -5.6), (8.8, -5.4), (8.8, 0), (8.2, 0)], -.35, .35, .12)
    if p.get("mag"):
        magazine(g, p["mag"], 10.6, .9)
    else:
        g.mark("Magazine_Main", (9, 0, 0))
        g.mag_at = (9, 0)
        shell(g, "Magazine_Main", 9, -.2, kind in ("pump", "double"))
    if p.get("scope"):
        scope(g, 6, 6.0, True)
    else:
        iron(g, 1, end - 5, 8.)
        g.on("Root", g.paint.dark).box((-1, -.5, 6), (end - 4, .5, 6.8), .1)
    g.muzzle, g.eject = (end, z), (7., 2., 5.)
    g.hold = (27., 10.5, -14.5)


def shell(g, bone, x, z, wide):
    r = .95 if wide else .5
    g.on(bone, g.paint.accent if wide else g.paint.brass).tube((x - 2.6, 0, z), (x + 2.6, 0, z), r, r * (1 if wide else .8), 14)
    g.on(bone, g.paint.brass).tube((x - 2.8, 0, z), (x - 1.4, 0, z), r + .05, r + .05, 14)


def sawed(g):
    n = g.p["barrel"]
    grip(g, tall=9.5)
    g.on("Root", g.paint.accent).side([(-4.5, -9.8), (.7, -10.3), (3.1, .8), (-2.4, 1.6)], -1.5, 1.5, .6)
    g.on("Root", g.paint.dark).side([(-3.2, .6), (9, .6), (9, 5.8), (-1.6, 5.8), (-3.2, 3.6)], -2.0, 2.0, .4)
    g.mark("Magazine_Main", (9, 0, 3.8))
    g.mag_at = (9, 3.8)
    for y in (-1.15, 1.15):
        g.on("Root", g.paint.steel).tube((8.6, y, 4.), (9 + n, y, 4.), 1.1, 1.05, 18, True, None, .78)
    shell(g, "Magazine_Main", 6, 4, True)
    g.on("Root", g.paint.accent).side([(9, .9), (20, 1.5), (21, 2.4), (21, 3.6), (9, 3.6)], -1.9, 1.9, .6)
    g.mark("Slide", (-1.6, 0, 5.2))
    g.moving, g.slide_back = "Slide", 1.
    g.on("Slide", g.paint.steel).side([(-2.2, 4.6), (-.9, 5.4), (-1.6, 7.0), (-2.8, 6.8)], -.9, .9, .15)
    iron(g, 0, 9 + n - 2, 6.9)
    g.muzzle, g.eject = (9 + n, 4.), (6., 2., 5.)
    g.left = (15., 0., 1.)
    g.hold = (36., 10., -13.)


def auto_shotgun(g):
    grip(g)
    body(g, 17, w=2.1)
    handguard(g, 17, 32, 4.6, 2.5)
    end = barrel(g, 31, 32 + g.p["barrel"] * .4, 4.6, 1.3)
    stock(g, -4.6, 4.8, 16)
    magazine(g, "drum", 11.4, .9)
    bolt(g, 8, 5.6, 2.1)
    iron(g, 1, 29, 10.)
    g.on("Root", g.paint.dark).box((.8, -.9, 7.8), (2.2, .9, 8.9), .1)
    g.on("Root", g.paint.dark).box((28.8, -.3, 7.0), (30, .3, 8.9), .1)
    g.muzzle, g.eject = (end, 4.6), (9., 2.3, 5.2)
    g.left = (25., 0., 2.)


def lmg(g):
    big = g.p.get("big")
    grip(g)
    body(g, 24, low=.4, top=7.8, w=2.5 if big else 2.2)
    handguard(g, 24, 38, 5., 2.7)
    end = 38 + g.p["barrel"] * .55
    for k in range(3) if big else ():
        a = k * 2 * math.pi / 3
        y, z = 1.1 * math.sin(a), 5 + 1.1 * math.cos(a)
        g.on("Root", g.paint.steel).tube((37, y, z), (end, y, z), .7, .7, 14, True, None, .42)
    if big:
        for x in (44, end - 2):
            g.on("Root", g.paint.dark).tube((x, 0, 5), (x + 1.5, 0, 5), 2.2, 2.2, 22)
    else:
        end = barrel(g, 37, end, 5., 1.05)
        m = g.on("Root", g.paint.dark)
        for k in range(5):
            m.tube((39 + k * 2.4, 0, 5), (40 + k * 2.4, 0, 5), 1.6, 1.6, 18)
    m = g.on("Root", g.paint.steel)
    for y in (-1, 1):  # the folded legs
        m.tube((35, y * 1.6, 2.0), (50, y * 2.0, 1.4), .45, .45, 10)
    m = g.on("Root", g.paint.accent)
    m.side([(8, 9.4), (20, 9.4), (21, 10.4), (20, 11.2), (8, 11.2), (7, 10.4)], -.6, .6, .3)
    for x in (9, 19):
        g.on("Root", g.paint.dark).box((x - .5, -.5, 7.8), (x + .5, .5, 9.8), .1)
    stock(g, -4.6, 5.2, 18)
    magazine(g, "belt", 13, .4)
    bolt(g, 9, 6.0, 2.5 if big else 2.2, 5.)
    reflex(g, 0, 8.5)
    g.muzzle, g.eject = (end, 5.), (11., 2.6, 5.4)
    g.left = (30., 0., 2.0)
    g.hold = (28., 11., -15.8)


def knife(g):
    """Held with the blade up: here z goes along the blade."""
    m = g.on("Root", g.paint.polymer)
    m.side([(-1.5, -6.5), (1.4, -6.8), (1.25, 4.4), (-1.35, 4.4)], -.95, .95, .45)
    for k in range(4):
        g.on("Root", g.paint.accent).side([(-1.56, -5.2 + k * 2.3), (1.45, -5.4 + k * 2.3), (1.4, -4.5 + k * 2.3), (-1.5, -4.3 + k * 2.3)], -1., 1., .15)
    g.on("Root", g.paint.dark).side([(-2.6, 4.2), (2.9, 4.2), (3.4, 5.2), (-2.2, 5.4)], -1.2, 1.2, .3)
    m = g.on("Root", g.paint.steel)
    spine, edge = [(-1.3, 5.2), (-1.4, 17.), (1.2, 24.5)], [(2.1, 5.2), (2.7, 14.), (1.2, 24.5)]
    for s in (-1, 1):
        a, b = [(x, s * .22, z) for x, z in spine], [(x, 0, z) for x, z in edge]
        mid = [((p[0] + q[0]) / 2, s * .22, (p[2] + q[2]) / 2) for p, q in zip(a, b)]
        for k in range(2):
            for u, v in ((a, mid), (mid, b)):
                f = [u[k], v[k], v[k + 1], u[k + 1]]
                m.face(f if s < 0 else f[::-1])
    m.face([(-1.3, -.22, 5.2), (-1.4, -.22, 17), (-1.4, .22, 17), (-1.3, .22, 5.2)])
    g.sight_at = None
    g.left, g.left_style = None, "free"
    g.hold = (36., 13., -15.)


SHAPES = dict(pistol=pistol, revolver=revolver, smg=smg, rifle=rifle, bullpup=bullpup, pump=long_gun, lever=long_gun, double=long_gun,
              sniper=long_gun, sawed=sawed, auto_shotgun=auto_shotgun, lmg=lmg)


# ---- arms
UPPER, FORE = 30., 27.
SHOULDER = {"R": (-7., 19., EYE - 27), "L": (-7., -17., EYE - 27)}
POLE = {"R": (-.25, .55, -1.), "L": (-.25, -.75, -1.)}


class Arms:
    """Both arms, closed around a gun. The hands turn with the gun, so their shape is drawn around it."""

    def __init__(self, g):
        self.g = g
        self.place = (c.euler(0, 0, 0), (g.hold[0], g.hold[1], EYE + g.hold[2]))
        self.right = (-3.6, 1.1, -3.6) if g.left_style != "free" else (-3.0, 1.0, -2.6)  # the wrist, in the gun
        self.left = self.wrist_of(g.left, g.left_style)
        s = self.skeleton = Skeleton()
        s.add("Root")
        s.add("Camera", "Root", (0, 0, EYE))
        world = self.world(self.place, None)
        for name, parent in (("R_Shoulder", "Root"), ("R_Elbow", "R_Shoulder"), ("R_Hand", "R_Elbow"), ("R_WeaponPoint", "R_Hand"),
                             ("L_Shoulder", "Root"), ("L_Elbow", "L_Shoulder"), ("L_Hand", "L_Elbow")):
            q, t = world[len(s.names)]
            s.add(name, parent, t, q)
        self.mesh = Mesh()
        self.mesh.texel = 6.
        self.draw()

    @staticmethod
    def wrist_of(at, style):
        if style == "under":
            return (at[0] - 7.5, at[1] - 3.6, at[2] - 4.2)
        if style == "wrap":
            return (at[0] - 5.6, at[1] - 3.4, at[2] - 2.6)
        return (-10., -22., -8.)

    def world(self, place, left=None, left_turn=ONE):
        """World places of all the bones with the gun at place; left: the wrist in the space of the gun."""
        out = [(ONE, (0., 0., 0.)), (ONE, (0., 0., EYE))]
        wrists = {"R": c.add(place[1], c.rot(place[0], self.right)), "L": c.add(place[1], c.rot(place[0], left or self.left))}
        for s in "RL":
            a = SHOULDER[s]
            e, w = c.bend(a, wrists[s], UPPER, FORE, POLE[s])
            out.append((c.frame(c.sub(e, a), Z), a))
            out.append((c.frame(c.sub(w, e), Z), e))
            out.append((c.qunit(c.qmul(place[0], left_turn)) if s == "L" else place[0], w))
            if s == "R":
                out.append((c.qunit(c.qmul(place[0], c.qinv(IN_SOCKET))), place[1]))
        return out

    def limb(self, side):
        s, m, p = self.skeleton, self.mesh, self.g.paint
        elbow, hand = s[side + "_Elbow"], s[side + "_Hand"]
        a, b = s.rest[elbow][1], s.rest[hand][1]
        d = c.unit(c.sub(b, a))
        at = lambda k: c.add(a, c.mul(d, k * FORE))
        m.material, m.bone = p.sleeve, elbow
        m.capsule(s.rest[s[side + "_Shoulder"]][1], a, 6.2, 5.2, 16, (((s[side + "_Shoulder"], 1.),), ((elbow, 1.),)))
        m.tube(at(-.02), at(.55), 5.2, 4.3, 20, False)
        m.tube(at(.55), at(.66), 4.5, 4.4, 20)
        m.material = p.pad
        m.tube(at(.63), at(.69), 4.15, 4.1, 20)
        m.material = p.glove
        m.tube(at(.68), at(1.), 3.8, 3.05, 20, True, (((elbow, 1.),), ((hand, 1.),)))

    def draw(self):
        m, p, s, g = self.mesh, self.g.paint, self.skeleton, self.g
        self.limb("R")
        self.limb("L")
        # right hand: the palm behind the grip, the fingers around it, the index by the trigger
        m.place, m.bone, m.material = self.place, s["R_Hand"], p.glove
        m.blob((-2.5, 1.5, -2.4), (2.5, 2.1, 4.3), c.euler(0, 12), 16, 10, .8)
        m.blob((-3.5, .2, -1.8), (1.7, 2.2, 3.3), c.euler(0, 14), 14, 8, .85)
        r = 1.0
        stick = g.left_style == "free"
        for k in range(4 if stick else 3):
            z = (2.6 if stick else -2.6) - k * 2.05
            x = -.3 - k * .32 if not stick else 0.
            m.capsule((x - 1.3, 2.3, z), (x + 2.0, 2.2, z - .1), r)
            m.capsule((x + 2.0, 2.2, z - .1), (x + 2.9, .0, z - .1), r * .97)
            m.capsule((x + 2.9, .0, z - .1), (x + 1.4, -2.1, z), r * .92, r * .82)
            m.material = p.pad
            m.blob((x + .3, 3.05, z), (1.25, .45, .75), ONE, 10, 6, .7)
            m.material = p.glove
        if not stick:
            m.capsule((-1.2, 2.3, -.6), (3.0, 2.25, -.5), r)
            m.capsule((3.0, 2.25, -.5), (5.9, 1.25, -.9), r * .92, r * .78)
        m.capsule((-3.1, -.9, .0), (-.4, -2.1, .5), 1.1, 1.0)
        m.capsule((-.4, -2.1, .5), (2.6, -2.0, .3), 1.0, .85)
        m.material = p.pad
        m.blob((-3.2, 2.5, -2.4), (1.7, 1.0, 2.6), c.euler(0, 12), 12, 8, .7)
        # left hand
        m.bone, m.material = s["L_Hand"], p.glove
        if g.left_style == "under":
            x, y, z = g.left
            w = 2.3
            m.blob((x - 2.2, y - .7, z - 2.3), (4.5, 2.9, 1.6), c.euler(0, 0, 8), 16, 8, .8)
            m.capsule(self.left, (x - 3.8, y - 1.6, z - 2.7), 2.5, 2.2)
            for k in range(4):
                fx = x - 2.6 + k * 2.05
                m.capsule((fx, y + .4, z - 2.0), (fx + .5, y + w, z - 1.2), r)
                m.capsule((fx + .5, y + w, z - 1.2), (fx + .6, y + w + .25, z + 1.0), r * .95, r * .88)
                m.capsule((fx + .6, y + w + .25, z + 1.0), (fx + .5, y + w - .5, z + 2.5), r * .88, r * .72)
            m.capsule((x - 4.4, y - 2.4, z - 1.6), (x - 2.2, y - w - .5, z + .5), 1.15, 1.02)
            m.capsule((x - 2.2, y - w - .5, z + .5), (x + .6, y - w - .1, z + 1.7), 1.02, .82)
            m.material = p.pad
            m.blob((x - 2.4, y - 1.2, z - 3.6), (3.2, 2.0, .7), c.euler(0, 0, 8), 12, 6, .7)
        elif g.left_style == "wrap":
            m.blob((-2.6, -2.8, -3.9), (2.4, 1.7, 3.9), c.euler(0, 12), 16, 10, .8)
            m.capsule(self.left, (-3.4, -3.3, -5.0), 2.5, 2.1)
            for k in range(4):
                z = -2.3 - k * 1.95
                m.capsule((-1.6, -3.4, z), (2.4, -2.9, z - .3), r)
                m.capsule((2.4, -2.9, z - .3), (4.1, -.4, z - .2), r * .97)
                m.capsule((4.1, -.4, z - .2), (3.0, 2.6, z + .1), r * .92, r * .8)
                m.material = p.pad
                m.blob((.2, -4.2, z - .1), (1.35, .45, .75), ONE, 10, 6, .7)
                m.material = p.glove
            m.capsule((-2.8, -2.9, -.7), (.6, -3.1, .9), 1.15, 1.0)
            m.capsule((.6, -3.1, .9), (4.0, -2.5, 1.2), 1.0, .82)
        else:
            x, y, z = self.left
            m.blob((x + 3.6, y, z), (4.0, 1.7, 3.2), ONE, 14, 8, .8)
            for k in range(4):
                fz = z + 2.3 - k * 1.6
                m.capsule((x + 6.2, y, fz), (x + 8.6, y + 1.2, fz), r)
                m.capsule((x + 8.6, y + 1.2, fz), (x + 8.0, y + 3.2, fz), r * .95, r * .85)
            m.capsule((x + 3.4, y + 1.2, z + 2.6), (x + 6.6, y + 2.6, z + 2.4), 1.1, .9)
        m.place = (ONE, (0., 0., 0.))


# ---- movements
FPS = 30


class Clip:
    def __init__(self, name, model, seconds, frames, loop=-1., enters=.12, exits=.15, sounds=(), banners=()):
        self.__dict__.update(locals())

    def write(self, o):
        o.text(self.name).i(self.model).f(self.enters, self.exits).i(0).i(len(self.banners))
        for t, kind, valid, end in self.banners:
            o.f(t).i(kind, valid, end)
        o.i(len(self.sounds))
        for t, which in self.sounds:
            o.f(t).i(which)
        o.f(self.loop).i(0).f(self.seconds).i(len(self.frames))
        for f in self.frames:
            for b in f:
                o.bone(b)


def track(keys, t):
    """keys: (time, value...) with smooth ways between them."""
    if t <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            return c.lerp(a[1:], b[1:], c.smooth((t - a[0]) / max(1e-6, b[0] - a[0])))
    return keys[-1][1:]


STILL = (0., 0., 0., 0., 0., 0.)


def moved(arms, v):
    """The gun moved from its place: forward, right, up, then roll, pitch and yaw around the grip."""
    return (c.qunit(c.qmul(c.euler(*v[3:]), arms.place[0])), c.add(arms.place[1], v[:3]))


def film(arms, seconds, gun=None, left=None, weapon=None, count=None):
    """Two lists of poses, of the arms and of the gun, from tracks over the time."""
    n = count or max(2, round(seconds * FPS) + 1)
    a, w = [], []
    for k in range(n):
        t = seconds * k / (n - 1)
        place = moved(arms, track(gun, t) if gun else STILL)
        hand = track(left, t) if left else None
        world = arms.world(place, hand[:3] if hand else None, c.euler(*hand[3:]) if hand and len(hand) > 3 else ONE)
        a.append(arms.skeleton.local(world))
        w.append(arms.g.skeleton.moved(**(weapon(t) if weapon else {})))
    return a, w


def clips(g, arms, stats, events):
    """All the movements of a gun. events: the sounds by name."""
    out = []

    def put(name, seconds, sounds=(), **k):
        film_keys = {n: k.pop(n) for n in ("gun", "left", "weapon", "count") if n in k}
        a, w = film(arms, seconds, **film_keys)
        out.append(Clip(name, 0, seconds, a, sounds=sounds, **k))
        out.append(Clip(name, 1, seconds, w, **k))

    breathe = [(0, *STILL), (1.6, 0, 0, .18, 0, .25, 0), (3.2, *STILL)]
    put("parado", 3.2, gun=breathe, count=33)
    e = stats["equipar"][0]
    knife_ = g.left_style == "free"
    low_ = (-6., 3., -24., -25., -45., 10.)
    put("equipar", e, ((.02, events["equip"]),), gun=[(0, *low_), (e * .45, 0., 0., 1.2, 4., 5., 0.), (e * .75, *STILL), (e, *STILL)], enters=0.)
    look = [(0, *STILL), (.5, 3., -5., 3., -35., 12., -38.), (1.5, 3., -5., 3.5, -40., 14., -42.), (2.1, 2., -9., 4., 55., 10., 25.),
            (3.0, 2., -9., 4.5, 60., 10., 28.), (3.6, *STILL)]
    if knife_:
        look = [(0, *STILL), (.5, 2., -7., 5., 10., -30., -60.), (1.3, 2., -7., 5., 0., -30., 120.), (2.1, 2., -6., 4., -50., 10., 20.), (2.8, *STILL)]
    put("inspecionar", look[-1][0], gun=look)
    if knife_:
        left = None
        swing = lambda *keys: [(0, *STILL), *keys]
        put("atacar1", .5, ((.03, events["swing"]),), gun=swing((.07, -6., 9., 7., -30., 20., 35.), (.17, 14., -16., 0., -75., -45., -50.), (.30, 6., -20., -8., -70., -50., -65.), (.5, *STILL)), enters=.03)
        put("atacar2", .5, ((.03, events["swing"]),), gun=swing((.07, -4., -17., 6., 60., 0., -50.), (.17, 14., 6., 2., 80., -40., 40.), (.30, 6., 14., -2., 70., -40., 60.), (.5, *STILL)), enters=.03)
        put("atacar3", .55, ((.03, events["swing"]),), gun=swing((.08, -5., 2., 13., 0., 35., 0.), (.18, 16., -7., -5., -10., -85., -10.), (.32, 8., -8., -12., -10., -95., -15.), (.55, *STILL)), enters=.03)
        put("atacaralt", 1.1, ((.18, events["heavy"]),), gun=swing((.26, -13., 8., 4., -20., 25., 20.), (.37, 24., -9., 5., -10., -80., -8.), (.55, 16., -9., 0., -10., -80., -8.), (1.1, *STILL)), enters=.05)
        return out

    # the shot: the piece that moves goes back, and the whole gun is pushed
    kind = g.p["kind"]
    gap = 1 / stats["cadencia"][0]
    pumped = kind in ("pump", "lever", "sniper")
    s = min(.9, gap) if pumped else min(.22, max(.12, gap * 1.6))
    big = {"pistol": .8, "revolver": 2.2, "smg": .6, "sawed": 2.6, "pump": 2.4, "auto_shotgun": 1.7, "double": 2.6, "sniper": 3., "lever": 2.,
           "lmg": .8}.get(kind, .8)
    if g.p.get("heavy"):
        big = 1.8
    kick = [(0, *STILL), (.03, -1.5 * big, 0., .25 * big, 0., 1.6 * big, 0.), (min(.22, s), *STILL)]
    if pumped:
        a, b, d = s * .30, s * .48, s * .70
        kick += [(a, *STILL), (b, -1.5, 0., -1., 7., 2., 0.), (d, .8, 0., -.5, 5., 1., 0.), (s, *STILL)]
        back = [(0, 0.), (a, 0.), (b, -g.slide_back), (b + .04, -g.slide_back), (d, 0.), (s, 0.)]
    else:
        back = [(0, 0.), (.025, -g.slide_back), (.045, -g.slide_back), (min(s, .10), 0.), (s, 0.)]
    hand = None
    if kind == "pump":
        hand = [(t, arms.left[0] + x, *arms.left[1:]) for t, x in back]
    sounds = ((s * .36, events["bolt"]),) if pumped else ()
    shot = dict(gun=kick, weapon=lambda t: {"Slide": (ONE, (track(back, t)[0], 0., 0.))}, left=hand, enters=0., exits=.06)
    put("atirar", s, sounds, **shot, count=max(10, round(s * 60)))

    total, fills, before, one_by_one = (*stats["recarga"], 0, 0, 0)[:4]
    L = arms.left
    mx, mz = g.mag_at
    wrap = g.left_style == "wrap"
    to_mag = (mx - 7., -3.6, mz - (13. if kind in ("pistol",) else 8.))
    away = (mx - 18., -13., mz - 34.)
    if one_by_one:
        # one shell for each turn of the loop
        n, t0 = total, before
        whole = t0 + n
        tilt = (1.5, -2., 3., 28., 10., -6.)
        gate = (g.mag_at[0] - 7., -3., g.mag_at[1] - 5.5)
        put("recarregar", whole, ((t0 + n * .62, events["shell"]),), gun=[(0, *STILL), (t0, *tilt), (whole, *tilt)],
            left=[(0, *L), (t0 * .9, *away), (t0 + n * .35, *away), (t0 + n * .62, *gate), (t0 + n * .78, *gate), (whole, *away)],
            weapon=lambda t: {"Magazine_Main": (ONE, c.sub(track([(0, *away), (t0 + n * .35, *away), (t0 + n * .62, *gate), (whole, *gate)], t), gate) if t0 + n * .2 < t < t0 + n * .68 else (0., 0., 0.))},
            loop=t0, exits=.25)
        return out
    out_at, in_at = total * .20, min(fills, total * .62) if fills else total * .6
    grab = out_at + (in_at - out_at) * .45
    tilt = (1., -2.5, 3.5, -16. if not wrap else -20., 14., 9.)
    gun = [(0, *STILL), (out_at, *tilt), (grab, *tilt), (in_at - .03, *tilt), (in_at + .05, tilt[0], tilt[1], tilt[2] + 1.6, *tilt[3:]),
           (in_at + .2, *tilt), (min(total - .05, in_at + (total - in_at) * .75), .5, -.5, 1., 6., 4., 0.), (total, *STILL)]
    if kind in ("revolver", "sawed", "double"):
        gun[1:4] = [(out_at, 1., -2., 5., 35., 28., -8.), (grab, 1., -2., 5., 35., 28., -8.), (in_at - .03, 1., -2., 4., 35., 5., -8.)]
    left = [(0, *L), (out_at * .8, *to_mag), (out_at, *to_mag), (grab, *away), (in_at - .06, to_mag[0], to_mag[1], to_mag[2] - 3), (in_at, *to_mag),
            (in_at + .12, *to_mag), (min(total - .04, in_at + .55), *L), (total, *L)]
    def weapon(t):
        if t <= out_at or t >= in_at:
            d = (0., 0., 0.)
        else:
            d = c.sub(track(left, t)[:3], to_mag)
            if kind in ("revolver", "sawed", "double"):
                d = (d[0] * .2, d[1] * .2 - 1.5 * c.smooth((t - out_at) / .1) * c.smooth((in_at - t) / .1), 0.)
        slide = track([(0, 0.), (in_at + .25, 0.), (in_at + .36, -g.slide_back), (in_at + .42, -g.slide_back), (in_at + .48, 0.)], t)[0] if in_at + .5 < total else 0.
        return {"Magazine_Main": (ONE, d), "Slide": (ONE, (slide, 0., 0.))}
    sounds = [(out_at, events["out"]), (in_at, events["in"])]
    if in_at + .5 < total:
        sounds.append((in_at + .36, events["bolt"]))
    put("recarregar", total, sounds, gun=gun, left=left, weapon=weapon, exits=.2)
    return out


# ---- sounds
def shot_sound(boom, quiet, seed):
    return c.pcm(shot_samples(boom, quiet, seed), *((.62, 1.1) if quiet else (.92, 1.9)))


def shot_samples(boom, quiet, seed):
    pitch, tail, bright = boom
    r = random.Random(seed)
    length = .34 + tail * 2.2
    crack = c.fade(c.low(c.noise(length, seed), lambda t: bright * math.exp(-t * 22) + 420, 2), tail * .55)
    thump = c.tone(length * .7, lambda t: pitch * (.55 + 1.5 * math.exp(-t * 45)), tail * .62)
    air = c.fade(c.low(c.noise(length, seed + 1), 900 if quiet else 1700, 2), tail * 1.5, .012)
    snap = c.fade(c.high(c.noise(.03, seed + 2), 2600), .004 + .002 * r.random())
    mech = c.click(seed + 3, 2100 + 300 * r.random(), .016, .09)
    if quiet:
        return c.mixed((crack, 1.2, 0), (thump, .55, 0), (air, .35, .004), (mech, .30, .035))
    return c.mixed((snap, .75, 0), (crack, 3.2, 0), (thump, 1.15, 0), (air, 1.1, .006), (mech, .10, .04))


def write_sounds(o, g, seed):
    """Returns the place of each sound in the list."""
    if g.name == "Knife":
        whoosh = lambda n, f, sd: c.pcm([x * math.sin(math.pi * min(1, i / (n * c.RATE))) ** 2 for i, x in enumerate(
            c.high(c.low(c.noise(n, sd), lambda t: f * (.5 + math.sin(math.pi * t / n)), 2), 300))], .45)
        list_ = [("equip", [c.pcm(c.click(5, 3900, .05, .25), .35)], 1.), ("swing", [whoosh(.22, 2600, k) for k in (11, 12, 13)], 1.),
                 ("heavy", [whoosh(.34, 1800, 21)], 1.)]
    else:
        quiet = g.p.get("quiet", False)
        list_ = [("shot", [shot_sound(g.p["boom"], quiet, seed * 10 + k) for k in range(3)], 1.),
                 ("equip", [c.pcm(c.mixed((c.click(seed + 51, 1500), 1, 0), (c.click(seed + 52, 2300), .8, .11)), .4)], 1.),
                 ("out", [c.pcm(c.mixed((c.click(seed + 53, 1800), 1, 0), (c.fade(c.low(c.noise(.1, seed), 1400), .03), .5, .02)), .45)], 1.),
                 ("in", [c.pcm(c.mixed((c.click(seed + 54, 1250, .03), 1, 0), (c.click(seed + 55, 2600), .7, .035)), .55)], 1.),
                 ("bolt", [c.pcm(c.mixed((c.click(seed + 56, 2100), .9, 0), (c.click(seed + 57, 1600, .03), 1, .09)), .55)], 1.),
                 ("shell", [c.pcm(c.click(seed + 58, 1700 + 200 * k, .025), .5) for k in range(2)], 1.)]
    o.i(len(list_))
    for name, sounds, gain in list_:
        c.write_event(o, f"Original_{g.name}_{name}", sounds, gain)
    return {name: k for k, (name, _, _) in enumerate(list_)}


def cartridge(g, wide):
    s, m = Skeleton(), Mesh()
    s.add("Root")
    r = .9 if wide else .5
    m.material = g.paint.accent if wide else g.paint.brass
    m.tube((-2.2, 0, 0), (2.2, 0, 0), r, r, 12, True, None, r * .8)
    m.material = g.paint.brass
    m.tube((-2.4, 0, 0), (-1.2, 0, 0), r + .06, r + .06, 12)
    return s, m


def sight_model(g, view):
    """The point of aim as a piece of its own, and for the scopes what is seen through them."""
    s, m = Skeleton(), Mesh()
    s.add("Root")
    s.add("ScopeTarget", "Root")
    m.material = g.paint.dark
    m.box((-.05, -.05, -.05), (.05, .05, .05))  # inside the sight, out of sight
    frame = None
    if view:
        # black around a circle, at the distance where the game puts it, with fine lines across
        f, fm = Skeleton(), Mesh()
        f.add("Root")
        near, half = view
        r, far = half * .93, half * 6
        fm.material = g.paint.black
        edge = [(math.cos(2 * math.pi * k / 72), math.sin(2 * math.pi * k / 72)) for k in range(72)]
        for k in range(72):
            a, b = edge[k], edge[(k + 1) % 72]
            fm.face([(0, a[0] * r, a[1] * r), (0, b[0] * r, b[1] * r), (0, b[0] * far, b[1] * far), (0, a[0] * far, a[1] * far)])
        t = half * .0022
        for y0, y1, z0, z1, k in ((-r, -r * .35, -1, 1, 4), (r * .35, r, -1, 1, 4), (-r * .35, -r * .02, -1, 1, 1), (r * .02, r * .35, -1, 1, 1)):
            fm.box((-.01, y0, -t * k), (.01, y1, t * k))
        fm.box((-.01, -t * 4, -r), (.01, t * 4, -r * .35))
        fm.box((-.01, -t, -r * .35), (.01, t, -r * .02))
        fm.material = g.paint.red
        fm.blob((-.02, 0, 0), (.01, half * .005, half * .005), sides=12, rows=6)
        frame = (f, fm)
    return s, m, frame


def scope_view(stats):
    """Distance and half the height of the picture while looking through a scope (aimingFov in weapon_internal.h)."""
    fov = stats["zoom"][1]
    m = math.radians(fov / 2)
    near = stats.get("zoom.distancia", [27.5])[0]
    return near, near * math.tan(m) * math.cos(m) ** 2 * 9 / 16


def marks(g):
    x, z = g.muzzle
    g.mark("Muzzle", (x, 0, z))
    g.mark("MuzzlePoint", (x, 0, z))
    g.mark("EjectPoint", g.eject)
    g.mark("SightPoint", (g.sight_at[0], 0, g.sight_at[1]), "Slide" if g.p["kind"] == "pistol" else "Root")


def write_pieces(o, g, stats):
    """The point of aim, and the picture of the scopes."""
    if g.name == "Knife":
        o.i(0)
        return
    view = scope_view(stats) if g.p.get("scope") == "long" or g.name == "Warden" else None
    s, m, frame = sight_model(g, view)
    o.i(1).i(0).text("SightPoint").f(1.)
    c.write_model(o, s, m)
    for _ in range(3):
        o.i(0).f(0.)
    o.i(1 if frame else 0)
    if frame:
        c.write_model(o, *frame)
    o.i(0)


def write_ammunition(o, g):
    """Only the case that jumps out."""
    o.i(0).i(0).text("").i(0, 1, 0).i(0)
    if g.name == "Knife":
        o.i(0, 0).i(0, 0, 0)
        return
    kind = g.p["kind"]
    jumps = kind not in ("revolver", "sawed", "double")
    o.i(int(jumps))
    if jumps:
        o.text("EjectPoint").f(180., 260., 0., 1., .35, 12., 12., 1., 1.6, 900.).i(1)
        c.write_model(o, *cartridge(g, kind in ("pump", "auto_shotgun")))
    o.i(0)
    o.i(*([int(jumps)] * 3))


def effects(g, skin=False, **colour):
    from . import fx
    e = fx.Effects(g.paint.m)
    if g.name != "Knife":
        fx.muzzle(e, strength=min(1.5, max(.75, 105 / g.p["boom"][0])), quiet=g.p.get("quiet", False), **colour)
        if skin:
            e.replaced = sorted({p[0] for p in e.places if p[0] != "tracer"})
    return e


def weapon_file(name, stats, seed):
    g = Gun(name)
    (knife if name == "Knife" else SHAPES[g.p["kind"]])(g)
    is_knife = name == "Knife"
    if not is_knife:
        marks(g)
    arms = Arms(g)
    fx = effects(g)
    o = Out(b"TRAm")
    g.paint.m.write(o)
    o.i(0)  # no reflections recorded
    o.i(1)
    c.write_model(o, arms.skeleton, arms.mesh)
    c.write_model(o, g.skeleton, g.mesh)
    o.i(0)  # the magazine is in the gun
    write_pieces(o, g, stats)
    write_ammunition(o, g)
    o.i(0)  # layers of skins
    fx.write(o)
    sounds = Out()
    events = write_sounds(sounds, g, seed)
    list_ = clips(g, arms, stats, events)
    o.i(len(list_))
    for k in list_:
        k.write(o)
    o.i(*((-1, -1, -1) if is_knife else (events["shot"],) * 3))
    o.i(0, 0, 0, 0)  # kills, sounds of effects, lines and voices
    o += sounds
    o.i(len(stats))
    for n, v in stats.items():
        o.text(n).i(len(v)).f(*v)
    return bytes(o)


def read_stats(file):
    """tests/weapon_stats.txt: gun, number, values."""
    out = {}
    with open(file) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and parts[0] in GUNS:
                out.setdefault(parts[0], {})[parts[1]] = [float(v) for v in parts[2:]]
    return out
