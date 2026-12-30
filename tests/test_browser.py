import importlib.util, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../browser"))
import pangeahills_room as rooms
# by its place: the base step's installer is called install too
spec = importlib.util.spec_from_file_location("browser_install", os.path.join(HERE, "../browser/install.py"))
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


class Browser(unittest.TestCase):
    def test_the_firewall_names_the_rooms_cables_and_nobody_else(self):
        text = install.firewall()
        for room in rooms.BROWSERS:
            self.assertIn('anchor "pangeahillsbsd/%s" all' % room.cable, text)
            self.assertIn("block return in quick on %s0 inet from any to <pangeahills_lab>" % room.cable, text)
            self.assertIn("block in quick on %s0 all" % room.cable, text)
        self.assertIn("192.168.0.0/16", text)
        self.assertNotIn(" user ", text)
        self.assertEqual([l for l in text.splitlines() if l.startswith(("pass", "block")) and " on " not in l], [])

    def test_every_browser_gets_its_helper_its_starter_and_its_policy(self):
        files = install.files()
        for key in ("chrome", "edge"):
            self.assertEqual(files["/usr/local/libexec/pangeahillsbsd/pangeahills-%s-root" % key][1], 0o555)
            self.assertIn("pangeahills-%s-root start" % key, files["/usr/local/bin/pangeahills-" + key][0])
            self.assertIn("org.pangeahillsbsd.%s.start" % key, files["/usr/local/share/polkit-1/actions/org.pangeahillsbsd.%s.policy" % key][0])
        self.assertIn("/usr/local/share/pangeahillsbsd/linux-sandbox/build.sh", files)
        self.assertTrue(any(p.endswith(".patch") for p in files))

    def test_only_what_it_knows_is_asked_of_it(self):
        self.assertEqual(install.main(["chrome"]), 2)
        self.assertEqual(install.main(["firefox", "someone"]), 2)


if __name__ == "__main__":
    unittest.main()
