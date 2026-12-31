"""Everything PangeaHillsBSD puts on the system, made here as a folder tree that mirrors / (see install.py)."""
import json, os, shutil, struct, subprocess, sys, tomllib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art, colors

SHARE = "usr/local/share"
MAIN = "pangeahills"                              # the theme a new desktop starts with
WEBSITE = "https://www.FreeBSD.org"


def names(slug, theme):
    """(shown name, identifier) of a theme: ("PangeaHills Nord", "PangeaHillsNord"). Our own is plain "PangeaHillsBSD"."""
    label = theme.get("label") or " ".join(w.capitalize() for w in slug.split("-"))
    if slug == MAIN:
        return "PangeaHillsBSD", "PangeaHillsBSD"
    shown = label if label.startswith("PangeaHills") else "PangeaHills " + label
    return shown, shown.replace(" ", "")


def themes(folder=os.path.join(HERE, "themes")):
    """{slug: colors.toml contents}, our own first."""
    found = {}
    for name in sorted((n for n in os.listdir(folder) if n.endswith(".toml")), key=lambda n: (n != MAIN + ".toml", not n.startswith(MAIN), n)):
        with open(os.path.join(folder, name), "rb") as f:
            found[name.removesuffix(".toml")] = tomllib.load(f)
    return found


def look_and_feel(shown, ident, theme):
    """The two files of a KDE global theme: metadata.json and contents/defaults."""
    light = theme.get("mode") == "light"
    metadata = {"KPackageStructure": "Plasma/LookAndFeel",
                "KPlugin": {"Id": package(ident), "Name": shown, "License": "BSD-2-Clause", "Version": "1.0",
                            "Description": "PangeaHillsBSD in the colours of " + shown.removeprefix("PangeaHills ")
                            if shown != "PangeaHillsBSD" else "PangeaHillsBSD's own look",
                            "Authors": [{"Name": "PangeaHillsBSD"}]}}
    groups = {
        "[kdeglobals][KDE]": {"widgetStyle": "Breeze"},
        "[kdeglobals][General]": {"ColorScheme": ident},
        "[kdeglobals][Icons]": {"Theme": "breeze" if light else "breeze-dark"},
        "[plasmarc][Theme]": {"name": "default"},
        "[Wallpaper]": {"Image": ident},
        "[kcminputrc][Mouse]": {"cursorTheme": "Breeze_Light" if not light else "breeze_cursors"},
        "[kwinrc][org.kde.kdecoration2]": {"library": "org.kde.breeze", "theme": "Breeze"},
        "[ksplashrc][KSplash]": {"Theme": package("PangeaHillsBSD")},
    }
    defaults = "\n".join(g + "\n" + "".join("%s=%s\n" % kv for kv in keys.items()) for g, keys in groups.items())
    return json.dumps(metadata, indent=4) + "\n", defaults


def package(ident):
    return "org.pangeahillsbsd.desktop" if ident == "PangeaHillsBSD" else "org.pangeahillsbsd." + ident.removeprefix("PangeaHills").lower()


def given(theme, key):
    """A theme may bring a finished file instead of what is made from its colours: `scheme` (a KDE colour scheme) and
    `wallpaper` (a PNG picture), both file names in themes/given/. The file's path, or None."""
    name = theme.get(key)
    if not name:
        return None
    if os.path.basename(name) != name:
        raise ValueError(f"{key} = {name!r}: a file name in themes/given/, not a path")
    return os.path.join(HERE, "themes", "given", name)


def ready_scheme(path, shown, ident):
    """A colour scheme that came finished, under our name for it."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for key, value in (("Name", shown), ("ColorScheme", ident)):
        at = [i for i, l in enumerate(lines) if l.startswith(key + "=")]
        if len(at) != 1:
            raise ValueError(f"{path}: needs one {key}= line")
        lines[at[0]] = f"{key}={value}"
    return "\n".join(lines)


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG picture")
    return struct.unpack(">II", head[16:24])


def picture(svg_text, target, width):
    """Draw an SVG into a PNG file with rsvg-convert (package librsvg2-rust, which GTK already needs)."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    subprocess.run(["rsvg-convert", "-w", str(width), "-o", target], input=svg_text, text=True, check=True)


def card(theme):
    """The colours the theme picker shows."""
    c = colors.palette(theme)
    return {k: art.hexed(c[k]) for k in ("background", "dark_background", "lighter_background", "foreground",
                                          "bright_foreground", "dark_foreground", "accent", "red", "yellow", "green",
                                          "blue", "magenta")}


NETWORK_POLICY = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>PangeaHillsBSD</vendor>
  <action id="org.pangeahillsbsd.network.change">
    <description>Change this computer's network connection</description>
    <message>PangeaHillsBSD: change this computer's network connection.</message>
    <icon_name>preferences-system-network</icon_name>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/local/bin/pangeahills-network</annotate>
    <annotate key="org.freedesktop.policykit.exec.argv1">--as-root</annotate>
  </action>
</policyconfig>
"""


def tree(out, python=sys.executable, draw=picture):
    """Fill `out`. `draw` is replaced in tests that have no rsvg-convert."""
    drawings = []                               # (SVG, file, width): drawn at the end, several at a time
    def put(path, text, mode=0o644):
        full = os.path.join(out, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(full, mode)

    def read(name):
        with open(os.path.join(HERE, "files", name), encoding="utf-8") as f:
            return f.read()

    listing = []
    for slug, theme in themes().items():
        shown, ident = names(slug, theme)
        ready = given(theme, "scheme")
        put(f"{SHARE}/color-schemes/{ident}.colors", ready_scheme(ready, shown, ident) if ready
            else colors.render(colors.scheme(theme, shown, ident)))
        put(f"{SHARE}/konsole/{ident}.colorscheme", colors.render(colors.konsole(theme, shown)))
        put(f"{SHARE}/konsole/{ident}.profile", colors.render({
            "Appearance": {"ColorScheme": ident}, "General": {"Name": shown, "Parent": "FALLBACK/"},
            "Scrolling": {"HistoryMode": "2"},
            # Selecting text copies it, and the selection stays shown (Konsole's own default copies only on Ctrl+Shift+C)
            "Interaction Options": {"AutoCopySelectedText": "true", "ClearSelectionOnCopy": "false"}}))
        look = f"{SHARE}/plasma/look-and-feel/{package(ident)}"
        metadata, defaults = look_and_feel(shown, ident, theme)
        put(look + "/metadata.json", metadata)
        put(look + "/contents/defaults", defaults)
        photo = given(theme, "wallpaper")
        paper = art.framed(photo, *png_size(photo)) if photo else art.wallpaper(theme)
        drawings.append((paper, os.path.join(out, look, "contents/previews/preview.png"), 600))
        wall = f"{SHARE}/wallpapers/{ident}"
        put(wall + "/metadata.json", json.dumps({"KPlugin": {
            "Id": ident, "Name": shown, "License": "BSD-2-Clause", "Authors": [{"Name": "PangeaHillsBSD"}]}}, indent=4) + "\n")
        if photo:                               # as it came: drawing it larger would only blur it
            os.makedirs(os.path.join(out, wall, "contents/images"), exist_ok=True)
            shutil.copyfile(photo, os.path.join(out, wall, "contents/images/%dx%d.png" % png_size(photo)))
        else:
            drawings.append((paper, os.path.join(out, wall, "contents/images/3840x2160.png"), 3840))
        drawings.append((paper, os.path.join(out, wall, "contents/screenshot.png"), 400))
        listing.append({"name": slug, "label": theme.get("label") or shown.removeprefix("PangeaHills "), "ident": ident,
                        "package": package(ident), "light": theme.get("mode") == "light", "colors": card(theme)})

        with open(os.path.join(HERE, "themes", slug + ".toml"), encoding="utf-8") as f:
            put(f"{SHARE}/pangeahillsbsd/themes/{slug}.toml", f.read())

    main = f"{SHARE}/plasma/look-and-feel/{package('PangeaHillsBSD')}/contents"
    put(main + "/layouts/org.kde.plasma.desktop-layout.js", read("layout.js"))
    put(main + "/splash/Splash.qml", read("Splash.qml"))
    put(main + "/splash/images/logo.svg", art.logo())

    for widget in sorted(os.listdir(os.path.join(HERE, "widgets"))):
        shutil.copytree(os.path.join(HERE, "widgets", widget), os.path.join(out, SHARE, "plasma/plasmoids", widget),
                        dirs_exist_ok=True)

    put(f"{SHARE}/icons/hicolor/scalable/apps/pangeahillsbsd.svg", art.mark())
    # Claude Code in a terminal of this desktop leaves the mouse and the scrollback to Konsole, so text can be
    # selected, copied and scrolled as anywhere else. /etc/xdg: Plasma reads this folder at sign-in (see setup/desktop.sh)
    put("etc/xdg/plasma-workspace/env/pangeahillsbsd-agents.sh",
        "export CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1\nexport CLAUDE_CODE_DISABLE_MOUSE=1\n")
    ours = f"{SHARE}/pangeahillsbsd"
    put(ours + "/logo.svg", art.logo())
    put(ours + "/themes.json", json.dumps(listing, indent=1) + "\n")
    put(ours + "/ThemePicker.qml", read("ThemePicker.qml"))
    put(ours + "/x-helper.sh", read("x-helper.sh"), 0o755)
    put(ours + "/screen-share.sh", read("screen-share.sh"), 0o755)
    with open(os.path.join(HERE, "..", "CREDITS.md"), encoding="utf-8") as f:
        put(ours + "/CREDITS.md", f.read())
    put(ours + "/NetworkWindow.qml", read("NetworkWindow.qml"))
    # Changing the network asks for an administrator's password every time; looking needs none (pangeahills-network asks through pkexec).
    put(f"{SHARE}/polkit-1/actions/org.pangeahillsbsd.network.policy", NETWORK_POLICY, 0o444)
    for tool in ("pangeahills-theme", "pangeahills-update", "pangeahills-network"):
        put("usr/local/bin/" + tool, read(tool).replace("#!/usr/bin/env python3", "#!" + python, 1), 0o755)
        put("usr/local/share/man/man1/%s.1" % tool, read(tool + ".1"))
    if os.path.exists(os.path.join(HERE, "files", "pangeahillsbsd.7")):      # the page about the whole; the tree that has one brings it
        put("usr/local/share/man/man7/pangeahillsbsd.7", read("pangeahillsbsd.7"))
    for entry in ("themes", "update", "network"):
        put(f"{SHARE}/applications/org.pangeahillsbsd.{entry}.desktop", read(entry + ".desktop"))
    if os.path.exists(os.path.join(HERE, "files", "welcome.html")):       # a page that says what is on the desktop; the tree that has one brings it
        put(ours + "/welcome.html", read("welcome.html"))
        put(f"{SHARE}/applications/org.pangeahillsbsd.welcome.desktop", read("welcome.desktop"))
    put("usr/local/etc/xdg/autostart/org.pangeahillsbsd.screen-share.desktop", read("screen-share.desktop"))
    first = given(themes()[MAIN], "wallpaper")       # the login screen shows the main theme's wallpaper, whatever its size
    put(f"{SHARE}/sddm/themes/breeze/theme.conf.user", read("theme.conf.user").replace(
        "3840x2160.png", "%dx%d.png" % png_size(first) if first else "3840x2160.png"))

    put("boot/lua/gfx-pangeahillsbsd.lua", read("gfx-pangeahillsbsd.lua"))
    put("boot/loader.conf.d/pangeahillsbsd.conf", read("loader-pangeahillsbsd.conf"))
    drawings.append((art.boot_brand(), os.path.join(out, "boot/images/pangeahillsbsd-brand.png"), 375))
    drawings.append((art.boot_logo(), os.path.join(out, "boot/images/pangeahillsbsd-logo.png"), 240))
    put("etc/motd.template", read("motd.template"))
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for _ in pool.map(lambda d: draw(*d), drawings):
            pass                                # reading the results raises the first failure


if __name__ == "__main__":
    tree(sys.argv[1])
