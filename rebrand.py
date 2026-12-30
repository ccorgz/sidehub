"""Builds SideHub.app from the DashHub installed on this Mac.

DashHub is © Alexis Thierry-Bellefond, MIT. This only changes the name and the icon the person sees: the copyright notice,
the links to the project, its Discord and the name of its Android app stay as they are.
"""
import glob
import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
OLD_ID, NEW_ID = "com.dashhub.desktop", "com.sidehub.desktop"
GRAY, GREEN = ("#a3a7b1", "#858994"), ("#27c79c", "#0f9d79")

# Not a link, a file name or code (window.DashHub), and not the Android app, which keeps its own name
NAME = re.compile(r"(?:(?<=\\n)|(?<![\w./@-]))DashHub(?!\w| Companion|\.app)", re.ASCII)
# Texts about the original project itself: stars, its Discord and its authors
CREDIT = re.compile(r'"(?:updates\.star_|settings\.(?:open_)?discord|settings\.about_suggest)[\w.]*"\s*:\s*(?:`(?:\\.|[^`\\])*`|"(?:\\.|[^"\\])*")')


def words(text):
    out, at = [], 0
    for m in CREDIT.finditer(text):
        out += [NAME.sub("SideHub", text[at:m.start()]), m.group()]
        at = m.end()
    return "".join(out) + NAME.sub("SideHub", text[at:])


def art(name):
    with open(os.path.join(HERE, "app", name), "rb") as f:
        return f.read()


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def logo_code(js):
    """The logo is drawn by the page: two gray keys and one tall green one, instead of four."""
    keys = re.compile(r"\[\{x:52,y:55,fill:`r`\},\{x:166,y:55,fill:`s`\},\{x:166,y:169,fill:`c`\},\{x:52,y:169,fill:`s`\}\]")
    if not keys.search(js):
        return js, False
    js = keys.sub("[{x:54,y:56,w:98,h:98,fill:`s`},{x:54,y:166,w:98,h:98,fill:`s`},{x:166,y:56,w:100,h:208,fill:`c`}]", js)
    js, sizes = re.subn(r"x:(\w+)\.x,y:\1\.y,width:\w+,height:\w+,rx:`26`", r"x:\1.x,y:\1.y,width:\1.w,height:\1.h,rx:`28`", js)
    js = re.sub(r"(\w+)\.x-(\w+)\.x-\w+/2", r"\1.x-\2.x-\2.w/2", js)
    js = re.sub(r"(\w+)\.y-(\w+)\.y-\w+/2", r"\1.y-\2.y-\2.h/2", js)
    for old, new in (("#90939f", GRAY[0]), ("#818592", GRAY[1]), ("#f64f4d", GREEN[0]), ("#ee4947", GREEN[1])):
        js = js.replace(old, new)
    return js, sizes == 1


def pages(server):
    web = os.path.join(server, "web", "dist")
    icon = "data:image/svg+xml," + urllib.parse.quote(art("logo.svg").decode(), safe="=:/ ").replace(" ", "%20")
    drawn = False
    for path in glob.glob(web + "/*.html") + [web + "/sw.js"] + glob.glob(web + "/assets/*.js") + glob.glob(web + "/assets/*.css"):
        with open(path, encoding="utf-8") as f:
            before = f.read()
        text = words(before)
        if path.endswith(".html"):
            text = re.sub(r'data:image/svg\+xml,[^"]+', lambda _: icon, text)
        elif path.endswith(".css"):
            text = text.replace("#d12939", GREEN[1])
        else:
            text, ok = logo_code(text)
            drawn = drawn or ok
        if text != before:
            write(path, text.encode())
    for name in ("icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png"):
        write(os.path.join(web, "app-icons", name), art(name))
    for path in glob.glob(server + "/**/locales/*.json", recursive=True):
        with open(path, encoding="utf-8") as f:
            before = f.read()
        if words(before) != before:
            write(path, words(before).encode())
    return drawn


def binary(path, tray):
    """Same-size edits: the window title, the menu bar menu and its icon."""
    with open(path, "rb") as f:
        data = bytearray(f.read())
    size = len(data)
    data[:] = re.sub(rb"(?<!/)DashHub(?!Desktop)", b"SideHub", bytes(data))
    # Short texts are also built by instructions: "Da" "sh" then "hHub" (arm64 only)
    imm = lambda at: (struct.unpack_from("<I", data, at)[0] >> 5) & 0xFFFF
    move = lambda at: struct.unpack_from("<I", data, at)[0] & 0x1F800000 == 0x12800000

    def put(at, value):
        word = struct.unpack_from("<I", data, at)[0]
        struct.pack_into("<I", data, at, word & ~(0xFFFF << 5) | value << 5)

    for at in range(0, len(data) - 40, 4):
        if move(at) and imm(at) == 0x6144 and move(at + 4) and imm(at + 4) == 0x6873:
            put(at, 0x6953)
            put(at + 4, 0x6564)
            for near in range(at - 16, at + 32, 4):
                if move(near) and imm(near) == 0x4868:
                    put(near, 0x4865)
    if tray:
        spot = bytes(data).find(tray)
        if spot >= 0:
            data[spot:spot + len(tray)] = art("tray-32.rgba")
    assert len(data) == size
    write(path, data)


def build(source, target):
    new = target + ".new"
    shutil.rmtree(new, ignore_errors=True)
    subprocess.run(["ditto", source, new], check=True)
    inside = os.path.join(new, "Contents")
    if not pages(os.path.join(inside, "Resources", "server", "_internal")):
        print("Note: this DashHub version draws its logo in another way, so the old one still shows inside the pages.")
    write(os.path.join(inside, "Resources", "icon.icns"), art("icon.icns"))
    old_tray = os.path.join(HERE, "app", "dashhub-tray-32.rgba")
    binary(os.path.join(inside, "MacOS", "dashhub"), open(old_tray, "rb").read() if os.path.exists(old_tray) else b"")
    plist = os.path.join(inside, "Info.plist")
    with open(plist, "rb") as f:
        info = plistlib.load(f)
    info.update(CFBundleName="SideHub", CFBundleDisplayName="SideHub", CFBundleIdentifier=NEW_ID)
    for key, value in info.items():
        if key.endswith("UsageDescription"):
            info[key] = NAME.sub("SideHub", value)
    info["NSHumanReadableCopyright"] = "DashHub " + info.get("NSHumanReadableCopyright", "") + " (MIT). SideHub is a personal, unofficial build."
    with open(plist, "wb") as f:
        plistlib.dump(info, f)
    subprocess.run(["codesign", "--force", "--sign", "-", "--identifier", NEW_ID, "--preserve-metadata=entitlements,flags,runtime", new], check=True, capture_output=True)
    subprocess.run(["codesign", "--verify", "--strict", new], check=True)
    shutil.rmtree(target, ignore_errors=True)
    os.rename(new, target)


def bundle_id(app):
    try:
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            return plistlib.load(f).get("CFBundleIdentifier")
    except OSError:
        return None


def running():
    return subprocess.run(["pgrep", "-f", r"/(DashHub|SideHub)\.app/Contents/MacOS/dashhub"], capture_output=True).returncode == 0


def login_item(source, target):
    """Start at login keeps working, now with the new app."""
    path = os.path.expanduser("~/Library/LaunchAgents/DashHub.plist")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        text = f.read()
    new = text.replace(source + "/", target + "/").replace("<string>DashHub</string>", "<string>SideHub</string>")
    with open(os.path.join(os.path.dirname(path), "SideHub.plist"), "w", encoding="utf-8") as f:
        f.write(new)
    os.remove(path)


def main():
    folders = ["/Applications", os.path.expanduser("~/Applications")]
    # An update installed from inside SideHub brings the original name back: that copy is then the newest source
    source = next((a for a in [d + "/SideHub.app" for d in folders] + [d + "/DashHub.app" for d in folders] if bundle_id(a) == OLD_ID), None)
    if not source:
        sys.exit("DashHub was not found. Install it first: https://github.com/alexistb2904/DashHub")
    target = os.environ.get("SIDEHUB_APP") or os.path.join(os.path.dirname(source), "SideHub.app")
    if running() and "SIDEHUB_APP" not in os.environ:
        sys.exit("Quit DashHub first (menu bar icon > Quit), then run this again.")
    build(source, target)
    if "SIDEHUB_APP" not in os.environ:
        login_item(source, target)
    print("Ready:", target)
    print("Open SideHub, then turn it on in System Settings > Privacy & Security > Accessibility.")
