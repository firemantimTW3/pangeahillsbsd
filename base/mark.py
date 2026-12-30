"""PangeaHillsBSD's own mark: its colours, the sign, and the picture beside the boot menu. art.py draws everything else with these."""
INK, ACCENT, WARM = "#ECEBDD", "#A0BFA4", "#EACA8F"
FAR, NEAR = "#6F9A7C", "#3D6049"
TILE = ("#273835", "#1E2D2A")            # the square behind the sign, top to bottom
BRIDGE = False                           # the wallpapers drawn here are hills under the sky, nothing more


def sign():
    """Two peaks, snow on the nearer one, the sun beside them. Drawn on a 256 x 256 field."""
    return ('<g stroke-linejoin="round" stroke-width="10">'
            f'<circle cx="190" cy="74" r="19" fill="{WARM}"/>'
            f'<path d="M108 194L168 104L228 194Z" fill="{FAR}" stroke="{FAR}"/>'
            f'<path d="M30 194L104 66L178 194Z" fill="{ACCENT}" stroke="{ACCENT}"/>'
            f'<path d="M104 66L127 106L113 98L104 112L93 99L81 106Z" fill="{INK}" stroke="{INK}" stroke-width="6"/></g>')


def beside_menu():
    """Beside the boot menu, on a 240 x 200 field: the hills."""
    return ('<g stroke-linejoin="round" stroke-width="8">'
            f'<circle cx="178" cy="52" r="16" fill="{WARM}"/>'
            f'<path d="M96 170L154 84L212 170Z" fill="{FAR}" stroke="{FAR}"/>'
            f'<path d="M24 170L92 52L160 170Z" fill="{ACCENT}" stroke="{ACCENT}"/>'
            f'<path d="M92 52L113 89L100 82L92 95L82 83L71 89Z" fill="{INK}" stroke="{INK}" stroke-width="5"/>'
            f'<path d="M14 182H226" stroke="{NEAR}" stroke-width="10" stroke-linecap="round"/></g>')
