"""The abilities (Jett.abilities) and the spike (Spike.spike), with looks, movements and sounds of their own. What each one does is in
src/game/abilities and src/game/spike; here is only what is seen and heard. Formats in ability_view.cpp and spike_view.cpp.
"""
import math

from . import core as c
from . import fx, guns, rig
from .core import Mesh, ONE, Out, Skeleton
from .fx import ADDS, COVERS, FIRE, LEAF, MESH, OPAQUE, RING, RIBBON, ROUND, SHEET, SHELL, SMOKE, STAR, STREAK, TRAIL, WALL, along, const, emitter, spread
from .skins import LIT, PLAIN

WIND = (.62, .93, 1.)  # the colour of what she does
AMBER, CYAN = (1., .58, .20), (.30, .86, 1.)


# ---- sounds
def air(seconds, pitch, seed, rise=.3, rough=.0):
    """Wind: pitch(0..1) is where it is heard, rise when it is strongest."""
    s = c.noise(seconds, seed)
    s = c.low(c.high(s, 160), lambda t: pitch(t / seconds), 2)
    n = len(s)
    def loud(k): return (k / rise) ** 1.4 if k < rise else max(0., 1 - (k - rise) / (1 - rise)) ** 1.6
    return [x * loud(i / n) * (1 + rough * math.sin(i / c.RATE * 2 * math.pi * 23)) for i, x in enumerate(s)]


def bell(pitch, tau, seconds=None):
    n = seconds or min(3., tau * 5)
    return c.mixed((c.tone(n, pitch, tau), .8, 0), (c.tone(n, pitch * 2.76, tau * .5), .3, 0), (c.tone(n, pitch * 5.4, tau * .22), .14, 0))


def hum(seconds, pitch, seed, grows=0.):
    """A low note that trembles; pitch of 0..1."""
    a, out = 0., []
    for i in range(int(seconds * c.RATE)):
        k = i / c.RATE / seconds
        f = pitch(k)
        a += 2 * math.pi * f / c.RATE
        out.append((math.sin(a) + .45 * math.sin(2 * a + .6) + .2 * math.sin(3.01 * a)) * (1 + .25 * math.sin(a * .037 + seed)) * min(1, k * 20, (1 - k) * 30)
                   * (1 - grows + grows * k))
    return out


def near(reach, power=1.5): return [max(0., 1 - k * 250 / reach) ** power for k in range(41)]


# ---- abilities
# forward, out, up, roll, pitch, yaw, thumb, fingers, spread
HOLD = (33., 15.5, -17., 38., 34., -6., 6., 17., 1.9)
A = rig.AWAY


def ability_file():
    paint = guns.Paint((.16, .52, .56))
    m = paint.m
    r = rig.Rig(paint)
    glass = m.add("Dart", (.30, .62, .72), -1, m.surface(.1, .12, .9), options=PLAIN << 16)
    edge = m.add("Dart edge", (.95, 1.9, 2.2), -1, m.surface(0., .6), options=LIT)
    e = fx.Effects(m)
    ability_effects(e)

    thing = Mesh()
    thing.texel = 6.
    thing.bone = 0
    for k in (1, -1):  # two folds that meet at the spine
        thing.material = glass
        for top in (1, -1):
            thing.face([(9.5, 0., 0.), (-1.5, k * 2.0, 0.), (-3.5, 0., top * .75)][::k * top])
            thing.face([(-1.5, k * 2.0, 0.), (-7.5, k * .9, 0.), (-3.5, 0., top * .75)][::k * top])
            thing.face([(-7.5, k * .9, 0.), (-5.2, 0., 0.), (-3.5, 0., top * .75)][::k * top])
        thing.material = edge
        thing.capsule((9.6, 0., 0.), (-1.5, k * 2.05, 0.), .10, .14, 6)
        thing.capsule((-1.5, k * 2.05, 0.), (-7.6, k * .9, 0.), .14, .10, 6)
    bones = Skeleton()
    bones.add("Root")

    # the darts float in an arch before her, each one pointing out of it
    held = Skeleton()
    held.add("Root")
    places = []
    for k in range(5):
        a = math.radians(154 - k * 32)
        places.append(((45., 15.5 * math.cos(a), -18.5 + 11.5 * math.sin(a)), c.euler(0., 62 - abs(k - 2) * 5, 0.), (k - 2) * 15.))
        held.add(f"Knife{k + 1}", "Root", places[-1][0], c.qmul(c.turn(c.X, (k - 2) * 15.), places[-1][1]))

    def floating(seconds, change=None, n=25):
        """Frames of what is held. change(t, k): shift, degrees of spin and size"""
        out = []
        for i in range(n):
            t, f = seconds * i / (n - 1), [(ONE, (0., 0., 0.), (1., 1., 1.))]
            for k, (at, q, lean) in enumerate(places):
                shift, spin, size = change(t, k) if change else ((0., 0., .5 * math.sin(2 * math.pi * t / seconds + k * 1.1)), 2.5 * math.sin(2 * math.pi * t / seconds + k * 1.9), 1.)
                size = max(.001, size)
                f.append((c.qunit(c.qmul(c.qmul(c.turn(c.X, lean), q), c.turn(c.X, spin))), c.add(at, shift), (size, size, size)))
            out.append(f)
        return out

    idle = floating(3.)
    clips = []  # name, enters, leaves, repeats, seconds, frames of the arms, frames of what is held, and the bones of those that are added

    def put(name, seconds, right, left, enters=.1, leaves=.12, repeats=False, things=None):
        clips.append((name, enters, leaves, repeats, seconds, r.film(seconds, right, left), things))

    # the smoke: thrown with a turn of the wrist, and led with two fingers while it flies
    put("smoke", .34, [(0., 24., 17., -30., 60., -10., 10., 20., 70., 0.), (.09, 27., 20., -12., 80., 40., 20., 22., 62., .2), (.20, 43., 9., -8., 20., 12., -14., 8., 12., 2.),
                       (.34, 41., 10., -9.5, 24., 16., -8., 14., 16., 1.6)], A, .05)
    put("smoke.hold", 1.6, [(0., 41., 10., -9.5, 24., 16., -8., 14., 16., 1.6), (.8, 41.6, 9.2, -8.8, 28., 19., -11., 18., 21., 1.3), (1.6, 41., 10., -9.5, 24., 16., -8., 14., 16., 1.6)], A, .08,
        repeats=True)
    put("smoke.close", .25, [(0., 41., 10., -9.5, 24., 16., -8., 14., 16., 1.6), (.09, 39., 10., -10., 34., 22., -8., 45., 92., 0.), (.25, 22., 18., -36., 30., -20., 0., 45., 80., 0.)], A, .05)
    # the updraft: both palms push the air down
    push = [(0., 30., 13., -18., 0., 25., 0., 8., 14., 1.), (.09, 33., 11., -9., -6., 42., -6., 6., 8., 1.8), (.22, 30., 19., -29., -14., -4., 10., 6., 6., 2.2),
            (.38, 29., 21., -27., -14., 2., 12., 8., 12., 2.), (.62, 18., 22., -42., 0., -15., 0., 16., 30., .5)]
    put("updraft", .62, push, push, .04)
    # the dash: the arms stay behind the body
    for name, way in (("forward", 0.), ("reverse", 0.), ("left", -1.), ("right", 1.)):
        front = name == "reverse"
        def sweep(side):
            k = way * side
            if front:
                return [(0., 28., 14., -20., 40., 20., 0., 10., 30., 1.), (.08, 42., 10., -11., 10., 44., -8., 6., 6., 2.2), (.40, 40., 11., -13., 14., 40., -6., 8., 12., 1.8),
                        (.60, 20., 20., -42., 20., -10., 0., 20., 40., .5)]
            return [(0., 32., 12., -16., 20., 20., 0., 10., 24., 1.), (.07, 37., 10. + 2 * k, -10. + 2 * k, 50., 30., -12., 10., 30., 1.), (.19, 23., 23. - 6 * k, -18. - 5 * k, 70., -22., 40., 16., 34., 1.4),
                    (.42, 24., 22. - 5 * k, -19. - 4 * k, 66., -18., 36., 18., 38., 1.2), (.60, 17., 21., -42., 30., -20., 10., 20., 40., .5)]
        put("dash." + name, .6, sweep(1), sweep(-1), .03)

    # the darts: the hands open and they unfold one after another
    low = (26., 9., -30., 70., 20., -20., 20., 66., 0.)
    def unfold(t, k):
        u = c.smooth((t - .34 - .07 * k) / .30)
        over = 1 + .22 * math.sin(math.pi * min(1, max(0, (t - .34 - .07 * k) / .42)))
        return ((-9 * (1 - u), -places[k][0][1] * .8 * (1 - u), -13 * (1 - u)), 620 * (1 - u) ** 2, u * over)
    first = [(0., *A), (.20, *low), (.36, 30., 7., -21., 84., 30., -30., 18., 60., 0.), (.56, 37., 17., -12., 50., 46., 8., 0., 2., 2.8), (.80, 34., 16., -16., 40., 37., -2., 5., 13., 2.1), (1.02, *HOLD)]
    put("knives.first", 1.02, first, first, 0., .1, things=floating(1.02, unfold, 41))
    def again(t, k):
        u = c.smooth((t - .03 * k) / .26)
        return ((-7 * (1 - u), -places[k][0][1] * .6 * (1 - u), -11 * (1 - u)), 380 * (1 - u) ** 2, u)
    quick = [(0., *A), (.18, 34., 13., -14., 56., 42., -6., 10., 28., 1.), (.34, 35., 16.5, -15.5, 42., 38., 0., 2., 8., 2.4), (.5, *HOLD)]
    put("knives.again", .5, quick, quick, 0., .1, things=floating(.5, again, 21))
    fast = [(0., 24., 18., -32., 40., 10., 0., 12., 30., 1.), (.15, *HOLD)]
    put("knives.back", .15, fast, fast, .03, .05, things=floating(.15, lambda t, k: ((0., 0., -6 * (1 - c.smooth(t / .13))), 90 * (1 - t / .15), c.smooth(t / .08)), 9))
    breath = [(0., *HOLD), (1.5, 33.3, 15.8, -16.4, 40., 36., -6., 8., 13., 2.2), (3., *HOLD)]
    put("held", 3., breath, breath, .1, .1, True, idle)
    flick = [(0., *HOLD), (.045, 28., 14., -9., 66., 62., -8., 14., 48., .6), (.11, 46., 6., -11., 20., 0., -16., 4., 4., 2.2), (.19, 43., 8., -14., 24., 6., -12., 6., 10., 2.), (.36, *HOLD)]
    shake = [(0., *HOLD), (.11, 31., 16.5, -18.5, 40., 32., -4., 8., 20., 1.7), (.36, *HOLD)]
    for k in range(5):
        put(f"knives.throw{k + 1}", .36, flick if k % 2 else shake, shake if k % 2 else flick, .02)
    both = [(0., *HOLD), (.06, 24., 15., -13., 60., 60., -4., 14., 52., .5), (.14, 46., 11., -9., 6., 26., -4., 2., 2., 2.8), (.26, 43., 13., -12., 12., 28., -2., 4., 8., 2.4), (.45, 30., 17., -26., 30., 20., 0., 12., 24., 1.4)]
    for k in range(5):
        put(f"knives.burst{k + 1}", .45, both, both, .02)

    o = Out(b"TRJ4")
    body = Out()
    for s in (r.skeleton, held):
        rig.write_bones(body, s)
    body.i(5, 1)
    c.write_model(body, bones, thing)
    body.i(2)
    for name, size in (("held", 1.), ("smoke", 1.2)):
        body.text(name).f(190., .62, 620., .55, 9., 9., 14., 5.)
    added = [(name, size, k, clip) for name, size in (("held", 1.), ("smoke", 1.15)) for k, clip in rig.sway(None, size).items()]
    added += [(name, size, "aim2" + k[3:], clip) for name, size in (("held", .5), ("smoke", .5)) for k, clip in rig.sway(None, size).items() if k.startswith("aim.")]
    body.i(len(clips) + len(added))
    for name, enters, leaves, repeats, seconds, frames, things in clips:
        body.text(name).f(enters, leaves, 1.).i(int(repeats))
        rig.write_clip(body, seconds, frames)
        body.i(int(things is not None))
        if things is not None:
            rig.write_clip(body, seconds, things)
    for name, _, k, clip in added:
        body.text(f"{name}.{k}").f(.1, .1, 1.).i(0)
        body += clip
        moves = name == "held" and k in ("run", "walk", "jump", "jumpland")
        body.i(int(moves))
        if moves:
            rig.write_clip(body, 3. if k in ("run", "walk") else .5, idle)

    SELF, PLACE, THROWN = 0, 1, 2
    sounds, events = [], []

    def sound(name, samples, gain, reach=6000., goes=.12, bends=0., straight=1., turning=1., enters=0., peak=.8):
        sounds.append((name, samples, gain, reach, goes, bends, straight, turning, enters, peak))
        return len(sounds) - 1

    def event(name, clip="", start=(), stops=(), ends=(), where=SELF): events.append((name, clip, where, stops, start, ends))

    rush = lambda a, b: (lambda k: a + (b - a) * k)
    flies = sound("SmokeFly", [air(2.1, lambda k: 1500 + 500 * math.sin(k * 30), 3, .06, .2)], .32, 4200., .15, 260.)
    throw = sound("SmokeThrow", [air(.34, rush(900, 4200), 11 + k, .35) for k in range(2)], .55)
    opens = sound("SmokeOpen", [c.mixed((air(.95, lambda k: 3600 * (1 - k) + 260, 21, .10), 1., 0), (c.tone(.6, lambda t: 62 + 70 * math.exp(-t / .05), .16), .8, .02))], .85, 9000.)
    shuts = sound("SmokeClose", [air(.7, rush(500, 2600), 31, .75)], .45, 6000.)
    updraft = sound("Updraft", [c.mixed((air(.85, lambda k: 500 + 4200 * math.sin(math.pi * k ** .6), 41, .18), 1., 0), (c.tone(.5, lambda t: 70 + 90 * t, .14), .7, 0))], .8, 9000.)
    dash = sound("Dash", [c.mixed((air(.62, lambda k: 5200 * (1 - k) ** 1.3 + 380, 51 + k, .10), 1., 0), (c.tone(.4, lambda t: 120 - 130 * t, .09), .8, 0), (bell(1480, .10), .12, .01)) for k in range(2)], .85, 10000.)
    prime = sound("Prime", [c.mixed((air(.9, rush(600, 3000), 61, .7), .8, 0), (bell(740, .25), .22, .35), (bell(1110, .25), .2, .50))], .5)
    ready = sound("Ready", [c.mixed((bell(1480, .22), .6, 0), (bell(2220, .18), .3, .05))], .32)
    warns = sound("Warning", [c.mixed((bell(1110, .12), .6, 0), (bell(1110, .12), .6, .16))], .3)
    over = sound("DashOver", [air(.5, rush(2200, 400), 71, .1)], .3)
    again_ = sound("Recharged", [c.mixed(*((bell(880 * 2 ** (n / 12), .25), .5, .07 * i) for i, n in enumerate((0, 7, 12))))], .32)
    full = sound("UltimateReady", [c.mixed(*((bell(587 * 2 ** (n / 12), .5), .4, .09 * i) for i, n in enumerate((0, 4, 7, 11, 14))))], .38)
    glides = sound("Glide", [air(7., lambda k: 900 + 350 * math.sin(k * 47) + 250 * math.sin(k * 113), 81, .05, .1)], .3, goes=.2, straight=.5, turning=1., enters=.12)
    lifts = sound("GlideJump", [air(.4, rush(700, 2400), 91, .3)], .3)
    lands = sound("GlideLand", [air(.35, rush(1700, 300), 95, .1)], .35)
    draw = sound("Unfold", [c.mixed((air(.9, rush(700, 3800), 101, .45), .7, 0), *((c.mixed((bell(1320 * 2 ** (n / 12), .2), .5, 0), (c.fade(c.high(c.noise(.06, n + 5), 4200), .012), .5, 0)), .55, .36 + .07 * i)
                                                                                                for i, n in enumerate((0, 2, 4, 7, 9))))], .55)
    redraw = sound("UnfoldAgain", [c.mixed((air(.45, rush(900, 3600), 105, .4), .7, 0), (bell(1760, .12), .3, .12), (bell(2217, .12), .3, .19))], .45)
    flings = sound("Fling", [c.mixed((air(.26, lambda k: 6500 * (1 - k) + 900, 111 + k, .12), 1., 0), (bell(2350 + 130 * k, .07), .35, 0)) for k in range(4)], .7, 8000.)
    bursts = sound("Burst", [c.mixed((air(.5, lambda k: 6500 * (1 - k) + 500, 121, .08), 1., 0), (c.tone(.35, lambda t: 190 - 240 * t, .08), .7, 0), *((bell(1900 + 210 * i, .09), .22, .012 * i) for i in range(5)))], .9, 9000.)

    event("dash.prime", start=[prime])
    event("dash.ready", start=[ready])
    event("dash.warning", start=[warns])
    event("dash.over", start=[over], ends=["dash.ready"])
    for way in ("forward", "reverse", "left", "right"):
        event("dash." + way, "dash." + way, [dash], [prime], ["dash.ready"])
    event("dash.recharged", start=[again_])
    event("ultimate.ready", start=[full])
    event("updraft", "updraft", [updraft])
    event("smoke.throw", "smoke", [throw])
    event("smoke.fly", start=[flies], where=THROWN)
    event("smoke.letgo", "smoke.close")
    event("smoke.open", start=[opens], stops=[flies], ends=["smoke.fly"], where=PLACE)
    event("smoke.ends", start=[shuts], where=PLACE)
    event("glide.jump", start=[lifts])
    event("glide.start", start=[glides])
    event("glide.end", stops=[glides], ends=["glide.start"])
    event("glide.land", start=[lands])
    event("knives.first", "knives.first", [draw])
    event("knives.again", "knives.again", [redraw])
    event("knives.back", "knives.back")
    for k in range(5):
        event(f"knives.throw{k + 1}", f"knives.throw{k + 1}", [flings])
        event(f"knives.burst{k + 1}", f"knives.burst{k + 1}", [bursts])
    body.i(len(events))
    for name, clip, where, stops, start, ends in events:
        body.text(name).text(clip).i(where, len(stops), *stops, len(start), *start, len(ends))
        for n in ends:
            body.text(n)
    e.write(body)
    body.i(len(sounds))
    for name, samples, gain, reach, goes, bends, straight, turning, enters, peak in sounds:
        c.write_event(body, "Original_" + name, [c.pcm(s, peak) for s in samples], gain)
        body.f(goes, -1., .5, *near(reach), enters, bends, straight, turning)
    body.i(0)  # she says nothing
    m.write(o)
    o += body
    return bytes(o)


def ability_effects(e):
    unit = e.model(fx.ball(), 0)
    wall = e.material(MESH, WALL, OPAQUE, 1., 1., .85)
    puff = e.material(SHEET, SMOKE, COVERS, 1., 60., .85)
    small = e.material(SHEET, SMOKE, COVERS, 1., 14., .8, near=260.)
    around = e.material(SHEET, RING, ADDS, 1.3, near=240.)
    gust = e.material(SHEET, STREAK, ADDS, 1.5, near=200.)
    glow = e.material(SHEET, ROUND, ADDS, 1.)
    streak = e.material(SHEET, STREAK, ADDS, 1.5)
    ring = e.material(SHEET, RING, ADDS, 1.3)
    line = e.material(RIBBON, TRAIL, ADDS, 2.)
    leaf = e.material(SHEET, LEAF, COVERS, 1., 4., .8)
    tone = (.52, .60, .67)

    flies = e.system(emitter(wall, 0., 20., tone, 1., burst=1, lasts=1., local=True, model=unit),
                     emitter(small, (.35, .6), (34., 52.), tone, along(.6, .45, .2, 0.), rate=46., lasts=9., grows=(.7, 1.2, 1.7), spin=(0., 1.), turns=(-.2, .2), sphere=(0., 9.)),
                     emitter(streak, (.15, .28), spread((1., 20., 1.), (2., 46., 1.)), WIND, along(.0, .5, 0.), rate=26., lasts=9., along_path=True, sphere=(8., 18.),
                             speed=((-260., -40., -40.), (-120., 40., 40.))))
    # the ball grows as SmokeCloud::radius says, and the puffs stay on its skin
    opens, lasts, closes, full = .6, 2.5, .5, 335.
    total, n = lasts + closes, 62

    def radius(t):
        if t >= lasts:
            k = (t - lasts) / closes
            return 1. if k < .7 else max(0., (.78 - k) / .08)
        k = t / opens
        if k >= 1:
            return 1.
        return .28 * c.smooth(k / .18) if k < .18 else .28 - .08 * c.smooth((k - .18) / .17) if k < .35 else .2 if k < .8 else .2 + .8 * c.smooth((k - .8) / .2)
    grows = [max(.001, radius(total * k / (n - 1))) for k in range(n)]
    shown = [0. if total * k / (n - 1) < opens * .72 else min(1., (total * k / (n - 1) - opens * .72) / .14) * (1. if total * k / (n - 1) < lasts + .30 else max(0., 1 - (total * k / (n - 1) - lasts - .30) / .18))
             for k in range(n)]
    cloud = e.system(emitter(wall, total, full, tone, 1., burst=1, model=unit, grows=grows),
                     emitter(puff, total, (230., 360.), tone, along(*(.8 * v for v in shown)), burst=64, sphere=(305., 345.), flat=True, spin=(0., 1.), turns=(-.018, .018)),
                     emitter(small, (.7, 1.1), (90., 150.), tone, along(0., .5, .3, 0.), burst=16, delay=.42, sphere=(40., 120.), outward=(3., 6.), drag=3.5, spin=(0., 1.), grows=(.6, 1.5, 2.)),
                     emitter(streak, (.3, .5), spread((2., 40., 1.), (4., 110., 1.)), WIND, along(.8, .5, 0.), burst=18, delay=.44, along_path=True, sphere=(60., 100.), outward=(7., 11.), drag=2.))
    gone = e.system(emitter(puff, (.5, .8), (150., 240.), tone, along(0., .34, .2, 0.), burst=14, sphere=(150., 280.), outward=(.3, .8), spin=(0., 1.), turns=(-.1, .1), grows=(.8, 1.2, 1.5)))
    for k in range(4):
        e.place(f"smoke.fly@{k}", flies)
        e.place(f"smoke.open@{k}", cloud)
        e.place(f"smoke.closes@{k}", gone)

    up = e.system(emitter(around, .42, 420., WIND, along(.8, .4, 0.), burst=2, lock="EPAL_Z", grows=(.15, .7, 1.), start=((0., 0., 4.), (0., 0., 14.))),
                  emitter(small, (.5, .9), (60., 110.), (.80, .87, .92), along(0., .38, .2, 0.), burst=18, sphere=(30., 60.), speed=((-230., -230., 20.), (230., 230., 260.)), drag=3.2, spin=(0., 1.),
                          grows=(.6, 1.3, 1.8)),
                  emitter(gust, (.25, .5), spread((1.6, 50., 1.), (3.4, 130., 1.)), WIND, along(.0, .8, 0.), burst=26, along_path=True, sphere=(30., 80.), speed=((0., 0., 400.), (0., 0., 1100.))))
    e.place("updraft", up, "Ground")
    fall = e.system(emitter(streak, (.12, .26), spread((.12, 7., 1.), (.3, 18., 1.)), (.8, .96, 1.), along(0., .45, 0.), rate=110., lasts=.34, along_path=True,
                            start=((34., -34., 14.), (52., 34., 30.)), speed=((0., 0., -260.), (0., 0., -150.)), local=True))
    e.place("updraft", fall, "Eyes")
    puffs = e.system(emitter(small, (.45, .8), (50., 90.), (.80, .87, .92), along(0., .36, .18, 0.), burst=12, sphere=(10., 40.), start=((0., 0., 40.), (0., 0., 130.)), speed=((-90., -90., -10.), (90., 90., 60.)),
                             drag=2.5, spin=(0., 1.), grows=(.6, 1.3, 1.8)),
                     emitter(around, .3, 260., WIND, along(.7, .3, 0.), burst=1, grows=(.2, .8, 1.), lock="EPAL_Z", start=((0., 0., 6.), (0., 0., 6.))))
    for way, (x, y) in {"forward": (-1, 0), "reverse": (1, 0), "left": (0, 1), "right": (0, -1)}.items():
        # the air goes by: from the point of the view to its edges, or across
        if x:
            air_ = emitter(streak, (.10, .22), spread((.14, 9., 1.), (.34, 26., 1.)), (.82, .97, 1.), along(0., .7, 0.), rate=170., lasts=.42, along_path=True, local=True,
                           start=((60. if x < 0 else 26., 0., 0.), (80. if x < 0 else 34., 0., 0.)), sphere=(13., 26.), radial=(60., 130.) if x < 0 else (-60., -30.), speed=((x * 260., 0., 0.), (x * 180., 0., 0.)))
        else:
            air_ = emitter(streak, (.10, .2), spread((.14, 9., 1.), (.34, 24., 1.)), (.82, .97, 1.), along(0., .6, 0.), rate=150., lasts=.42, along_path=True, local=True,
                           start=((40., -34., -18.), (60., 34., 18.)), speed=((0., y * 300., 0.), (0., y * 460., 0.)))
        e.place("dash." + way, e.system(air_), "Eyes")
        e.place("dash." + way, puffs, "Ground")
    primed = e.system(emitter(streak, (.5, .9), spread((.10, 5., 1.), (.2, 12., 1.)), WIND, along(0., .40, 0.), rate=13., lasts=12., along_path=True, local=True, start=((40., -32., -20.), (50., -25., 14.)),
                              speed=((0., 0., 10.), (0., 2., 26.))),
                      emitter(streak, (.5, .9), spread((.10, 5., 1.), (.2, 12., 1.)), WIND, along(0., .40, 0.), rate=13., lasts=12., along_path=True, local=True, start=((40., 25., -20.), (50., 32., 14.)),
                              speed=((0., -2., 10.), (0., 0., 26.))))
    e.place("dash.ready", primed, "Eyes")
    e.place("dash.prime", e.system(emitter(ring, .5, 74., WIND, along(0., .30, 0.), burst=1, local=True, start=((44., 0., -2.), (44., 0., -2.)), grows=(1.25, .8, .55))), "Eyes")
    wind = e.system(emitter(streak, (.18, .34), spread((.08, 5., 1.), (.18, 13., 1.)), (.84, .97, 1.), along(0., .26, 0.), rate=34., lasts=30., along_path=True, local=True,
                            start=((36., -34., -26.), (56., 34., -8.)), speed=((0., 0., 110.), (0., 0., 190.))))
    e.place("glide.start", wind, "Eyes")
    e.place("glide.land", e.system(emitter(small, (.4, .7), (26., 46.), (.72, .74, .74), along(0., .28, 0.), burst=8, sphere=(12., 30.), speed=((-120., -120., 6.), (120., 120., 30.)), drag=3.5, spin=(0., 1.),
                                           grows=(.6, 1.4))), "Ground")
    snap = [emitter(glow, .11, 13., WIND, along(.55, 0.), burst=1),
            emitter(leaf, (.16, .32), spread((.14, .3, 1.), (.34, .8, 1.)), (.75, .97, 1.), along(1., .8, 0.), burst=6, speed=((20., -50., -40.), (120., 50., 50.)), spin=(0., 1.), turns=(-3., 3.))]
    for k in range(5):
        e.place(f"knives.throw{k + 1}", e.system(*snap), "Held")
        e.place(f"knives.burst{k + 1}", e.system(*snap, emitter(ring, .2, 30., WIND, along(.6, 0.), burst=1, grows=(.3, 1.))), "Held")
    e.place("tracer", e.system(emitter(line, .22, 1.5, WIND, along(.9, .5, .2, 0.), burst=1, beam=True)), at=(10., 0., 0.), scale=(60000., 3800., 0.))


# ---- the spike
def beacon(g, dark, steel, brass, glass, core):
    """A lantern that should never be lit: a core between four arms that open when it is set down. 43 cm with its scale."""
    s, m = Skeleton(), Mesh()
    m.texel = 8.
    s.add("Root")
    s.add("Core", "Root", (0., 0., 15.))
    s.add("Cap", "Root", (0., 0., 27.))
    arms = [(math.cos(math.radians(45 + 90 * k)), math.sin(math.radians(45 + 90 * k))) for k in range(4)]
    for k, (x, y) in enumerate(arms):
        s.add(f"Arm{k + 1}", "Root", (x * 7.2, y * 7.2, 5.2))
    def on(bone, material):
        m.bone, m.material = s[bone], material
        return m
    on("Root", dark).tube((0, 0, 0), (0, 0, 2.2), 11.4, 10.4, 40)
    on("Root", steel).tube((0, 0, 2.2), (0, 0, 3.0), 10.6, 9.6, 40)
    on("Root", brass).tube((0, 0, 3.0), (0, 0, 5.0), 6.6, 5.6, 32)
    on("Root", dark).tube((0, 0, 5.0), (0, 0, 7.8), 4.4, 3.4, 24, hole=2.4)
    on("Root", core).tube((0, 0, 3.0), (0, 0, 3.2), 9.1, 9.0, 40)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        on("Root", brass).blob((10.1 * math.cos(a), 10.1 * math.sin(a), 2.5), (.75, .75, .5), ONE, 10, 6)
    # the core: a seed of light in a cage of thin rings
    on("Core", core).blob((0, 0, 15), (2.7, 2.7, 5.2), ONE, 20, 14, .9)
    for k in range(3):
        on("Core", brass).tube((0, 0, 11.6 + 3.1 * k), (0, 0, 12.2 + 3.1 * k), 3.5, 3.5, 24)
    on("Cap", dark).tube((0, 0, 25.4), (0, 0, 29.0), 6.6, 5.2, 32)
    on("Cap", brass).tube((0, 0, 24.8), (0, 0, 25.5), 7.1, 6.9, 32)
    on("Cap", steel).tube((0, 0, 29.0), (0, 0, 30.4), 3.0, 2.6, 24)
    on("Cap", core).tube((0, 0, 23.4), (0, 0, 24.9), 2.0, 2.6, 20)
    for q in range(16):  # its ring
        a, b = (2 * math.pi * p / 16 for p in (q, q + 1))
        on("Cap", steel).capsule((3.3 * math.cos(a), 0, 33.2 + 3.3 * math.sin(a)), (3.3 * math.cos(b), 0, 33.2 + 3.3 * math.sin(b)), .62, .62, 8)
    for k, (x, y) in enumerate(arms):
        way = [(7.2, 5.2), (9.9, 9.2), (10.4, 15.), (9.4, 20.6), (6.9, 24.6)]
        for (r0, z0), (r1, z1) in zip(way, way[1:]):
            on(f"Arm{k + 1}", dark).capsule((x * r0, y * r0, z0), (x * r1, y * r1, z1), 1.25, 1.1, 12)
            on(f"Arm{k + 1}", brass).capsule((x * (r0 + .95), y * (r0 + .95), z0), (x * (r1 + .95), y * (r1 + .95), z1), .5, .5, 8)
        on(f"Arm{k + 1}", steel).blob((x * 7.2, y * 7.2, 5.2), (1.9, 1.9, 1.6), ONE, 14, 8, .8)
        on(f"Arm{k + 1}", glass).capsule((x * 9.3, y * 9.3, 10.5), (x * 9.2, y * 9.2, 19.5), .65, .65, 8)
    return s, m


def beacon_pose(s, opened=0., rises=0., turned=0., cap=0.):
    """opened: degrees that the arms fall outward; the rest in cm and degrees"""
    moves = {"Core": (c.turn(c.Z, turned), (0., 0., rises)), "Cap": (c.turn(c.Z, -turned * .5), (0., 0., cap))}
    for k in range(4):
        a = math.radians(45 + 90 * k)
        moves[f"Arm{k + 1}"] = (c.turn((-math.sin(a), math.cos(a), 0.), opened), (0., 0., 0.))
    return s.moved(**moves)


def key(dark, steel, brass, glow, accent):
    """What puts it out: a fork on a handle, with a light between its two prongs."""
    s, m = Skeleton(), Mesh()
    m.texel = 6.
    s.add("Root")
    def on(material):
        m.bone, m.material = 0, material
        return m
    on(dark).tube((0, 0, -6.2), (0, 0, 4.4), 1.55, 1.7, 22)
    for k in range(6):
        on(accent).tube((0, 0, -5.4 + 1.6 * k), (0, 0, -4.9 + 1.6 * k), 1.78, 1.78, 22)
    on(brass).tube((0, 0, -7.2), (0, 0, -6.2), 1.2, 1.75, 22)
    on(steel).box((-2.0, -1.5, 4.2), (4.2, 1.5, 7.4), .5)
    on(brass).tube((4.2, 0, 5.8), (5.6, 0, 5.8), 1.5, 1.1, 20)
    for k in (-1, 1):
        for a, b in (((5.2, 0, 5.8), (6.6, k * 1.9, 5.8)), ((6.6, k * 1.9, 5.8), (13.4, k * 1.9, 5.8)), ((13.4, k * 1.9, 5.8), (14.6, k * 1.5, 5.8))):
            on(steel).capsule(a, b, .5, .42, 12)
    on(glow).blob((9.4, 0, 5.8), (1.25, 1.05, 1.05), ONE, 16, 10)
    on(glow).blob((.6, 0, 7.45), (1.5, .55, .22), ONE, 12, 6, .7)
    return s, m


SITES = (("Saltlantern", "A", (15, 1), (18, 4)), ("Saltlantern", "B", (7, 7), (14, 8)), ("Sunquarry", "A", (6, 6), (14, 9)), ("Sunquarry", "B", (15, 12), (18, 14)))


def spike_effects(e):
    unit = e.model(fx.ball(1., 64, 36), 0)
    shell = e.material(MESH, SHELL, ADDS, 1.5, 90.)
    glow = e.material(SHEET, ROUND, ADDS, 1.3, 45.)
    ring = e.material(SHEET, RING, ADDS, 1.6)
    streak = e.material(SHEET, STREAK, ADDS, 2.2)
    fire = e.material(SHEET, FIRE, ADDS, 2.2, 60., near=500.)
    dust = e.material(SHEET, SMOKE, COVERS, 1., 80., .8, near=1500.)
    haze = e.material(SHEET, SMOKE, COVERS, 1., 30., .5)
    flat = dict(lock="EPAL_Z", start=((0., 0., 3.), (0., 0., 3.)))
    motes = lambda rate, tone, high: emitter(streak, (.5, 1.1), spread((.5, 4., 1.), (1.1, 11., 1.)), tone, along(0., .9, 0.), rate=rate, lasts=1., loops=0, along_path=True, sphere=(18., 46.),
                                             speed=((-8., -8., 30.), (8., 8., high)))
    halo = lambda size, tone, much: emitter(glow, 0., size, tone, much, burst=1, lasts=1., start=((0., 0., 20.), (0., 0., 20.)))
    e.place("on", e.system(emitter(ring, .7, 190., AMBER, along(.9, .4, 0.), burst=1, grows=(.1, .8, 1.), **flat), halo(110., AMBER, .15), motes(6., AMBER, 60.)), "Ground")
    for k in range(6):
        u = k / 5
        tone = c.lerp(AMBER, (1., .30, .12), u)
        parts = [halo(120 + 150 * u, tone, .16 + .34 * u), motes(12 + 60 * u, tone, 80 + 260 * u),
                 emitter(ring, 1.1 - .6 * u, 240 + 260 * u, tone, along(0., .5, 0.), rate=1.2 + 3 * u, lasts=1., loops=0, grows=(1., .5, .12), **flat)]
        if k == 5:
            parts.append(emitter(ring, 1.4, 900., tone, along(0., 1., 1.), burst=1, grows=(1., .35, .05), **flat))
        e.place(f"stage.{k + 1}", e.system(*parts), "Ground")
    for name, tone in (("beep", AMBER), ("beepred", CYAN)):
        for k in range(4):
            e.place(f"{name}.{k}", e.system(emitter(glow, .30 - .04 * k, 120., tone, along(.85, .3, 0.), burst=1, start=((0., 0., 20.), (0., 0., 20.))),
                                            emitter(ring, .55 - .09 * k, 150., tone, along(.7, .3, 0.), burst=1, grows=(.15, .75, 1.), **flat)), "Ground")
    e.place("defused", e.system(emitter(ring, .8, 420., CYAN, along(1., .5, 0.), burst=2, grows=(.1, .8, 1.), **flat),
                                emitter(streak, (.4, .9), spread((.8, 8., 1.), (1.6, 22., 1.)), CYAN, along(1., .8, 0.), burst=34, along_path=True, start=((0., 0., 20.), (0., 0., 20.)), sphere=(4., 12.),
                                        outward=(9., 26.), drag=2.5, pull=(0., 0., -260.)),
                                emitter(haze, (.9, 1.5), (40., 70.), (.7, .76, .8), along(0., .3, .15, 0.), burst=7, sphere=(6., 20.), speed=((-30., -30., 20.), (30., 30., 90.)), drag=1.6, spin=(0., 1.), grows=(.7, 1.5)),
                                emitter(glow, .5, 200., CYAN, along(.9, .3, 0.), burst=1, start=((0., 0., 20.), (0., 0., 20.)))), "Ground")
    # the blast grows and shrinks as Spike::blast says
    total, n = 3.75 + 3500 / 1500, 90
    def blast(t): return min(3500., 2800 * t) if t <= 3.75 else max(0., 3500 - 1500 * (t - 3.75))
    grows = [max(.002, blast(total * k / (n - 1)) / 3500) for k in range(n)]
    e.place("explosion", e.system(
        emitter(shell, total, 3500., (1., .52, .20), along(*([1.] * 7 + [.7, 0.])), burst=1, model=unit, grows=grows),
        emitter(shell, total, 3180., (1., .25, .16), along(*([.55] * 7 + [.3, 0.])), burst=1, model=unit, grows=grows),
        emitter(glow, .7, 2600., (1., .82, .55), along(1., .5, 0.), burst=2, grows=(.5, 1.)),
        emitter(fire, (.9, 1.7), (380., 820.), WHITE, along(0., 1., .8, 0.), burst=34, sphere=(60., 260.), outward=(3., 7.), drag=1.9, spin=(0., 1.), turns=(-.12, .12), grows=(.5, 1.1, 1.5)),
        emitter(dust, (2.5, 4.5), (500., 950.), (.42, .36, .32), along(0., .6, .4, 0.), burst=26, delay=.15, sphere=(200., 500.), outward=(1.6, 3.4), drag=1., spin=(0., 1.), turns=(-.04, .04), grows=(.6, 1.2, 1.6)),
        emitter(streak, (.7, 1.5), spread((5., 60., 1.), (12., 190., 1.)), AMBER, along(1., .8, 0.), burst=70, along_path=True, sphere=(20., 60.), outward=(24., 70.), pull=(0., 0., -700.)),
        emitter(ring, 1.2, 7000., (1., .66, .34), along(1., .6, 0.), burst=1, grows=(.02, .5, 1.), **flat)), "Ground")
    e.place("killed", e.system(emitter(glow, 1.1, 240., (1., .62, .32), along(1., .7, .3, 0.), burst=3, local=True)), "Eyes")
    e.place("kills", e.system(emitter(streak, (.3, .8), spread((1., 12., 1.), (2., 34., 1.)), AMBER, along(1., .7, 0.), burst=22, along_path=True, sphere=(10., 30.), outward=(8., 22.), drag=2.),
                              emitter(fire, (.4, .8), (50., 100.), WHITE, along(0., 1., 0.), burst=6, sphere=(5., 25.), speed=((-60., -60., 30.), (60., 60., 160.)), spin=(0., 1.))))
    small = e.material(SHEET, STREAK, ADDS, 1.8)
    e.place("defusing", e.system(emitter(small, (.12, .3), spread((.12, 1.2, 1.), (.25, 3.2, 1.)), CYAN, along(1., .7, 0.), rate=26., lasts=1., loops=0, along_path=True, start=((13., -2., 5.), (15., 2., 7.)),
                                         speed=((20., -40., -30.), (80., 40., 50.)), pull=(0., 0., -120.)),
                                 emitter(glow, 0., 6.5, CYAN, .5, burst=1, lasts=1., local=True, start=((9.4, 0., 5.8), (9.4, 0., 5.8)))), "Held")


WHITE = (1., 1., 1.)


def spike_file():
    from . import maps
    paint = guns.Paint((.16, .52, .56))
    m = paint.m
    core = m.add("Core", (1.5, .58, .12), -1, m.surface(0., .5), options=LIT)
    defusing = m.add("Core while it is put out", (.16, .95, 1.5), -1, m.surface(0., .5), options=LIT)
    defused = m.add("Core without light", (.05, .07, .08), -1, m.surface(.2, .25, .8))
    bead = m.add("Bead", (.14, .85, 1.25), -1, m.surface(0., .5), options=LIT)
    e = fx.Effects(m)
    spike_effects(e)
    s, mesh = beacon(None, paint.dark, paint.steel, paint.brass, paint.lens, core)
    o = Out()
    c.write_model(o, s, mesh)
    pose = lambda **k: beacon_pose(s, **k)
    over = lambda v, n: [v(k / (n - 1)) for k in range(n)]
    wave = lambda k: math.sin(2 * math.pi * k)
    rig.write_clip(o, 4., over(lambda k: pose(opened=34 + 1.5 * wave(k), rises=2.6 + .7 * wave(k + .2), turned=360 * k, cap=3.2 + .3 * wave(k)), 41))
    beat = [(ONE, (0., 0., z), (0., 0., 0.)) for z in (0., 1.3, .7, .3, .1, 0., 0., 0., 0.)]
    rig.write_clip(o, 1.5, beat, [s["Core"]], 1)
    rig.write_clip(o, 2., over(lambda k: pose(opened=40 * c.smooth(k * 1.6) - 6 * c.smooth(k * 1.6 - .6), rises=2.6 * c.smooth(k * 1.3), turned=720 * k * k, cap=3.2 * c.smooth(k * 2)), 41))
    rig.write_clip(o, 2., over(lambda k: pose(opened=17, rises=1.2, turned=360 * k, cap=1.4), 21))
    rig.write_clip(o, 2., over(lambda k: pose(opened=3, rises=.2 + .2 * wave(2 * k), turned=180 * k, cap=.2), 21))
    rig.write_clip(o, .8, over(lambda k: pose(opened=3 * (1 - c.smooth(k * 3)), rises=.2 - 1.2 * c.smooth(k * 2), turned=40 * (1 - c.smooth(k)), cap=.2 - 1.1 * c.smooth(k * 2.5)), 13))
    o.i(core, defusing, defused)
    nothing = (ONE, (0., 0., 0.), (1., 1., 1.))
    for _ in range(2):  # the ring and the cracks: its effects draw them
        o.i(0).bone(nothing)
    o.i(len(SITES))
    for town, name, (x0, y0), (x1, y1) in SITES:
        plan = {"Saltlantern": maps.SALTLANTERN, "Sunquarry": maps.SUNQUARRY}[town]["plan"]
        w, h = len(plan[0]) * maps.CELL / 2, len(plan) * maps.CELL / 2
        o.text(town).text(name).f(x0 * maps.CELL - w, y0 * maps.CELL - h, 0., (x1 + 1) * maps.CELL - w, (y1 + 1) * maps.CELL - h, 320.)
    tool = key(paint.dark, paint.steel, paint.brass, bead, paint.accent)
    for _ in range(2):
        c.write_model(o, *tool)
    o.i(0).bone(nothing).i(bead, 0, 0)  # no screen

    r = rig.Rig(paint)
    rig.write_bones(o, r.skeleton)
    grip = lambda v: (r.hand("R", v)[1], c.add(r.hand("R", v)[0], c.rot(r.hand("R", v)[1], (8.3, -.2, -2.9))))
    # the key stands in the fist: the palm looks to the left, the thumb is up
    holds = lambda x=0., y=0., z=0., turn=0., tilt=0.: (33. + x, 10. + y, -12.5 + z, 84. + turn, tilt, -8., 48., 74., .3)
    helps = lambda x=0., z=0., curl=28.: (38. + x, 6., -17. + z, 40., 20., -24., 18., curl, 1.1)
    def upright(track):
        def at(t):
            v = guns.track(track, t) if isinstance(track, list) else track
            return (c.qunit(c.qmul(c.euler(v[3] - 84., v[4], v[5] * .4), ONE)), grip(v)[1])
        return at
    enters = [(0., 20., 20., -42., 60., -30., 0., 48., 74., .3), (.30, *holds(3., 0., 1.5, -8., 4.)), (.45, *holds())]
    left = [(0., *rig.AWAY), (.22, 26., 10., -34., 40., 10., -10., 16., 40., .8), (.45, *helps())]
    works = [(0., *holds()), (.25, *holds(1.2, -.4, .3, 17., -3.)), (.55, *holds(1.3, -.4, .3, 15., -3.)), (.80, *holds(.2, .3, -.2, -15., 2.)), (1.15, *holds(.3, .3, -.2, -13., 2.)), (1.4, *holds())]
    steady = [(0., *helps()), (.35, *helps(.5, .5, 20.)), (.8, *helps(-.3, .2, 34.)), (1.4, *helps())]
    leaves = [(0., *holds()), (.2, 20., 20., -42., 60., -30., 0., 48., 74., .3)]
    for seconds, a, b in ((.45, enters, left), (1.4, works, steady), (.2, leaves, [(0., *helps()), (.2, *rig.AWAY)])):
        rig.write_clip(o, seconds, r.film(seconds, a, b, upright(a)))
    e.write(o)
    spike_sounds(o)
    out = Out(b"TRS2")
    m.write(out)
    out += o
    return bytes(out)


def spike_sounds(o):
    beep = c.mixed((bell(1244, .09), .8, 0), (c.tone(.3, 622, .07), .6, 0), (c.fade(c.high(c.noise(.05, 3), 3000), .008), .4, 0))
    alarm = [x * (1 + .5 * math.sin(i / c.RATE * 2 * math.pi * 19)) for i, x in enumerate(hum(1.05, lambda k: 1244 + 500 * k, 1, .4))]
    rumble = lambda seconds, a, b, seed: c.mixed((hum(seconds, lambda k: a + (b - a) * k, seed, .5), 1., 0), (c.low(c.noise(seconds, seed), 420), .5, 0))
    boom = c.mixed((c.tone(3.2, lambda t: 34 + 95 * math.exp(-t / .09), .75), 1.2, 0), (c.fade(c.low(c.noise(3.6, 7), lambda t: 300 + 7500 * math.exp(-t / .22)), .8), 1.5, 0),
                   (c.fade(c.high(c.noise(.5, 8), 1800), .05), .6, 0))
    edge = c.fade(c.low(c.high(c.noise(3.8, 9), 90), lambda t: 900 + 500 * math.sin(t * 9)), 2.2, .3)
    tick = c.mixed((c.click(4, 1800), .9, 0), (c.click(5, 2400), .7, .11), (air(.4, lambda k: 900 + 1500 * k, 12, .6), .35, .05))
    off = c.mixed((c.tone(.9, lambda t: 760 * math.exp(-t / .35) + 60, .35), .8, 0), (c.click(6, 900), .8, .05), *((bell(698 * 2 ** (n / 12), .35), .35, .16 + .07 * i) for i, n in enumerate((0, 5, 9))))
    hit = c.mixed((c.tone(1.2, lambda t: 42 + 60 * math.exp(-t / .06), .4), 1., 0), (c.fade(c.low(c.noise(1.4, 13), 1200), .35), .9, 0))
    # what charges it begins when each stage does: see kStages in spike_view.cpp
    stages = [(2., rumble(8., 46, 50, 1), .16), (25., rumble(10.2, 52, 60, 2), .24), (35., rumble(3.2, 64, 74, 3), .32), (38., rumble(3.2, 78, 92, 4), .4), (41., rumble(4., 98, 150, 5), .5)]
    charge = c.mixed((hum(7., lambda k: 110 * 2 ** (k * 2.2), 6, 1.), .8, 0), (air(7., lambda k: 500 + 5200 * k * k, 14, .96), .9, 0))
    list_ = [("Beep", beep, .62, 0., 6500.), ("LongBeep", alarm, .62, 0., 9000.), *((f"Stage{k + 1}", s, g, at, 4200.) for k, (at, s, g) in enumerate(stages)), ("Charge", charge, .55, 38., 8000.),
             ("Explosion", boom, 1., 0., 12000.), ("Ring", edge, .7, 0., 6000.), ("DefuseStart", tick, .7, 0., 6500.), ("ShutDown", off, .75, 0., 9000.), ("KillsPlayer", hit, .9, 0., 9000.),
             ("KillsBot", hit, .6, 0., 9000.)]
    o.i(len(list_))
    for name, s, gain, lag, reach in list_:
        c.write_event(o, "Original_" + name, [c.pcm(s, .85)], gain, lag)
        o.f(0., 0., *near(reach, 1.3))
