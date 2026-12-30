#!/usr/bin/env python3
"""SideHub installer. Everything it does stays on this Mac.

  python3 sidehub.py app         build SideHub.app: your DashHub with the SideHub name and icon
  python3 sidehub.py install     copy the extension into DashHub (run it again to update)
  python3 sidehub.py theme       apply the SideHub theme
  python3 sidehub.py layout      add the three SideHub pages, keeping the ones you have
  python3 sidehub.py uninstall   remove the extension
"""
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request

import rebrand

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("DASHHUB_DATA") or os.path.expanduser("~/Library/Application Support/com.dashhub.desktop")
EXTENSION = os.path.join(DATA, "extensions", "alerta")


def read(*path):
    with open(os.path.join(HERE, *path), "rb") as f:
        return f.read()


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def request(method, path, body, kind="application/json"):
    base = f"http://127.0.0.1:{load('settings.json')['port']}"
    req = urllib.request.Request(base + path, method=method, data=body, headers={"Origin": base, "Content-Type": kind})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"DashHub refused the change ({e.code}): {e.read().decode('utf-8', 'replace')[:300]}")
    except urllib.error.URLError:
        sys.exit("SideHub is not running. Open it and try again.")


def current_deck():
    """The deck as it is right now, after saving a copy next to it."""
    base, n = os.path.join(DATA, time.strftime("deck.before-sidehub-%Y%m%d-%H%M%S")), 1
    while os.path.exists(f"{base}-{n}.json"):
        n += 1
    copy = f"{base}-{n}.json"
    shutil.copy2(os.path.join(DATA, "deck.json"), copy)
    print("Backup:", copy)
    deck = load("deck.json")
    deck.pop("rev", None)
    return deck


def save(deck):
    request("PUT", "/api/admin/deck", json.dumps(deck).encode())


def install():
    new = EXTENSION + ".new"
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "extension", "alerta"), new, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
    shutil.rmtree(EXTENSION, ignore_errors=True)
    os.rename(new, EXTENSION)
    print("Extension installed. Open SideHub (quit it first if it is running), then run: python3 sidehub.py theme && python3 sidehub.py layout")


def theme():
    background = request("POST", "/api/admin/photo", read("theme", "background.webp"), "image/webp")["name"]
    font = request("POST", "/api/admin/fonts", read("theme", "inter-latin.woff2"), "font/woff2")["name"]
    look = dict(json.loads(read("theme", "theme.json")), fontFile=font, fontName="Inter", css=read("theme", "theme.css").decode())
    deck = current_deck()
    before = deck.get("theme") or {}
    deck["themes"] = [t for t in deck.get("themes") or [] if t.get("id") != look["id"]] + [look]
    new = {k: v for k, v in before.items() if k not in ("look", "css", "image", "dim", "auto", "previous", "mode", "from", "to")}
    if (before.get("look") or {}).get("id") != look["id"]:
        new["previous"] = {k: before[k] for k in ("look", "accent", "css") if k in before}
    elif "previous" in before:
        new["previous"] = before["previous"]
    deck["theme"] = dict(new, look=look, accent=look["accent"], css=look["css"], image=background, dim=0)
    save(deck)
    print("Theme applied.")


def layout():
    pages = json.loads(read("layout", "pages.json"))
    # The music tile needs DashHub's own "Now playing" extension, which comes switched off,
    # and its option to read every app, browsers included
    request("PUT", "/api/admin/plugin/media", b'{"enabled": true, "config": {"mediaremote": true}}')
    have = {p["id"] for p in load("deck.json").get("pages") or []}
    new = [p for p in pages if p["id"] not in have]
    if not new:
        return print("The SideHub pages are already there. Nothing changed.")
    deck = current_deck()
    deck["pages"] = new + (deck.get("pages") or [])
    save(deck)
    print("Pages added:", ", ".join(p["name"] for p in new))


def uninstall():
    if os.path.isdir(EXTENSION):
        shutil.rmtree(EXTENSION)
    print("Extension removed. Restart SideHub, then delete the SideHub pages in the editor.")


if __name__ == "__main__":
    commands = {"app": rebrand.main, "install": install, "theme": theme, "layout": layout, "uninstall": uninstall}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    if sys.platform != "darwin":
        sys.exit("SideHub only works on macOS.")
    if not os.path.isdir(DATA):
        sys.exit("DashHub was not found on this Mac. Install and open it once first: https://github.com/alexistb2904/DashHub")
    commands[sys.argv[1]]()
