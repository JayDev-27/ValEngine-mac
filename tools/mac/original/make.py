"""Makes the original content of the Mac build, so the game can be played without the files of VALORANT.

Usage: python3 -m original <data folder> [what...]   (from tools/mac; what: weapons, or the names of weapons)
"""
import concurrent.futures
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.append(os.path.join(ROOT, "build", "tools", "python"))  # numpy, when it is not installed

from . import bot, drills, guns, heights, hud, maps, powers, rig, skins, world  # noqa: E402

MAPS = ("Saltlantern", "Sunquarry", "Sky")


def save(file, data):
    """Whole or not at all, and never over a file that came from somewhere else."""
    os.makedirs(os.path.dirname(file), exist_ok=True)
    part = file + ".part"
    with open(part, "wb") as f:
        f.write(data)
    os.replace(part, file)
    return f"{os.path.basename(file)}: {len(data) / 1e6:.1f} MB"


def weapon(data, name, stats, seed):
    return save(os.path.join(data, name + ".weapon"), guns.weapon_file(name, stats, seed))


def skin(data, name, which, stats, seed):
    return save(os.path.join(data, "skins", f"{name}_{which}.weapon"), skins.skin_file(name, which, stats, seed))


def arena(data, name):
    return save(os.path.join(data, name + ".map"), heights.sky_file() if name == "Sky" else maps.map_file(name))


def pictures(data, name):
    return save(os.path.join(data, "icons", name + ".icons"), hud.icons_file(name))


def interface(data):
    return save(os.path.join(data, "Game.hud"), hud.hud_file(hud.views_in(os.path.join(data, "views"))))


def enemy(data):
    return save(os.path.join(data, "Bot.bot"), bot.bot_file())


def impacts(data):
    return save(os.path.join(data, "Impacts.fx"), world.impacts_file())


def power(data, name):
    """abilities, spike or hands"""
    if name == "hands":
        save(os.path.join(data, "hands", "Wushu.hands"), rig.hands_file())
        return save(os.path.join(data, "hands", "list.txt"), b"Jett\tWushu\n")
    file, make = {"abilities": ("Jett.abilities", powers.ability_file), "spike": ("Spike.spike", powers.spike_file)}[name]
    return save(os.path.join(data, file), make())


def folder(data, name):
    """surfaces or banners"""
    made = {"surfaces": world.surfaces_files, "banners": world.banner_files}[name]()
    for file, content in sorted(made.items(), key=lambda p: p[0] == "list.txt"):  # the list last: it says that the others are there
        save(os.path.join(data, name, file), content)
    return f"{name}: {len(made)} files, {sum(map(len, made.values())) / 1e6:.1f} MB"


def main():
    data, what = sys.argv[1], sys.argv[2:]
    stats = guns.read_stats(os.path.join(ROOT, "tests", "weapon_stats.txt"))
    with open(os.path.join(ROOT, "tests", "weapon_stats.txt"), "rb") as f:
        save(os.path.join(data, "WeaponStats.txt"), b"TRN1\n" + f.read())
    save(os.path.join(data, "Original.txt"), b"Made by tools/mac/original. While this file is here, nothing is read from VALORANT.\n")
    for name, content in drills.files().items():
        save(os.path.join(data, "..", "drills", name), content)
    save(os.path.join(data, "icons", "Wallpapers.icons"), hud.packed([]))
    stats["Knife"] = guns.KNIFE
    jobs = []
    with concurrent.futures.ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        for seed, name in enumerate([*guns.GUNS, "Knife"], 1):
            if not what or "weapons" in what or name in what:
                jobs.append(pool.submit(weapon, data, name, stats[name], seed))
            if not what or "skins" in what or name in what:
                save(os.path.join(data, name + ".skins"), skins.skins_list(name).encode())
                jobs += [pool.submit(skin, data, name, which, stats[name], seed) for which in skins.COLLECTIONS]
            if not what or "icons" in what or name in what:
                jobs.append(pool.submit(pictures, data, name))
        if not what or "hud" in what:
            jobs.append(pool.submit(interface, data))
        if not what or "impacts" in what:
            jobs.append(pool.submit(impacts, data))
        jobs += [pool.submit(folder, data, name) for name in ("surfaces", "banners") if not what or name in what]
        jobs += [pool.submit(power, data, name) for name in ("hands", "abilities", "spike") if not what or name in what]
        for name in MAPS:
            if not what or "maps" in what or name in what:
                jobs.append(pool.submit(arena, data, name))
        if not what or "bot" in what:
            jobs.append(pool.submit(enemy, data))
        for j in jobs:
            print(j.result(), flush=True)

