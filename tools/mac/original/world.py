"""What answers to the player: bullets on walls and bodies (Impacts.fx), steps and hits by surface (surfaces/) and the emblem of a kill
(banners/). Formats in impacts.cpp, surface_sounds.cpp and kill_banner.cpp.
"""
import math

import numpy as np

from . import core as c
from . import fx, guns
from .art import cells, clamp, clouds, mix, rgb, step, texture
from .core import Materials, Out
from .fx import ADDS, COVERS, LEAF, RING, ROUND, SHEET, SMOKE, STREAK, along, emitter, spread

CONCRETE, DIRT, GRASS, WATER, METAL, WOOD, GLASS = 1, 2, 3, 4, 5, 6, 8
SURFACES = 24


# ---- marks on the walls
def place(n):
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    return np.hypot(x, y), np.arctan2(y, x)


def hole(kind, seed, n=64):
    """A hole with what broke around it: colour, and alpha."""
    r, g = place(n)
    rough = clouds(n, 7, seed, 4) - .5
    wave = .10 * np.sin(g * 3 + seed) + .07 * np.sin(g * 7 + seed * 2.3)
    d, _ = cells(n, 9, seed + 1, 1.)
    if kind == "stone":
        deep = step(.30, .17, r + .35 * rough * r)
        broken = step(.72, .45, r + wave + .8 * rough)
        crumbs = step(.95, .70, r + .6 * rough) * step(.16, .08, d) * .55
        colour = mix(mix(rgb((.62, .59, .55)) * (.8 + .7 * (rough[..., None] + .2)), rgb((.26, .24, .22)), step(.50, .25, r)[..., None]), rgb((.02, .02, .02)), deep[..., None])
        alpha = np.maximum(np.maximum(broken * .9, crumbs), deep)
    elif kind == "wood":
        y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
        q = np.hypot(x * 1.9, y * .85 + .25 * rough)
        fibre = clouds(n, 24, seed + 3, 3, 3)
        broken = step(.80, .35, q + .8 * (fibre - .5))
        deep = step(.34, .2, r)
        colour = mix(rgb((.66, .48, .28)) * (.7 + .6 * fibre[..., None]), rgb((.03, .02, .015)), deep[..., None])
        alpha = np.maximum(broken * .92, deep)
    elif kind == "metal":
        deep = step(.27, .2, r)
        lip = np.exp(-((r - .34) / .07) ** 2)
        scorch = step(.95, .3, r + .3 * rough) * .5
        colour = mix(mix(rgb((.10, .10, .11)), rgb((.86, .84, .80)), lip[..., None]), rgb((.01, .01, .01)), deep[..., None])
        alpha = np.maximum(np.maximum(scorch, lip * .95), deep)
    elif kind == "glass":
        rays = np.abs(np.sin(g * 4.5 + 2.5 * rough + seed)) < .05 + .02 / (r + .1)
        rings = np.abs(np.sin(r * 15 + 3 * rough)) < .10
        alpha = np.maximum((rays | (rings & (r > .25))) * step(1., .5, r) * .8, step(.2, .12, r))
        colour = mix(rgb((.90, .96, 1.)) * np.ones((n, n, 1)), rgb((.05, .07, .08)), step(.2, .12, r)[..., None])
    else:  # scratch of a blade
        y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
        bow = y - .16 * (1 - x * x) + .03 * rough
        thick = .055 * clamp(1 - x * x) ** .6 * (1 + rough)
        cut, edge = step(thick, thick * .4, np.abs(bow)), step(thick * 2.4 + .01, thick, np.abs(bow))
        colour = mix(rgb((.80, .78, .74)) * np.ones((n, n, 1)), rgb((.05, .045, .04)), cut[..., None])
        alpha = np.maximum(cut * .95, edge * .6) * step(1., .8, np.abs(x))
    return texture(np.concatenate([np.clip(colour, 0, 1) * np.ones((n, n, 1)), clamp(alpha)[..., None]], 2))


KINDS = {CONCRETE: "stone", DIRT: "stone", GRASS: "stone", WATER: None, METAL: "metal", WOOD: "wood", GLASS: "glass"}
DUST = {"stone": (.64, .60, .54), "wood": (.60, .47, .33), "metal": (.34, .34, .35), "glass": (.85, .92, .95)}


def debris(e, kind, size=1.):
    """What jumps out of a wall. X goes away from it."""
    dust = e.material(SHEET, SMOKE, COVERS, 1., 10., .9)
    chip = e.material(SHEET, LEAF, COVERS, 1., 4., .9)
    spark = e.material(SHEET, STREAK, ADDS, 2.4)
    glow = e.material(SHEET, ROUND, ADDS, 1.2)
    tone = DUST[kind]
    s = size
    out = []
    if kind != "glass":
        thick = {"stone": .55, "wood": .34, "metal": .16}[kind]
        out.append(emitter(dust, (.5, .95), (11 * s, 19 * s), tone, along(0., thick, thick * .6, thick * .2, 0.), burst=3, grows=(.35, 1.3, 1.9, 2.3),
                           speed=((40., -22., -14.), (150. * s, 22., 40.)), drag=3.2, pull=(0., 0., -14.), spin=(0., 1.), turns=(-.12, .12)))
    pieces = {"stone": 6, "wood": 8, "metal": 0, "glass": 12}[kind]
    if pieces:
        long = (spread((.7, .9, 1.), (1.7, 2.2, 1.)) if kind == "stone" else spread((.5, 2., 1.), (1., 5., 1.)) if kind == "wood" else spread((.6, .8, 1.), (1.6, 2.6, 1.)))
        out.append(emitter(chip, (.45, .9), long, tuple(v * (.8 if kind != "glass" else 1.) for v in tone), along(1., 1., 1., 0.), burst=pieces,
                           speed=((90., -130., -60.), (330. * s, 130., 220.)), pull=(0., 0., -820.), spin=(0., 1.), turns=(-4., 4.)))
    if kind == "metal":
        out.append(emitter(spark, (.12, .38), spread((.5, 7., 1.), (.9, 15., 1.)), (1., .72, .34), along(1., .9, .5, 0.), burst=13, along_path=True,
                           speed=((160., -330., -260.), (620., 330., 420.)), pull=(0., 0., -900.)))
        out.append(emitter(glow, .07, 24 * s, (1., .74, .42), along(.8, 0.), burst=1))
    elif kind == "stone":
        out.append(emitter(spark, (.05, .11), spread((.35, 4., 1.), (.6, 8., 1.)), (1., .80, .50), along(.8, .5, 0.), burst=3, along_path=True,
                           speed=((140., -240., -200.), (480., 240., 300.))))
    return out


def splash(e):
    drop = e.material(SHEET, LEAF, COVERS, 1., 4., .9)
    ring = e.material(SHEET, RING, COVERS, 1., 4., .9)
    return [emitter(drop, (.35, .6), spread((.5, 1.2, 1.), (1.1, 3., 1.)), (.75, .88, .95), along(.85, .7, 0.), burst=14, along_path=True,
                    speed=((150., -80., -80.), (420., 80., 80.)), pull=(0., 0., -950.)),
            emitter(ring, .6, 46., (.80, .92, .98), along(.6, .3, 0.), burst=1, grows=(.2, .8, 1.), lock="EPAL_X", local=True)]


def body(e, blood, killed):
    """A hit on the lamp keeper: either red mist or the light that leaks out of it."""
    out = []
    n = 2 if killed else 1
    if blood:
        mist = e.material(SHEET, SMOKE, COVERS, 1., 6., .75)
        drop = e.material(SHEET, LEAF, COVERS, 1., 4., .8)
        out.append(emitter(mist, (.28, .5), (9. * n, 16. * n), (.62, .035, .03), along(0., .75, .4, 0.), burst=2 * n, grows=(.4, 1.2, 1.7),
                           speed=((40., -40., -20.), (190., 40., 60.)), drag=3., spin=(0., 1.)))
        out.append(emitter(drop, (.3, .6), spread((.5, 1.2, 1.), (1.2, 3.4, 1.)), (.50, .02, .02), along(1., 1., 0.), burst=7 * n, along_path=True,
                           speed=((90., -130., -60.), (380., 130., 190.)), pull=(0., 0., -900.)))
    else:
        spark = e.material(SHEET, STREAK, ADDS, 2.4)
        glow = e.material(SHEET, ROUND, ADDS, 1.3)
        ring = e.material(SHEET, RING, ADDS, 1.1)
        out.append(emitter(spark, (.14, .36), spread((.6, 6., 1.), (1.1, 15., 1.)), (1., .78, .40), along(1., .8, 0.), burst=9 * n, along_path=True,
                           speed=((120., -300., -200.), (560., 300., 340.)), pull=(0., 0., -700.)))
        out.append(emitter(glow, .12, 34. * n, (1., .76, .42), along(.8, .3, 0.), burst=1))
        if killed:
            out.append(emitter(ring, .3, 90., (1., .80, .50), along(.9, .4, 0.), burst=1, grows=(.2, .85, 1.)))
    return out


def curve(o, *points):
    o.i(len(points))
    for p in points:
        o.f(*p)


def impacts_file():
    m = Materials()
    e = fx.Effects(m)
    marks = {k: [m.picture(hole(k, 7 + 11 * q)) for q in range(2)] for k in ("stone", "wood", "metal", "glass", "blade")}
    lines = []
    sizes = {0: (.8, 2.6), 1: (1., 3.2), 2: (1.5, 4.8), 3: (1., 3.2), 4: (.8, 2.8), 5: (.8, 2.8), 6: (1.1, 3.6)}
    for surface, kind in KINDS.items():
        for category, (size, half) in sizes.items():
            s = e.system(*(debris(e, kind, size) if kind else splash(e)))
            e.place(f"{category}.{surface}", s)
            if kind:
                lines.append((category, surface, marks[kind][category % 2], half * (1.25 if kind != "metal" else 1.) * (2.6 if kind == "glass" else 1.), 180.))
    for which in range(6):
        e.place(f"{10 + which}.1", e.system(*debris(e, "metal", .6)[:1], *debris(e, "stone", .5)))
        lines.append((10 + which, 1, marks["blade"][which % 2], 17. if which == 3 else 12., 8.))
    swings = []
    for blood in (True, False):
        for region in ("cabeca", "perna", "corpo"):
            for killed in (False, True):
                name = ("sangue." if blood else "faisca.") + region + ("mata" if killed else "")
                e.place(name, e.system(*body(e, blood, killed)))
                swings.append(name)
    o = Out(b"TRIA")
    m.write(o)
    e.write(o)
    o.i(len(guns.GUNS))
    for name, g in guns.GUNS.items():
        kind = g["kind"]
        light = kind in ("pistol", "smg", "sawed", "pump", "auto_shotgun") and not g.get("heavy")
        big = kind in ("sniper", "double", "lmg", "lever")
        o.text(name).i(0 if light else 2 if big else 1).f(.55 if light else 1.8 if big else 1., 1.)
    # how much of a bullet each centimetre takes
    hard = {0: 2.2, CONCRETE: 2.2, DIRT: 1.8, GRASS: 1.8, WATER: .5, METAL: 2.6, WOOD: .85, GLASS: .2}
    o.i(SURFACES).f(*(hard.get(k, 2.2) for k in range(SURFACES)))
    curve(o, (0., 1.), (20., .82), (60., .55), (100., .30))
    o.i(len(lines))
    for category, surface, tex, half, turns in lines:
        o.i(category, surface, 0, tex, 1)  # no change with the distance; covers what is behind
        o.f(half, 3., 14., 0., 2.5, 0., turns, 0., 0., 1.)
        o.i(0, 0)
    o.i(0, 0, 0)  # no darts, nothing of skins, no knives with marks of their own
    o.i(len(swings))
    for n in swings:
        o.text(n).i(0)
    o.i(0, 0)
    return bytes(o)


# ---- steps and hits
def grit(seconds, seed, cut, body_, tau):
    return c.fade(c.low(c.high(c.noise(seconds, seed), body_), cut), tau, .004)


def thud(pitch, tau, seconds=.16):
    return c.tone(seconds, lambda t: pitch * (1 + .5 * math.exp(-t / .012)), tau)


def step_of(surface, seed, strong=1.):
    """A boot on the ground: the heel, and then what the sole finds there."""
    if surface == METAL:
        parts = [(thud(150, .03), .7, 0), (c.tone(.3, 430 + 17 * (seed % 5), .07), .22, 0), (c.tone(.3, 1130 + 41 * (seed % 5), .045), .13, 0), (grit(.12, seed, 5200, 900, .02), .5, .012)]
    elif surface == WOOD:
        parts = [(thud(118, .035), 1., 0), (c.tone(.2, 265 + 9 * (seed % 7), .035), .35, .004), (grit(.12, seed, 2600, 400, .022), .5, .012)]
    elif surface == WATER:
        parts = [(thud(90, .03), .4, 0), (c.fade(c.low(c.high(c.noise(.34, seed), 500), lambda t: 900 + 3600 * math.exp(-t / .05)), .08, .012), 1., 0)]
    elif surface in (DIRT, GRASS):
        parts = [(thud(84, .035), .8, 0), (grit(.2, seed, 1900, 250, .05), .8, .008)]
    elif surface == GLASS:
        parts = [(thud(130, .025), .6, 0), (c.fade(c.high(c.noise(.2, seed), 3500), .04), .5, .01)]
    else:
        parts = [(thud(102, .032), .95, 0), (grit(.16, seed, 3600, 700, .024), .65, .006), (grit(.12, seed + 1, 4200, 900, .03), .25, .05)]
    return c.mixed(*((s, g * (strong if k == 0 else 1.), at) for k, (s, g, at) in enumerate(parts)))


def hit_of(surface, seed):
    """A bullet, or the edge of a blade."""
    if surface == METAL:
        return c.mixed((c.fade(c.high(c.noise(.1, seed), 1600), .012), 1., 0), (c.tone(.5, 2150 + 130 * (seed % 4), .09), .4, 0), (c.tone(.5, 3480 + 90 * (seed % 3), .06), .25, 0))
    if surface == WOOD:
        return c.mixed((c.fade(c.low(c.noise(.14, seed), 2400), .022), 1., 0), (thud(190, .03), .8, 0))
    if surface == WATER:
        return c.fade(c.low(c.high(c.noise(.3, seed), 400), 2600), .07, .006)
    if surface == GLASS:
        return c.mixed((c.fade(c.high(c.noise(.4, seed), 3800), .07), 1., 0), *((c.tone(.4, 3000 + 610 * k + 70 * (seed % 3), .07), .2, .012 * k) for k in range(4)))
    return c.mixed((c.fade(c.high(c.noise(.2, seed), 700), .022), 1., 0), (thud(150, .02), .7, 0), (grit(.25, seed + 1, 3000, 900, .07), .3, .03))


ALL = (CONCRETE, DIRT, GRASS, WATER, METAL, WOOD, GLASS)


def event_file(name, make, gain, reach, peak=.8, turns=3):
    """One sound for each surface; those that are not in ALL sound as stone. reach: cm where it stops being heard."""
    o = Out(b"TRV2")
    o.i(SURFACES, *(ALL.index(k) if k in ALL else 0 for k in range(SURFACES)))
    o.i(len(ALL))
    for s in ALL:
        c.write_event(o, f"Original_{name}_{s}", [c.pcm(make(s, 100 * s + 7 * k + len(name)), peak) for k in range(turns)], gain)
    near = [max(0., 1 - k * 250 / reach) ** 1.7 for k in range(41)]
    for _ in ALL:
        o.f(-1.5, 1.).f(*near)
    return bytes(o)


def surfaces_files():
    """{name: bytes} of the folder."""
    agent = "Wushu"
    events = {
        "Step": (lambda s, k: step_of(s, k), .30, 9000., .8), "Jump": (lambda s, k: step_of(s, k, .6), .26, 9000., .7),
        "Land": (lambda s, k: step_of(s, k, 1.7), .5, 9000., .95), "HitFirst": (hit_of, .5, 5000., .8), "HitLast": (lambda s, k: hit_of(s, k + 50), .45, 5000., .8),
        "HitNext": (lambda s, k: hit_of(s, k + 90), .3, 4500., .7),
    }
    out = {name + ".sounds": event_file(name, make, gain, reach, peak) for name, (make, gain, reach, peak) in events.items()}
    for name in ("Step", "Jump", "Land"):  # those of the others are heard more, because they tell where they are
        make, gain, reach, peak = events[name]
        out[name + ".enemy.sounds"] = event_file(name + "Enemy", make, min(1., gain * 2.1), reach, peak)
    list_ = ["TRV3", "pace\t.31", "landing\t105"]
    list_ += [f"agent\t{agent}\t{moment}\t{event}" for moment, event in (("run", "Step"), ("jump", "Jump"), ("land", "Land"))]
    list_ += [f"impact\t{k}\thit\t{event}" for k, event in ((0, "HitFirst"), (3, "HitFirst"), (4, "HitNext"), (5, "HitLast"), (6, "HitNext"))]
    line = lambda v: " ".join(f"{x:g}" for x in v)
    wall = [0, .35, .7, 1., 1.25, 1.5, 1.7, 1.9, 2.]  # for each 75 cm more of way
    list_.append("path\t" + line(wall))
    dull = [min(52, 1.5 * k) for k in range(41)]  # of the air
    list_.append("rule\tall\t" + "\t".join((line(dull), line((20000, 9000, 4200, 2200, 1300)), line((20000, 7000, 5000, 4000, 3200)), line((0, -2, -4, -6, -8)))))
    list_ += [f"muffled\t{n}\t0" for n in ("Step", "Jump", "Land", "shot")]
    out["list.txt"] = ("\n".join(list_) + "\n").encode()
    return out


# ---- the emblem of a kill: a paper lantern that lights up, with one more petal for each
def emblem(n=256):
    """(lantern, petal, ring, flash, head), white with alpha or already coloured."""
    from .hud import Sheet
    lantern = Sheet(n)
    lantern.put(lantern.shape((0., -.80), (.46, -.34), (.46, .34), (0., .80), (-.46, .34), (-.46, -.34)))
    lantern.cut(lantern.shape((0., -.62), (.33, -.27), (.33, .27), (0., .62), (-.33, .27), (-.33, -.27)))
    lantern.put(lantern.line(0., -.62, 0., .62, .05)).put(lantern.line(-.33, -.27, .33, -.27, .05)).put(lantern.line(-.33, .27, .33, .27, .05))
    lantern.put(lantern.disc(0., 0., .15))
    petal = Sheet(n)
    petal.put(np.maximum(petal.disc(-.52, 0., .74), petal.disc(.52, 0., .74)))
    petal.cut(petal.line(0., -.42, 0., .42, .035))
    ring = Sheet(n)
    ring.put(ring.ring(0., 0., .90, .05)).put(ring.ring(0., 0., .78, .018), .7)
    flash = Sheet(n)
    r = np.hypot(flash.x, flash.y)
    flash.a = clamp(1 - r) ** 2.2
    head = Sheet(n)
    head.put(head.ring(0., 0., .62, .07))
    for k in range(4):
        x, y = math.cos(k * math.pi / 2), math.sin(k * math.pi / 2)
        head.put(head.line(x * .42, y * .42, x * .95, y * .95, .07))
    head.put(head.disc(0., 0., .13))
    return lantern, petal, ring, flash, head


def banner_files():
    names = ("Lantern", "Petal", "Ring", "Flash", "Head")
    out = {}
    for name, sheet in zip(names, emblem()):
        form, w, h, mips = sheet.done()
        o = Out(b"TRT1")
        o.i(form, 1, w, h, len(mips))
        for mip in mips:
            o.i(len(mip))
            o += mip
        out[f"tex/Original_{name}.tex"] = bytes(o)
    gold, warm, red = (1., .70, .28), (1., .93, .76), (1., .22, .14)

    def sheet(o, tex, keys, turn=0.):
        """keys: (time, size, alpha, colour, x, y, degrees)"""
        o.i(tex, -1, -1).f(0., 0.).i(0, len(keys))
        for t, size, alpha, colour, x, y, g in keys:
            a = math.radians(g + turn)
            ux, uy, vx, vy = size * math.cos(a), size * math.sin(a), -size * math.sin(a), size * math.cos(a)
            o.f(t, ux, uy, vx, vy, x - (ux + vx) / 2, y - (uy + vy) / 2, *colour, alpha, 0., 1., 1., 0., 0., 1.)

    o = Out(b"TRV1")
    o.i(len(names))
    for n in names:
        o.text("Original_" + n)
    o.i(12)
    for view in range(12):
        count, head = view % 6 + 1, view >= 6
        lasts = 2.1
        o.f(lasts)
        petals = min(5, count)
        o.i(3 + petals + (1 if head else 0))
        tone = red if head else gold
        still = lambda s, a, col, x=0., y=0., g=0.: [(.05, s * .2, 0., col, x * .3, y * .3, g - 30), (.16, s * 1.12, a, col, x * 1.1, y * 1.1, g), (.26, s, a, col, x, y, g),
                                                   (1.65, s, a, col, x, y, g), (lasts, s * .92, 0., col, x, y, g)]
        sheet(o, 3, [(0., 60., 0., tone, 0., 0., 0.), (.08, 330., .75, tone, 0., 0., 0.), (.45, 260., .22, tone, 0., 0., 0.), (1.6, 250., .18, tone, 0., 0., 0.), (lasts, 200., 0., tone, 0., 0., 0.)])
        sheet(o, 2, [(.02, 60., 0., warm, 0., 0., 0.), (.20, 168., .95, warm, 0., 0., 20.), (1.65, 160., .8, tone, 0., 0., 50.), (lasts, 190., 0., tone, 0., 0., 60.)])
        for k in range(petals):
            g = 360 * k / max(petals, 1)
            a = math.radians(g - 90)
            sheet(o, 1, still(58., 1., tone, math.cos(a) * 88, math.sin(a) * 88, g))
        sheet(o, 0, still(118., 1., warm))
        if head:
            sheet(o, 4, [(.10, 300., 0., red, 0., 0., 45.), (.22, 190., 1., red, 0., 0., 0.), (.6, 178., .0, red, 0., 0., 0.)])
    o.i(*([-1] * 8), 0)  # no sounds: the guns have those of their kills
    out["KillBannerData_Base.banner"] = bytes(o)
    out["list.txt"] = b"\tone\tKillBannerData_Base\n"
    return out
