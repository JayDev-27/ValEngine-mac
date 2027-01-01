"""The pictures of the maps for the menu and for the screen while one opens, taken by the game itself. Then: python3 -m original <data> hud

Usage: python3 views.py <data folder>   (from tools/mac, with the game built by `make game`)
"""
import os
import shutil
import subprocess
import sys
import tempfile

GAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build", "mac", "app", "ValEngine")
VIEWS = {  # file: map, and from where (x y z yaw tilt)
    "mode_Saltlantern": ("Saltlantern", "-2600 -200 170 5 4"),
    "loading_Saltlantern": ("Saltlantern", "-1500 -300 520 8 -8"),
    "mode_Sunquarry": ("Sunquarry", "1400 -200 170 170 5"),
    "loading_Sunquarry": ("Sunquarry", "-3000 2000 1100 -35 -18"),
    "mode_Skins": ("Skins", "300 0 260 -6 2"),
    "loading_Skins": ("Skins", "300 0 420 12 3"),
}


def main():
    data = os.path.abspath(sys.argv[1])
    os.makedirs(os.path.join(data, "views"), exist_ok=True)
    for name, (place, eye) in VIEWS.items():
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "VAL_ONLY_VIEW": "1", "VAL_EYE": eye, "VAL_TIME": "1.5", "VAL_RESOLUTION": "1920 1080"}
            subprocess.run([GAME, "--test", folder, "60", "0", os.path.join(data, place + ".map")], env=env, check=True, stdout=subprocess.DEVNULL)
            shutil.move(os.path.join(folder, "capture.bmp"), os.path.join(data, "views", name + ".bmp"))
        print(name, flush=True)


main()
