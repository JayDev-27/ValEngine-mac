"""The place behind the main menu and around the skins range (data/Sky.map): islands of stone over a sea of clouds. The game turns it by -45 degrees."""
import math

import numpy as np

from . import art, maps
from . import surfaces as S

SUN = (-.22, .75, .62)  # the game turns it with everything else: in front of whoever looks, to the left
STYLE = dict(sun=SUN, sun_colour=(4.2, 3.3, 2.3), indirect=(1., 1., 1.), exposure=1.2, fog=(0., .0005, 0., 2600., .86, .76, .74, .4),
             sky_light=(.42, .52, .82), horizon_light=(.95, .84, .74), ground_light=(.62, .58, .62), lamp=20., night=0., flags=0)
FAR = 23500.


def mesh(t, material, p, uv):
    """A smooth surface through a grid of points, seen from the side where the rows turn to the left of the columns."""
    p, uv = np.asarray(p, float), np.asarray(uv, float)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    h, w = p.shape[:2]
    middle = p.reshape(-1, 3).mean(0)
    part = t.parts.setdefault((int(middle[0] // 1600), int(middle[1] // 1600), t.index[material]), ([], []))
    first = len(part[0])
    part[0].extend(map(tuple, np.concatenate([p, n, uv], 2).reshape(-1, 8).tolist()))
    for j in range(h - 1):
        for i in range(w - 1):
            k = first + j * w + i
            part[1].extend((k, k + w, k + 1, k + 1, k + w, k + w + 1))


def sea(t, size=4096):
    """One picture for all of it, with its light and its haze, over waves of the same shape."""
    f = lambda n, seed, o: np.asarray(art.clouds(size, n, seed, o))
    big, small = f(9, 3, 6), f(34, 5, 6)
    high = .62 * (1 - np.abs(2 * big - 1)) ** 1.5 + .38 * (1 - np.abs(2 * small - 1)) ** 1.3 * (.4 + big)
    gy, gx = np.gradient(high * size / 70)
    s = np.array(SUN) / np.linalg.norm(SUN)
    light = (-gx * s[0] - gy * s[1] + s[2]) / np.sqrt(gx * gx + gy * gy + 1)
    light = art.clamp(light * .75 + .25) * (.55 + .6 * high)
    x = ((np.arange(size) + .5) / size - .5) * 2 * FAR
    far = np.hypot(x[None], x[:, None]) / FAR
    c = art.mix(art.rgb((.50, .55, .74)), art.rgb((1., .93, .84)), art.step(.1, .95, light)[..., None])
    c = art.mix(c, art.rgb((.97, .83, .70)), (art.clamp(far) ** 1.6)[..., None])
    t.material("Sea", c, maps.SOLID, glow=True, tint=(1., 1., 1.))
    rings, turns = 70, 160
    r = np.linspace(0, 1, rings) ** 1.5 * FAR * .998
    a = np.linspace(0, 2 * np.pi, turns)
    px, py = np.outer(r, np.cos(a)), np.outer(r, np.sin(a))
    i, j = (np.clip(((q / FAR / 2 + .5) * size).astype(int), 0, size - 1) for q in (px, py))
    z = -1750 + high[j, i] * 900 * (1 - (r[:, None] / FAR) ** 3)
    mesh(t, "Sea", np.stack([px, py, z], -1)[:, ::-1], np.stack([px / FAR / 2 + .5, py / FAR / 2 + .5], -1)[:, ::-1])


def island(t, x, y, z, size, seed, houses):
    """Grass above, a long root of rock below."""
    r = np.random.default_rng(seed)
    turns, rows = 72, 40
    a = np.linspace(0, 2 * np.pi, turns)
    waves = [(q, r.random() * 6.28, r.random() / q ** .7) for q in (2, 3, 5, 7, 11, 17)]
    edge = 1 + .22 * sum(k * np.cos(q * a + o) for q, o, k in waves)
    k = np.linspace(0, 1, rows)[:, None]
    rough = np.asarray(art.clouds(128, 7, seed, 5))
    bumps = rough[(np.arange(rows) * 3)[:, None] % 128, (np.arange(turns) % (turns - 1) * 128 // (turns - 1))[None]] - .5
    ridge = np.asarray(art.clouds(128, 16, seed + 1, 3))[0, (np.arange(turns) % (turns - 1) * 128 // (turns - 1))][None] - .5
    wide = (1 - k) ** .62 * (1 + np.sin(k * 19) * .05) * edge[None] * (1 + bumps * .55 * np.minimum(k * 6, 1) + ridge * .7 * np.minimum(k * 4, 1))
    p = np.stack([x + np.cos(a)[None] * wide * size, y + np.sin(a)[None] * wide * size, z - k ** 1.25 * size * 1.7 + bumps * size * .12 * k], -1)
    uv = np.stack([np.broadcast_to(a[None] / 6.283 * round(size / 110), wide.shape), np.broadcast_to(k * size * 1.7 / 700, wide.shape)], -1)
    mesh(t, "Rock", p[:, ::-1], uv[:, ::-1])
    inside = np.linspace(0, 1, 14)[:, None]
    hill = np.asarray(art.clouds(128, 3, seed + 2, 4))
    top = np.stack([x + np.cos(a)[None] * inside * edge[None] * size, y + np.sin(a)[None] * inside * edge[None] * size,
                    z + (1 - inside ** 4) * size * .10 * (1 + 2 * (hill[(np.arange(14) * 4)[:, None], (np.arange(turns) % (turns - 1))[None]] - .5))], -1)
    mesh(t, "Grass", top[:, ::-1], (top[..., :2] / 420)[:, ::-1])
    ground = z + size * .07
    if houses:
        tower(t, x, y, ground, size * .17, size * 1.05)
        for q in range(houses):
            u = 2 * math.pi * q / houses + .5
            tower(t, x + math.cos(u) * size * .5, y + math.sin(u) * size * .5, ground - size * .03, size * .085, size * (.30 + .18 * r.random()))
    for q in range(int(7 + size / 130)):
        u, d = r.random() * 6.28, size * (.28 + .5 * r.random())
        cypress(t, x + math.cos(u) * d, y + math.sin(u) * d, ground - size * .03, 150 + 170 * r.random(), r)


def tower(t, x, y, z, r, h):
    t.round("Wall", x, y, z - 120, z + h, r, r * .86, 28)
    for k in (.0, .33, .66, .97):
        t.round("Trim", x, y, z + h * k, z + h * k + r * .16, r * 1.08, r * 1.05, 28, "Trim")
    for k in range(6):  # a row of arches of light under the dome
        a = 2 * math.pi * k / 6
        t.round("Lantern", x + math.cos(a) * r * .74, y + math.sin(a) * r * .74, z + h * .76, z + h * .9, r * .17, r * .17, 8, "Lantern")
    a, b = np.linspace(0, 2 * np.pi, 33), np.linspace(0, np.pi / 2, 12)[:, None]
    wide = np.cos(b) ** .8 * (1 + .12 * np.sin(b * 2)) * r
    p = np.stack([x + np.cos(a) * wide, y + np.sin(a) * wide, np.broadcast_to(z + h + r * .1 + np.sin(b) * r * 1.35, (12, 33))], -1)
    mesh(t, "Dome", p[::-1, ::-1], np.stack(np.broadcast_arrays(a[None] / 6.283 * 4, b), -1)[::-1, ::-1])
    t.round("Gold", x, y, z + h + r * 1.4, z + h + r * 2.1, r * .07, r * .01, 10)


def cypress(t, x, y, z, h, r):
    t.round("Bark", x, y, z - 30, z + h * .2, 9, 7, 8)
    a, k = np.linspace(0, 2 * np.pi, 15), np.linspace(0, 1, 12)[:, None]
    wide = np.sin(np.pi * k ** .62) ** .8 * h * .15 * (1 + .25 * (r.random((12, 15)) - .5))
    wide[:, -1] = wide[:, 0]
    p = np.stack([x + np.cos(a) * wide, y + np.sin(a) * wide, np.broadcast_to(z + h * (1.1 - k), (12, 15))], -1)
    mesh(t, "Cypress", p[:, ::-1], np.stack(np.broadcast_arrays(a[None] / 3.14, k * h / 150), -1)[:, ::-1])


def build():
    t = maps.Town(77, STYLE)
    t.material("Rock", S.stone(1024, (.60, .53, .47), 4, 700., 7, 5, .25))
    t.material("Grass", S.earth(1024, (.36, .33, .17), 9, (.26, .40, .12)))
    t.material("Wall", S.plaster(1024, (.86, .78, .66), (.60, .46, .36), 5, .4))
    t.material("Trim", S.stone(512, (.84, .78, .68), 6, 260., 2, 2, .5, .3))
    t.material("Dome", S.mosaic(1024, [(.07, .30, .40), (.10, .43, .47), (.80, .76, .66), (.74, .50, .18)], 17))
    t.material("Gold", S.metal(256, (.85, .62, .30), 16, 60., 1, 0., False, True, .24))
    t.material("Bark", S.bark(256, (.33, .26, .20), 13))
    t.material("Cypress", S.earth(512, (.12, .17, .07), 21, (.10, .24, .08)))
    t.material("Lantern", glow=True, tint=(1.45, .86, .36))
    dome = art.sky(4096, 1024, (.16, .36, .72), (.97, .83, .70), (1., .88, .62), SUN, (1., .95, .88), (.66, .66, .82), 12, .34)
    t.material("Sky", dome, maps.SKY, lit=False)
    sea(t)
    at = lambda angle, far: (math.cos(math.radians(45 + angle)) * far, math.sin(math.radians(45 + angle)) * far)
    for angle, far, z, size, seed, houses in ((-14, 9200, 500, 1700, 1, 5), (17, 6800, 150, 950, 2, 3), (36, 11500, 1300, 1500, 3, 4), (-40, 7600, -100, 1000, 4, 2),
                                              (4, 16500, 2300, 2100, 5, 5), (-27, 15000, 2600, 1300, 6, 0), (62, 8200, 500, 1100, 7, 3), (-66, 10500, 900, 1600, 8, 4),
                                              (100, 9500, 300, 1300, 9, 4), (140, 12500, 1500, 1800, 10, 5), (-110, 9800, 700, 1400, 11, 3), (-155, 8600, 0, 1200, 12, 4),
                                              (8, 4700, -420, 330, 13, 0), (-24, 5200, -350, 420, 14, 1), (27, 4300, 420, 240, 15, 0)):
        island(t, *at(angle, far), z, size, seed, houses)
    size, n, m = 24000., 48, 12
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        for q in range(m):
            e0, e1 = (math.pi / 2 - s / m * (math.pi / 2 + .12) for s in (q + 1, q))
            p = lambda u, v: (size * math.cos(v) * math.cos(u), size * math.cos(v) * math.sin(u), size * math.sin(v))
            t.quad("Sky", p(b, e0), p(a, e0), p(a, e1), p(b, e1), [((k + 1) / n, (q + 1) / m), (k / n, (q + 1) / m), (k / n, q / m), ((k + 1) / n, q / m)], fine=1e9)
    t.boxes.append((-50, -50, -60, 50, 50, -40))  # the shade is worked out around something
    return t


def sky_file(): return build().write(STYLE, [(0., 0., 2., 0.)])
