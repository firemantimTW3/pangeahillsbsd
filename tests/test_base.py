import json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "../base")]
import art, build, colors, install

PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR"


def fake_draw(svg, target, width):
    import xml.dom.minidom
    box = [int(v) for v in re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups()]
    xml.dom.minidom.parseString(svg)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "wb") as f:
        f.write(PNG + width.to_bytes(4, "big") + (width * box[1] // box[0]).to_bytes(4, "big"))


class Machine(install.Host):
    """A pretend FreeBSD: a root folder, a package list and boot environments."""
    def __init__(self, root, packages=("plasma6-plasma-desktop", "librsvg2-rust"), zfs=True):
        super().__init__(root, out=lambda s: self.said.append(s))
        self.said, self.packages, self.zfs, self.bes, self.lua = [], set(packages), zfs, ["default"], "fine"

    def is_root(self):
        return True

    def run(self, *argv, change=False):
        if self.dry and change:
            return 0, ""
        if argv[:2] == ("pkg", "query"):
            return 0, "\n".join(self.packages)
        if argv[:2] == ("pkg", "install"):
            self.packages |= set(argv[3:])
            return 0, ""
        if argv[:2] == ("bectl", "list"):
            return (0, "".join(b + "\t-\n" for b in self.bes)) if self.zfs else (1, "")
        if argv[:2] == ("bectl", "create"):
            self.bes.append(argv[2])
            return 0, ""
        if argv[0].endswith("flua"):
            return 0, self.lua
        raise AssertionError(argv)


class Build:
    @staticmethod
    def tree(out):
        build.tree(out, "/usr/local/bin/python3.12", fake_draw)


class System(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.m = Machine(self.tmp.name)
        for path, text in (("etc/motd.template", "FreeBSD's own\n"), ("usr/local/share/icons/hicolor/x", "")):
            os.makedirs(os.path.dirname(self.m.path(path)), exist_ok=True)
            with open(self.m.path(path), "w") as f:
                f.write(text)
        self.before = self.all_files()

    def all_files(self):
        found = {}
        for folder, _, names in os.walk(self.tmp.name):
            for n in names:
                with open(os.path.join(folder, n), "rb") as f:
                    found[os.path.relpath(os.path.join(folder, n), self.tmp.name)] = f.read()
        return found

    def test_install_twice_then_undo_leaves_the_machine_as_it_was(self):
        install.system(self.m, "1", Build)
        self.assertIn("wireplumber", self.m.packages)
        self.assertIn("PangeaHillsBSD", open(self.m.path("etc/motd.template")).read())
        self.assertTrue(os.access(self.m.path("usr/local/bin/pangeahills-theme"), os.X_OK))
        self.assertTrue(os.access(self.m.path("usr/local/bin/pangeahills-network"), os.X_OK))
        for part in ("share/pangeahillsbsd/NetworkWindow.qml", "share/applications/org.pangeahillsbsd.network.desktop", "share/man/man1/pangeahills-network.1"):
            self.assertTrue(os.path.exists(self.m.path("usr/local/" + part)), part)
        policy = open(self.m.path("usr/local/share/polkit-1/actions/org.pangeahillsbsd.network.policy")).read()
        import xml.dom.minidom
        xml.dom.minidom.parseString(policy)
        self.assertIn(">/usr/local/bin/pangeahills-network<", policy)       # the password rule names the tool that is installed
        self.assertEqual(policy.count("auth_admin<"), 3)                  # a password every time, from whoever asks
        self.assertTrue(open(self.m.path("usr/local/bin/pangeahills-theme")).read().startswith("#!/usr/local/bin/python3.12\n"))
        install.system(self.m, "2", Build)          # our own motd must not be taken for the original
        self.assertEqual(self.m.bes, ["default", "before-pangeahillsbsd-1", "before-pangeahillsbsd-2"])
        install.system_undo(self.m)
        self.assertEqual(self.all_files(), self.before)
        self.assertFalse(os.path.exists(self.m.path("usr/local/share/pangeahillsbsd")))

    def test_undo_leaves_the_record_of_the_actions_step(self):
        install.system(self.m, "1", Build)
        other = self.m.path("var/db/pangeahillsbsd/actions.json")
        with open(other, "w") as f:
            f.write("{}")
        install.system_undo(self.m)
        self.assertEqual(os.listdir(os.path.dirname(other)), ["actions.json"])

    def test_no_snapshot_no_change(self):
        self.m.zfs = False
        with self.assertRaises(SystemExit):
            install.system(self.m, "1", Build)
        self.assertEqual(self.all_files(), self.before)

    def test_a_bad_boot_file_stops_before_anything_is_copied(self):
        self.m.lua = "error"
        with self.assertRaises(SystemExit):
            install.system(self.m, "1", Build)
        self.assertEqual({k for k in self.all_files() if not k.startswith("var/db/pangeahillsbsd")}, set(self.before))

    def test_dry_run_writes_nothing(self):
        self.m.dry = True
        install.system(self.m, "1", Build)
        self.assertEqual(self.all_files(), self.before)

    def test_a_file_dropped_from_a_newer_version_is_taken_away(self):
        class Extra(Build):
            @staticmethod
            def tree(out):
                Build.tree(out)
                with open(os.path.join(out, "usr/local/share/pangeahillsbsd/old"), "w") as f:
                    f.write("x")
        install.system(self.m, "1", Extra)
        install.system(self.m, "2", Build)
        self.assertFalse(os.path.exists(self.m.path("usr/local/share/pangeahillsbsd/old")))

    def test_undo_waits_for_the_users_own_undo(self):
        install.system(self.m, "1", Build)
        home = self.m.path("home")
        install.save(install.user_file(home), {"done": ["panel"]})
        with self.assertRaises(SystemExit):
            install.system_undo(self.m, home)
        self.assertTrue(os.path.exists(self.m.path("etc/motd.template")))

    def test_the_boot_switch_is_first_out_and_last_in(self):
        with tempfile.TemporaryDirectory() as out:
            Build.tree(out)
            self.assertEqual(install.files(out)[-1], install.SWITCH)


class Look(unittest.TestCase):
    def test_every_theme_is_readable(self):
        for slug, theme in build.themes().items():
            with self.subTest(slug):
                low = colors.readability(colors.scheme(theme, slug, slug))
                self.assertFalse([l for l in low if l[1] == "ForegroundNormal"], low)

    def test_our_own_theme_comes_first_and_names_are_unique(self):
        rows = [build.names(s, t) for s, t in build.themes().items()]
        self.assertEqual(rows[0], ("PangeaHillsBSD", "PangeaHillsBSD"))
        self.assertEqual(len({build.package(i) for _, i in rows}), len(rows))

    def test_a_theme_may_bring_a_finished_scheme_and_picture(self):
        with tempfile.TemporaryDirectory() as top:
            scheme, png = os.path.join(top, "x.colors"), os.path.join(top, "x.png")
            with open(scheme, "w") as f:
                f.write("[General]\nName=Theirs\nColorScheme=Theirs\n\n[Colors:View]\nBackgroundNormal=1,2,3\n")
            self.assertEqual(build.ready_scheme(scheme, "Ours", "OursId").split("\n")[1:3], ["Name=Ours", "ColorScheme=OursId"])
            with open(png, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x06\x88\x00\x00\x03\xad")
            self.assertEqual(build.png_size(png), (1672, 941))
            self.assertIn('viewBox="0 0 1672 941"', art.framed(png, 1672, 941))
        self.assertIsNone(build.given({}, "scheme"))
        with self.assertRaises(ValueError):
            build.given({"wallpaper": "../x.png"}, "wallpaper")

    def test_wallpaper_is_the_same_every_time(self):
        theme = build.themes()["pangeahills"]
        self.assertEqual(art.wallpaper(theme), art.wallpaper(theme))

    def test_a_terminal_copies_what_is_selected(self):
        with tempfile.TemporaryDirectory() as out:
            Build.tree(out)
            profiles = [f for f in install.files(out) if f.endswith(".profile")]
            self.assertEqual(len(profiles), len(build.themes()))
            for f in profiles:
                text = open(os.path.join(out, f), encoding="utf-8").read()
                self.assertIn("[Interaction Options]\nAutoCopySelectedText=true\nClearSelectionOnCopy=false\n", text, f)
            env = open(os.path.join(out, "etc/xdg/plasma-workspace/env/pangeahillsbsd-agents.sh"), encoding="utf-8").read()
            self.assertEqual(env.split(), ["export", "CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1", "export", "CLAUDE_CODE_DISABLE_MOUSE=1"])

    def test_the_system_is_still_freebsd(self):
        with tempfile.TemporaryDirectory() as out:
            Build.tree(out)
            self.assertFalse([f for f in install.files(out) if "os-release" in f])

    def test_no_trace_of_the_old_project_in_what_is_installed(self):
        with tempfile.TemporaryDirectory() as out:
            Build.tree(out)
            for f in install.files(out):
                if f.endswith((".png", "CREDITS.md")):
                    continue
                text = open(os.path.join(out, f), encoding="utf-8").read().lower()
                self.assertNotIn("daemonarky", text, f)
                self.assertNotIn("kway", text, f)




if __name__ == "__main__":
    unittest.main()
