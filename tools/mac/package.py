"""Puts the game and its original content in an application of the Mac.  python3 tools/mac/package.py   (after `make game` and tools/mac/original)

Leaves build/ValEngine.app and, with --zip, build/ValEngine-mac.zip. Nothing read from VALORANT goes in: it stops if it finds any.
"""
import hashlib
import os
import plistlib
import shutil
import struct
import subprocess
import sys
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools", "mac")]
sys.path.append(os.path.join(ROOT, "build", "tools", "python"))

import numpy as np  # noqa: E402

from original import art, world  # noqa: E402

MARK = "Original.txt"


def png(a):
    a = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    h, w, _ = a.shape
    rows = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, w * 4)], 1).tobytes()
    piece = lambda name, d: struct.pack(">I", len(d)) + name + d + struct.pack(">I", zlib.crc32(name + d))
    return b"\x89PNG\r\n\x1a\n" + piece(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + piece(b"IDAT", zlib.compress(rows, 9)) + piece(b"IEND", b"")


def icon(n=1024):
    """A paper lantern lit at dusk, in the rounded square of the Mac."""
    y, x = np.meshgrid(*[(np.arange(n) + .5) / n * 2 - 1] * 2, indexing="ij")
    box = lambda px, py, w, h, r: np.hypot(np.maximum(np.abs(px) - w + r, 0), np.maximum(np.abs(py) - h + r, 0)) + np.minimum(np.maximum(np.abs(px) - w, np.abs(py) - h) + r, 0) - r
    inside = lambda d, soft=.004: art.step(soft, -soft, d)
    c = art.mix(art.rgb((.16, .15, .32)), art.rgb((.80, .36, .28)), art.step(-.9, .9, y)[..., None])
    c = art.paint(c, (1., .62, .28), np.exp(-(x * x + (y - .02) ** 2) * 3.2) * .75)
    wide = .40 * np.sqrt(np.clip(1 - (y / .56) ** 2 * .62, 0, 1))  # the body
    body = inside(np.maximum(np.abs(x) - wide, np.abs(y) - .44))
    round_ = np.clip(x / np.maximum(wide, .01), -1, 1)
    paper = art.mix(art.rgb((.93, .30, .13)), art.rgb((1., .90, .58)), np.exp(-(round_ ** 2 * 1.3 + (y * 1.9) ** 2))[..., None])
    ribs = .5 + .5 * np.cos(np.arcsin(round_) * 9)
    paper = paper * (.80 + .20 * ribs ** .35)[..., None]
    c = art.paint(c, paper, body)
    for at, w in ((-.47, .25), (.47, .25)):
        c = art.paint(c, (.13, .11, .17), inside(box(x, y - at, w, .05, .02)))
        c = art.paint(c, (.95, .72, .36), inside(box(x, y - at + .035 * np.sign(at), w, .008, .004)))
    c = art.paint(c, (.13, .11, .17), inside(np.abs(np.hypot(x, y + .56) - .085) - .018) * (y < -.5))
    for k in (-1, 0, 1):
        c = art.paint(c, (.95, .72, .36), inside(box(x - k * .1, y - .60 - .03 * (k == 0), .010, .085 + .03 * (k == 0), .008)))
    c = art.paint(c, (1., .97, .86), inside(np.abs(np.hypot(x, y) - .15) - .012) + inside(np.maximum(np.abs(x * y) * 40 - .012, np.hypot(x, y) - .235)) * (np.hypot(x, y) > .085))
    shape = inside(box(x, y, .805, .805, .36))
    return np.concatenate([art.clamp(c), shape[..., None]], 2)


def icons(file, folder):
    os.makedirs(folder, exist_ok=True)
    a = icon()
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            k = 1024 // (size * scale)
            b = a.reshape(1024 // k, k, 1024 // k, k, 4)
            alpha = b[..., 3:].mean((1, 3))
            small = np.concatenate([(b[..., :3] * b[..., 3:]).mean((1, 3)) / np.maximum(alpha, 1e-6), alpha], 2)
            with open(os.path.join(folder, f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"), "wb") as f:
                f.write(png(small))
    subprocess.run(["iconutil", "-c", "icns", folder, "-o", file], check=True)


def main():
    made = os.path.join(ROOT, "build", "original")
    data = os.path.join(made, "data")
    with open(os.path.join(data, MARK)) as f:
        first = f.readline()
    assert first.startswith("Made by tools/mac/original"), "this data was not made here"
    with open(os.path.join(ROOT, "VERSION")) as f:
        version = f.read().strip()
    app = os.path.join(ROOT, "build", "ValEngine.app")
    fresh = app + ".new"
    shutil.rmtree(fresh, ignore_errors=True)
    inside = os.path.join(fresh, "Contents")
    resources = os.path.join(inside, "Resources")
    os.makedirs(os.path.join(inside, "MacOS"))
    subprocess.run(["strip", "-x", os.path.join(ROOT, "build", "mac", "app", "ValEngine"), "-o", os.path.join(inside, "MacOS", "ValEngine")], check=True)
    skip = lambda folder, names: [n for n in names if n.endswith((".log", ".part")) or n == "views"]
    subprocess.run(["mkdir", "-p", resources], check=True)
    clone = lambda a, b: subprocess.run(["cp", "-c", a, b], check=True) and b
    shutil.copytree(data, os.path.join(resources, "data"), ignore=skip, copy_function=clone)
    shutil.copytree(os.path.join(made, "drills"), os.path.join(resources, "drills"))
    marks = hashlib.sha256()
    for folder, folders, names in os.walk(resources):
        folders.sort()
        for n in sorted(names):
            if n != MARK:
                f = os.path.join(folder, n)
                marks.update(f"{os.path.relpath(f, resources)} ".encode())
                with open(f, "rb") as g:
                    while part := g.read(1 << 22):
                        marks.update(part)
    with open(os.path.join(resources, "data", MARK), "w") as f:
        f.write(first + marks.hexdigest() + "\n")
    with open(os.path.join(resources, "version.txt"), "w") as f:
        f.write(version + "\n")
    for n in ("LICENSE", "THIRD_PARTY.md"):
        shutil.copy(os.path.join(ROOT, n), resources)
    icons(os.path.join(resources, "ValEngine.icns"), os.path.join(ROOT, "build", "ValEngine.iconset"))
    with open(os.path.join(inside, "Info.plist"), "wb") as f:
        plistlib.dump({
            "CFBundleName": "ValEngine", "CFBundleDisplayName": "ValEngine", "CFBundleIdentifier": "io.github.valengine.mac", "CFBundleExecutable": "ValEngine",
            "CFBundleIconFile": "ValEngine", "CFBundlePackageType": "APPL", "CFBundleShortVersionString": version, "CFBundleVersion": version,
            "LSMinimumSystemVersion": "14.0", "LSApplicationCategoryType": "public.app-category.action-games", "NSHighResolutionCapable": True,
            "NSSupportsAutomaticGraphicsSwitching": False, "GCSupportsGameMode": True, "LSSupportsGameMode": True, "NSPrincipalClass": "NSApplication"}, f)
    subprocess.run(["codesign", "--force", "--sign", "-", fresh], check=True)  # without an account of Apple: signed only for this computer
    subprocess.run(["codesign", "--verify", "--strict", fresh], check=True)
    shutil.rmtree(app, ignore_errors=True)
    os.rename(fresh, app)
    print(app, version)
    if "--zip" in sys.argv:
        out = os.path.join(ROOT, "build", "ValEngine-mac.zip")
        subprocess.run(["ditto", "-c", "-k", "--keepParent", app, out], check=True)
        print(out, f"{os.path.getsize(out) / 1e6:.0f} MB")


main()
