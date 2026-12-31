"""Which graphics driver setup/desktop.sh picks, from what pciconf says. The lines of the script itself are run, with a pciconf that answers from a file."""
import os, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.join(HERE, "..", "setup")
LINE = "vgapci0@pci0:1:0:0:\tclass=0x030000 rev=0x00 hdr=0x00 vendor=%s device=%s subvendor=0x1028 subdevice=0x0000"
OTHER = "em0@pci0:0:31:6:\tclass=0x020000 rev=0x00 hdr=0x00 vendor=0x8086 device=0x15b7 subvendor=0x1028 subdevice=0x0738"


def picks(cards, asked=""):
    """(graphics, module) as the script decides for these cards, or ("STOPPED", why)."""
    with open(os.path.join(SETUP, "desktop.sh"), encoding="utf-8") as f:
        text = f.read()
    part = text[text.index('if [ -z "$graphics" ]; then'):]
    end = part.index("\n", part.index("case $graphics in intel) module=")) + 1
    part = part[:end].replace('here=$(cd "$(dirname "$0")" && pwd)', 'here="$HERE"')
    with tempfile.NamedTemporaryFile("w", suffix=".txt") as said:
        said.write("\n".join([OTHER] + [LINE % c for c in cards]) + "\n")
        said.flush()
        script = 'set -eu\npciconf() { cat "$SAID"; }\nstop() { echo "STOPPED $*"; exit 0; }\ngraphics=$ASKED\n' + part + 'echo "$graphics ${module:--}"\n'
        out = subprocess.run(["sh", "-c", script], capture_output=True, text=True, env=dict(os.environ, SAID=said.name, HERE=SETUP, ASKED=asked))
    assert out.returncode == 0, out.stderr
    first, _, rest = out.stdout.strip().partition(" ")
    return first, rest


class Graphics(unittest.TestCase):
    def test_the_cards_we_know(self):
        for cards, want in (([("0x10de", "0x1ff2")], ("nvidia", "-")),                      # NVIDIA T400
                            ([("0x1af4", "0x1050")], ("virtio", "-")),                      # a virtual machine's VirtIO display
                            ([("0x1002", "0x6610")], ("radeon", "radeonkms")),              # Radeon R7 250 (Oland)
                            ([("0x1002", "0x6778")], ("radeon", "radeonkms")),              # Radeon HD 7470
                            ([("0x1002", "0x6759")], ("radeon", "radeonkms")),              # Radeon HD 7570
                            ([("0x1002", "0x743f")], ("amdgpu", "amdgpu")),                 # Radeon RX 6400
                            ([("0x1002", "0x67df")], ("amdgpu", "amdgpu")),                 # Radeon RX 480/580
                            ([("0x1002", "0x15d8")], ("amdgpu", "amdgpu")),                 # a Ryzen's own graphics
                            ([("0x8086", "0x3e92")], ("intel", "i915kms")),                 # an Intel processor's own graphics
                            ([("0x8086", "0x3e92"), ("0x1002", "0x743f")], ("amdgpu", "amdgpu")),      # a card beside the processor's graphics
                            ([("0x8086", "0x3e92"), ("0x10de", "0x1ff2")], ("nvidia", "-"))):
            self.assertEqual(picks(cards), want, cards)

    def test_what_it_refuses(self):
        self.assertEqual(picks([])[0], "STOPPED")                                           # a network card by Intel is no graphics card
        self.assertEqual(picks([("0x1234", "0x1111")])[0], "STOPPED")                       # a plain VGA display of a virtual machine
        self.assertEqual(picks([("0x10de", "0x1ff2")], asked="amd")[0], "STOPPED")          # asked for AMD, and none is there
        self.assertEqual(picks([], asked="voodoo")[0], "STOPPED")

    def test_what_was_asked_for_wins(self):
        self.assertEqual(picks([("0x10de", "0x1ff2")], asked="none"), ("none", "-"))
        self.assertEqual(picks([("0x1002", "0x6610")], asked="amdgpu"), ("amdgpu", "amdgpu"))
        self.assertEqual(picks([("0x1002", "0x6610")], asked="amd"), ("radeon", "radeonkms"))

    def test_the_list_of_older_cards(self):
        with open(os.path.join(SETUP, "radeon-ids.txt"), encoding="utf-8") as f:
            ids = [l.strip() for l in f if not l.startswith("#")]
        self.assertGreater(len(ids), 600)
        self.assertEqual(ids, sorted(set(ids)))
        self.assertTrue(all(len(i) == 6 and i.startswith("0x") and i == i.lower() for i in ids))


if __name__ == "__main__":
    unittest.main()
