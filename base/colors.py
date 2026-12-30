"""A theme's colors.toml -> a KDE colour scheme and a Konsole colour scheme, as text. Pure functions."""


REQUIRED = ("background", "foreground", "accent")


def rgb(value):
    h = value.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"not a colour: {value!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(c):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def readable(colour, background, toward, floor):
    """colour, moved toward `toward` just far enough to reach `floor` on background."""
    for step in range(0, 11):
        candidate = mix(colour, toward, step / 10)
        if contrast(candidate, background) >= floor:
            return candidate
    return toward


def palette(theme):
    """The theme's colours as RGB, with the optional ones derived when missing."""
    for key in REQUIRED:
        if key not in theme:
            raise KeyError(f"colors.toml has no '{key}'")
    c = {k: rgb(v) for k, v in theme.items() if isinstance(v, str) and v.startswith("#")}
    bg, fg = c["background"], c["foreground"]
    dark = theme.get("mode", "dark") != "light"
    edge = (0, 0, 0) if dark else (255, 255, 255)      # further from the text
    c.setdefault("dark_background", mix(bg, edge, 0.25))
    c.setdefault("darker_background", mix(bg, edge, 0.45))
    c.setdefault("lighter_background", mix(bg, fg, 0.08))
    c.setdefault("selection", mix(bg, c["accent"], 0.25))
    c.setdefault("dark_foreground", mix(fg, bg, 0.45))
    c.setdefault("bright_foreground", fg)
    for name, fallback in (("blue", "accent"), ("magenta", "accent"), ("red", "foreground"),
                           ("yellow", "foreground"), ("green", "foreground")):
        c.setdefault(name, c[fallback])
    return c


def scheme(theme, name, ident):
    c = palette(theme)
    accent = c["accent"]
    on_accent = max((c["darker_background"], c["background"], c["bright_foreground"], c["foreground"],
                     (0, 0, 0), (255, 255, 255)),
                    key=lambda x: contrast(x, accent))

    def colours(normal, alternate, text=None, selection=False):
        text = text or c["foreground"]
        return {
            "BackgroundAlternate": alternate,
            "BackgroundNormal": normal,
            "DecorationFocus": accent,
            "DecorationHover": accent,
            "ForegroundActive": text if selection else accent,
            "ForegroundInactive": readable(mix(text, normal, 0.35), normal, text, 3.0) if selection
            else readable(c["dark_foreground"], normal, text, 3.0),
            "ForegroundLink": text if selection else c["blue"],
            "ForegroundNegative": text if selection else c["red"],
            "ForegroundNeutral": text if selection else c["yellow"],
            "ForegroundNormal": text,
            "ForegroundPositive": text if selection else c["green"],
            "ForegroundVisited": text if selection else c["magenta"],
        }

    sections = {
        "ColorEffects:Disabled": {"Color": c["dark_background"], "ColorAmount": "0", "ColorEffect": "0",
                                  "ContrastAmount": "0.65", "ContrastEffect": "1",
                                  "IntensityAmount": "0.1", "IntensityEffect": "2"},
        "ColorEffects:Inactive": {"ChangeSelectionColor": "true", "Color": c["dark_foreground"],
                                  "ColorAmount": "0.025", "ColorEffect": "2", "ContrastAmount": "0.1",
                                  "ContrastEffect": "2", "Enable": "false",
                                  "IntensityAmount": "0", "IntensityEffect": "0"},
        "Colors:Button": colours(c["lighter_background"], c["selection"]),
        "Colors:Complementary": colours(c["darker_background"], c["dark_background"], c["bright_foreground"]),
        "Colors:Header": colours(c["dark_background"], c["background"], c["bright_foreground"]),
        "Colors:Header][Inactive": colours(c["background"], c["dark_background"]),
        "Colors:Selection": colours(accent, c["selection"], on_accent, selection=True),
        "Colors:Tooltip": colours(c["lighter_background"], c["background"], c["bright_foreground"]),
        "Colors:View": colours(c["dark_background"], c["background"]),
        "Colors:Window": colours(c["background"], c["lighter_background"]),
        "General": {"ColorScheme": ident, "Name": name, "shadeSortColumn": "true"},
        "KDE": {"contrast": "4"},
        "WM": {"activeBackground": c["dark_background"], "activeBlend": c["bright_foreground"],
               "activeForeground": c["bright_foreground"], "inactiveBackground": c["background"],
               "inactiveBlend": c["dark_foreground"], "inactiveForeground": c["dark_foreground"]},
    }
    return sections


def render(sections):
    out = []
    for title, keys in sections.items():
        out.append(f"[{title}]")
        for key, value in keys.items():
            out.append(f"{key}=" + (",".join(map(str, value)) if isinstance(value, tuple) else value))
        out.append("")
    return "\n".join(out)


def readability(sections):
    """(section, key, ratio) for text that is hard to read on its own background."""
    low = []
    for title, keys in sections.items():
        if not title.startswith("Colors:"):
            continue
        for key, floor in (("ForegroundNormal", 4.5), ("ForegroundInactive", 3.0)):
            ratio = contrast(keys[key], keys["BackgroundNormal"])
            if ratio < floor:
                low.append((title, key, round(ratio, 2)))
    return low


def konsole(theme, name):
    """A Konsole colour scheme with the theme's sixteen terminal colours."""
    c = palette(theme)
    c.setdefault("muted", c["dark_foreground"])
    c.setdefault("cyan", c["blue"])
    normal = ("background", "red", "green", "yellow", "blue", "magenta", "cyan", "foreground")
    bright = ("muted", "bright_red", "bright_green", "bright_yellow", "bright_blue",
              "bright_magenta", "bright_cyan", "bright_foreground")
    sections = {"Background": {"Color": c["background"]},
                "BackgroundIntense": {"Color": c["background"]},
                "BackgroundFaint": {"Color": c["background"]}}
    for i, (n, b) in enumerate(zip(normal, bright)):
        sections[f"Color{i}"] = {"Color": c[n]}
        sections[f"Color{i}Intense"] = {"Color": c.get(b, c[n])}
        sections[f"Color{i}Faint"] = {"Color": mix(c[n], c["background"], 0.35)}
    sections["Foreground"] = {"Color": c["foreground"]}
    sections["ForegroundIntense"] = {"Color": c["bright_foreground"]}
    sections["ForegroundFaint"] = {"Color": c["dark_foreground"]}
    sections["General"] = {"Description": name, "Opacity": "1", "Wallpaper": ""}
    return sections
