#!/usr/bin/env python3
"""Downloads the few VALORANT pictures that the original content of the Mac build can show: guns, faces, shields and abilities.

They come from github.com/noxelisdev/Valorant_DDragon, a copy of the Data Dragon that Riot Games distributes. They belong to
Riot Games: they stay in build/pictures, which git ignores, and never go into the repository or into an application that is shared.

Usage: download_pictures.py <folder>
"""
import concurrent.futures
import json
import os
import struct
import subprocess
import sys
import urllib.request

SOURCE = "https://raw.githubusercontent.com/noxelisdev/Valorant_DDragon/master/"
GUNS = ["Classic", "Shorty", "Frenzy", "Ghost", "Bandit", "Sheriff", "Stinger", "Spectre", "Bucky", "Judge", "Bulldog", "Guardian",
        "Phantom", "Vandal", "Warden", "Marshal", "Outlaw", "Operator", "Ares", "Odin"]
# two guns are called Classic: this is the one that is bought
FIXED = {"Classic": "29A0CFAB-485B-F5D5-779A-B59F85E204A8", "Knife": "2F59173C-4BED-B6C3-2191-DEA9B58BE9C7"}
SPIKE = "0AFB2636-4093-C63B-4EF1-1E97966E2A3E"
JETT = "ADD6443A-41BD-E414-F6AD-E58D267F4E95"
RANGE = "EE613EE9-28B7-4BEB-9666-08DB13BB2244"
MOST = 20 << 20  # of one picture


def fetch(path):
    with urllib.request.urlopen(SOURCE + path, timeout=60) as answer:
        data = answer.read(MOST + 1)
    if len(data) > MOST:
        raise ValueError("larger than expected")
    return data


def wanted():
    """What the game calls each picture, where it is, and the longest side that is worth keeping."""
    catalog = json.loads(fetch("PublicContentCatalog.json"))
    ids = {w["name"]["defaultText"]: w["id"] for w in catalog["weapons"]}
    ids.update(FIXED)
    for gun in GUNS + ["Knife"]:
        yield "gun:" + gun, f"Weapons/{ids[gun]}.png", 512
        yield "kill:" + gun, f"Weapons/{ids[gun]}_killstream.png", 256
    yield "spike", f"Weapons/{SPIKE}.png", 128
    yield "mode:Skins", f"Maps/{RANGE}_splash.png", 1280
    for person in catalog["characters"]:
        name = "".join(c for c in person["name"]["defaultText"] if c.isalnum())
        yield "face:" + name, f"Characters/{person['id']}_small.png", 256
    for index, slot in enumerate(("Grenade", "Ability1", "Ability2", "Ultimate")):
        yield f"ability:Wushu:{index}", f"Abilities/{JETT}_{slot}.png", 128
    for armor in catalog["armors"]:
        if armor["name"]["defaultText"] == "Light Armor":
            yield "armor", f"Armors/{armor['id']}.png", 128


def save(folder, name, path, longest):
    file = os.path.join(folder, name.replace(":", "_") + ".png")
    if os.path.exists(file):
        return
    data = fetch(path)
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", data[16:24])
    part = file + ".part.png"
    with open(part, "wb") as f:
        f.write(data)
    if max(w, h) > longest:
        subprocess.run(["/usr/bin/sips", "-Z", str(longest), part], check=True, stdout=subprocess.DEVNULL)
    os.replace(part, file)


def main():
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        jobs = {pool.submit(save, folder, *w): w for w in wanted()}
        for job in concurrent.futures.as_completed(jobs):
            if job.exception():
                failed += 1
                print(f"{jobs[job][0]}: {job.exception()}", file=sys.stderr)
    print(f"{len(jobs) - failed} pictures in {folder}" + (f", {failed} missing" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
