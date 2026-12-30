#!/usr/bin/env python3
"""Turns a copy of DashHub's Android app into "SideHub": name, icon and opening animation.

  python3 rebrand.py <DashHub source>/apps/android <new folder>

It gets its own application id, so it installs next to DashHub Companion instead of replacing it. The code stays
© Alexis Thierry-Bellefond, MIT, and every link to the original project is kept.
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(HERE, "..", "app", "icon-512.png")
# x, y, width, height, corner, colours: the same drawing as app/logo.svg, on a 320 grid
KEYS = [(54, 56, 98, 98, 27, "#a3a7b1", "#858994"), (54, 166, 98, 98, 27, "#a3a7b1", "#858994"), (166, 56, 100, 208, 30, "#27c79c", "#0f9d79")]
PLATE = (8, 8, 304, 304, 68, "#30343b", "#22252b")
NAME = re.compile(r"DashHub(?: Companion)?(?!\w)", re.ASCII)
# These speak of the original project: messages sent to its team and its replies
CREDIT = ("suggestion_", "feedback_", "discord", "reddit")
HEAD = '<?xml version="1.0" encoding="utf-8"?>\n<vector xmlns:android="http://schemas.android.com/apk/res/android" xmlns:aapt="http://schemas.android.com/aapt"\n    android:width="{0}dp" android:height="{0}dp" android:viewportWidth="{1}" android:viewportHeight="{1}">\n'


def shape(box, scale, dx, dy, plain=False):
    x, y, w, h, r = (v * scale for v in box[:5])
    x, y, f = x + dx, y + dy, lambda v: f"{v:.3f}".rstrip("0").rstrip(".")
    arc = lambda ex, ey: f"A{f(r)},{f(r)} 0 0 1 {f(ex)},{f(ey)} "
    d = (f"M{f(x + r)},{f(y)} H{f(x + w - r)} " + arc(x + w, y + r) + f"V{f(y + h - r)} " + arc(x + w - r, y + h)
         + f"H{f(x + r)} " + arc(x, y + h - r) + f"V{f(y + r)} " + arc(x + r, y) + "Z")
    if plain:
        return f'  <path android:pathData="{d}" android:fillColor="#FFFFFFFF"/>\n'
    return (f'  <path android:pathData="{d}">\n    <aapt:attr name="android:fillColor">\n      <gradient android:type="linear" '
            f'android:startX="{f(x)}" android:startY="{f(y)}" android:endX="{f(x + w * .15)}" android:endY="{f(y + h)}" '
            f'android:startColor="{box[5]}" android:endColor="{box[6]}"/>\n    </aapt:attr>\n  </path>\n')


def vector(size, view, scale, plate=True, plain=False, tiles=False):
    move = view / 2 - 160 * scale
    out = HEAD.format(size, view) + (shape(PLATE, scale, move, move) if plate else "")
    for i, key in enumerate(KEYS):
        drawn = shape(key, scale, move, move, plain)
        if tiles:
            cx, cy = ((key[a] + key[a + 2] / 2) * scale + move for a in (0, 1))
            drawn = f'  <group android:name="tile{i}" android:pivotX="{cx:.3f}" android:pivotY="{cy:.3f}">\n{drawn}  </group>\n'
        out += drawn
    return out + "</vector>\n"


def edit(path, change):
    with open(path, encoding="utf-8") as f:
        before = f.read()
    after = change(before)
    assert after != before, "nothing to change in " + path
    write(path, after)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(source, target):
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("build", ".gradle", ".DS_Store"))
    main_dir = os.path.join(target, "app", "src", "main")
    res = os.path.join(main_dir, "res")

    edit(os.path.join(target, "app", "build.gradle.kts"), lambda s: s.replace('applicationId = "com.dashhub.companion"', 'applicationId = "com.sidehub.companion"'))
    edit(os.path.join(main_dir, "java/com/dashhub/companion/BluetoothKeyboard.kt"), lambda s: s.replace('"DashHub"', '"SideHub"'))
    string = re.compile(r'(<string name="([^"]+)"[^>]*>)(.*?)(</string>)', re.S)
    for folder in os.listdir(res):
        path = os.path.join(res, folder, "strings.xml")
        if os.path.exists(path):
            edit(path, lambda s: string.sub(lambda m: m[0] if m[2].startswith(CREDIT) else m[1] + NAME.sub("SideHub", m[3]) + m[4], s))

    for folder in os.listdir(res):
        for name in ("logo.png", "splash_logo.png"):
            path = os.path.join(res, folder, name)
            if os.path.exists(path):
                os.remove(path)
        path = os.path.join(res, folder, "ic_launcher.png")
        if os.path.exists(path):
            size = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}[folder.split("-")[1]]
            subprocess.run(["sips", "-z", str(size), str(size), ICON, "--out", path], check=True, capture_output=True)
    shutil.rmtree(os.path.join(res, "drawable-anydpi-v24"))
    write(os.path.join(res, "drawable/logo.xml"), vector(48, 320, 1))
    write(os.path.join(res, "drawable/splash_logo.xml"), vector(288, 288, 150 / 304, tiles=True))
    write(os.path.join(res, "drawable/ic_launcher_foreground.xml"), vector(108, 108, 50 / 212, plate=False))
    write(os.path.join(res, "drawable/ic_launcher_monochrome.xml"), vector(108, 108, 50 / 212, plate=False, plain=True))
    edit(os.path.join(res, "drawable/ic_launcher_background.xml"), lambda s: s.replace("#FF3b3f46", "#FF30343b").replace("#FF292c33", "#FF22252b"))
    edit(os.path.join(res, "drawable-v24/splash_logo_animated.xml"), lambda s: re.sub(r'\s*<target android:name="tile3">.*?</target>', "", s, flags=re.S))
    print("Ready:", target)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
