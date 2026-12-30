"""setup.sh: it reads as a shell script, and the parts `update` leans on are there."""
import os, re, subprocess, unittest

TOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


class Setup(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(TOP, "setup.sh"), encoding="utf-8") as f:
            self.text = f.read()

    def test_it_is_a_shell_script_without_a_slip(self):
        self.assertEqual(subprocess.run(["sh", "-n", os.path.join(TOP, "setup.sh")], capture_output=True, text=True).stderr, "")

    def test_update_reads_the_versions_where_the_builds_write_them(self):
        with open(os.path.join(TOP, "krdp/build.sh"), encoding="utf-8") as f:
            krdp = f.read()
        # the two lines `update` takes the remote desktop server's version from, as it takes them
        self.assertEqual(len(re.findall(r"(?m)^KRDP=[0-9.]+;", krdp)), 1)
        self.assertEqual(len(re.findall(r"(?m)^REVISION=\d+$", krdp)), 1)
        self.assertIn('version: "${KRDP}_$REVISION"', krdp)
        with open(os.path.join(TOP, "linux-sandbox/build.sh"), encoding="utf-8") as f:
            layer = f.read()
        self.assertEqual(len(re.findall(r"(?m)^REVISION=\d+$", layer)), 1)
        self.assertIn('version: "${release}.${REVISION}"', layer)

    def test_the_step_and_update_share_one_way_of_placing_the_look(self):
        self.assertEqual(len(re.findall(r"(?m)^look_files\(\) \{", self.text)), 1)
        self.assertEqual(len(re.findall(r"(?m)^ +look_files \S+$", self.text)), 2)
        self.assertEqual(self.text.count('"$here/install" system'), 1)
        with open(os.path.join(TOP, "install.py"), encoding="utf-8") as f:      # the name setup.sh hands the snapshot over by
            self.assertIn('os.environ.get("PANGEAHILLSBSD_SNAPSHOT")', f.read())


if __name__ == "__main__":
    unittest.main()
