"""PangeaHillsBSD's drawings, as SVG text: the mark, the boot-menu pictures and a wallpaper in any theme's colours."""
import random

import colors, mark as own


def hexed(c):
    return "#%02x%02x%02x" % c


def svg(width, height, body, defs="", label="PangeaHillsBSD"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{label}">'
            f'<defs>{defs}</defs>{body}</svg>\n')


def mark():
    night = (f'<linearGradient id="night" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{own.TILE[0]}"/>'
             f'<stop offset="1" stop-color="{own.TILE[1]}"/></linearGradient>')
    return svg(256, 256, '<rect width="256" height="256" rx="56" fill="url(#night)"/>' + own.sign(), night)


FIRST, SECOND = "PangeaHills", "BSD"        # the name, in two colours
WIDE = 0.6                               # a letter's width in this weight, as a part of the font size: a little more than it is


def word(x, y, size, first=own.INK, second=own.ACCENT):
    return (f'<text x="{x}" y="{y}" font-family="Noto Sans, Inter, DejaVu Sans, sans-serif" font-size="{size}" '
            f'font-weight="600" fill="{first}">{FIRST}<tspan fill="{second}">{SECOND}</tspan></text>')


def long(size):
    """How much room the name needs at this size."""
    return round(len(FIRST + SECOND) * size * WIDE)


def logo():
    """The mark and the name on nothing, for dark backgrounds."""
    return svg(214 + long(118) + 16, 256, own.sign() + word(214, 168, 118))      # as wide as the name is long


def boot_brand():
    """Top left of the boot menu, the size of FreeBSD's own picture there (375 x 100): a longer name is written smaller."""
    size = min(48, int((375 - 82 - 6) / (len(FIRST + SECOND) * WIDE)))
    return svg(375, 100, f'<g transform="translate(-22 -10) scale(0.47)">{own.sign()}</g>' + word(82, 68, size))


def boot_logo():
    """Beside the boot menu (240 x 200)."""
    return svg(240, 200, own.beside_menu())


def framed(png, width, height):
    """A picture file as SVG, so that it is drawn smaller the same way as our own drawings."""
    import base64
    with open(png, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return svg(width, height, f'<image width="{width}" height="{height}" href="data:image/png;base64,{data}"/>', label="Wallpaper")


def wallpaper(theme):
    """The bridge over hills at night (or by day, for a light theme), 3840 x 2160. The same picture in every theme's
    colours; the stars are drawn from a fixed seed so that a rebuild gives the same file."""
    c = colors.palette(theme)
    light = theme.get("mode") == "light"
    bg, deep, accent = c["background"], c["darker_background"], c["accent"]
    top, low = (colors.mix(bg, c["blue"], 0.16), bg) if light else (deep, colors.mix(bg, accent, 0.10))
    ink = c["foreground"]
    defs = ('<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{hexed(top)}"/><stop offset="1" stop-color="{hexed(low)}"/></linearGradient>'
            # each arch fades in from the hill on the left and out into the sky on the right
            '<linearGradient id="fade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0.95"/>'
            '<stop offset="0.55" stop-color="#fff" stop-opacity="0.5"/><stop offset="1" stop-color="#fff" stop-opacity="0.1"/>'
            '</linearGradient><mask id="m"><rect width="3840" height="2160" fill="url(#fade)"/></mask>'
            '<radialGradient id="glow" cx="0.2" cy="0.86" r="0.7">'
            f'<stop offset="0" stop-color="{hexed(accent)}" stop-opacity="{0.16 if light else 0.24}"/>'
            f'<stop offset="1" stop-color="{hexed(accent)}" stop-opacity="0"/></radialGradient>')
    body = ['<rect width="3840" height="2160" fill="url(#sky)"/><rect width="3840" height="2160" fill="url(#glow)"/>']
    if not light:
        dice = random.Random(15)
        body.append(f'<g fill="{hexed(c["bright_foreground"])}">' + "".join(
            f'<circle cx="{dice.randrange(3840)}" cy="{int(1500 * dice.random() ** 1.5)}" r="{dice.choice((1.5, 1.5, 2, 2.5, 3.5))}" '
            f'opacity="{dice.uniform(0.15, 0.75):.2f}"/>' for _ in range(210)) + '</g>')
    bands = [c["yellow"], c.get("orange", c["yellow"]), c["green"], accent, c["blue"], c["magenta"]]
    if own.BRIDGE:
        body.append('<g fill="none" stroke-width="38" mask="url(#m)">' + "".join(
            f'<path d="M{430 + i * 40} 2160A{1720 - i * 40} {1500 - i * 40} 0 0 1 {3870 - i * 40} 2160" stroke="{hexed(b)}" '
            f'opacity="{0.5 if light else 0.62}"/>' for i, b in enumerate(bands)) + '</g>')
    for shape, amount in (("M0 1660C420 1500 760 1560 1180 1700S2100 1900 2620 1760S3480 1560 3840 1640V2160H0Z", 0.10),
                          ("M0 1840C360 1700 820 1760 1300 1880S2300 2010 2860 1900S3560 1780 3840 1830V2160H0Z", 0.05),
                          ("M0 1990C520 1880 1000 1960 1560 2030S2760 2090 3300 2010S3700 1980 3840 1990V2160H0Z", 0.0)):
        near = colors.mix(bg, ink, amount + 0.12) if light else colors.mix(deep, accent, amount)
        body.append(f'<path d="{shape}" fill="{hexed(near)}"/>')
    return svg(3840, 2160, "".join(body), defs, label="A bridge of light over hills" if own.BRIDGE else "Hills under the sky")
