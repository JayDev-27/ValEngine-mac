"""Drills for the two maps (drills/*.drill): clearing and holding each site, with and without the spike. As drill_plan.cpp reads them."""
import math
import random
from collections import deque

from . import maps
from .powers import SITES

PLANS = {"Saltlantern": maps.SALTLANTERN["plan"], "Sunquarry": maps.SUNQUARRY["plan"]}


class Streets:
    """The cells of a map where one can stand, and the ways between them on the same level."""

    def __init__(self, town):
        self.plan = PLANS[town]
        self.w, self.h = len(self.plan[0]), len(self.plan)

    def level(self, p):
        x, y = p
        v = self.plan[y][x] if 0 <= x < self.w and 0 <= y < self.h else "#"
        return int(v) if v.isdigit() else None

    def at(self, p, dx=0., dy=0.):
        return ((p[0] + .5 + dx - self.w / 2) * maps.CELL, (p[1] + .5 + dy - self.h / 2) * maps.CELL, self.level(p) * maps.RISE + 1.)

    def ways(self, start):
        """{cell: the one before it} for all that is reached on foot"""
        came, line = {start: None}, deque([start])
        while line:
            x, y = p = line.popleft()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q not in came and self.level(q) == self.level(start):
                    came[q] = p
                    line.append(q)
        return came

    def path(self, came, goal):
        """From goal to where ways() began, only its corners."""
        cells = [goal]
        while came[cells[-1]] is not None:
            cells.append(came[cells[-1]])
        return [p for k, p in enumerate(cells) if k in (0, len(cells) - 1) or (cells[k + 1][0] - p[0], cells[k + 1][1] - p[1]) != (p[0] - cells[k - 1][0], p[1] - cells[k - 1][1])]


def look(a, b): return math.atan2(b[1] - a[1], b[0] - a[0])


KINDS = {  # title, the bots come, there is a spike, and how far from its middle the player starts
    "clear": ("Clear the site", False, False, 9), "hold": ("Hold the site", True, False, 1),
    "after": ("After the plant", False, True, 2), "defuse": ("Defuse under fire", True, True, 4),
}


def drill(town, site, low, high, kind, seed):
    """With a spike in an attack it is the bots who come to put it out; in a defense, the player."""
    title, defense, spiked, distance = KINDS[kind]
    r, s = random.Random(seed), Streets(town)
    middle = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2)
    inside = [(x, y) for x in range(low[0], high[0] + 1) for y in range(low[1], high[1] + 1) if s.level((x, y)) == 0]
    spike = min(inside, key=lambda p: math.dist(p, middle))
    came = s.ways(spike)
    far = lambda p: abs(p[0] - spike[0]) + abs(p[1] - spike[1])
    away = sorted((p for p in came if far(p) >= 7), key=lambda p: (far(p), p))
    start = min((p for p in came if p != spike), key=lambda p: (abs(far(p) - distance), p))
    at, goal = s.at(start), s.at(spike)
    number = lambda v: " ".join(f"{x:.3f}" for x in v)
    out = ["drill 1", "title " + title, "map " + town, "site " + site, "seconds 90", "fill 60 90"]
    if defense:
        out.append("defense 3 1.500")
    out.append(f"start {number(at)} {look(at, goal if kind in ('clear', 'defuse') else s.at(away[len(away) // 2])):.3f}")
    if spiked:
        out += [f"spike {number(goal)} 0.600 45.000", "enemies 6"]
    guns = (13, 13, 12, 7, 10, 2)
    if defense:
        for p in r.sample(away, min(10, len(away))):
            path = s.path(came, p)
            a = s.at(path[0])
            out.append(f"spot {number(a)} {look(a, s.at(path[1])):.3f} {r.choice(guns)} 0 0")
            out += ["path " + number(s.at(q, r.uniform(-.15, .15), r.uniform(-.15, .15))) for q in path[1:]]
    else:
        near = [p for p in came if p != start and (1 <= far(p) <= 5 if kind == "clear" else 4 <= far(p) <= 8)]
        for p in r.sample(near, min(12, len(near))):
            a = s.at(p, r.uniform(-.25, .25), r.uniform(-.25, .25))
            out.append(f"spot {number(a)} {look(a, at):.3f} {r.choice(guns)} {int(r.random() < .25)} 0")
    return ("\n".join(out) + "\n").encode()


def files():
    """{name: bytes}"""
    return {f"{town}_{site}_{kind}.drill": drill(town, site, low, high, kind, 7 * k + n)
            for k, (town, site, low, high) in enumerate(SITES) for n, kind in enumerate(KINDS)}
