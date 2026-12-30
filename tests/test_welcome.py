"""The welcome page on the desktop: it is in the tree, and what it says about Chrome and Edge is what the README says."""
import os, re, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../base"))
import build


def words(text):
    return " ".join(re.sub(r"<[^>]+>", "", text).split())


class Welcome(unittest.TestCase):
    def test_the_tree_brings_the_page_and_its_menu_entry(self):
        with tempfile.TemporaryDirectory() as out:
            build.tree(out, draw=lambda *a: None)
            page = os.path.join(out, "usr/local/share/pangeahillsbsd/welcome.html")
            entry = os.path.join(out, "usr/local/share/applications/org.pangeahillsbsd.welcome.desktop")
            self.assertTrue(os.path.isfile(page))
            with open(entry, encoding="utf-8") as f:
                self.assertIn("Exec=xdg-open /usr/local/share/pangeahillsbsd/welcome.html", f.read())
            with open(page, encoding="utf-8") as f:
                text = f.read()
            for picture in re.findall(r'url\("([^"]+)"\)', text):      # what the page shows lies in the same tree
                self.assertTrue(os.path.isdir(os.path.dirname(os.path.normpath(os.path.join(os.path.dirname(page), picture)))), picture)
            self.assertNotIn("<script", text)

    def test_the_cautions_are_the_readmes_own_words(self):
        with open(os.path.join(HERE, "../README.md"), encoding="utf-8") as f:
            readme = f.read()
        with open(os.path.join(HERE, "../base/files/welcome.html"), encoding="utf-8") as f:
            page = words(f.read())
        section = readme.split("## Chrome and Edge", 1)[1].split("\n## ", 1)[0]
        judgement = [p for p in section.split("\n\n") if p.startswith("As with anything on the internet")]
        reviewed = [p for p in re.split(r"\n\n|\n- ", section) if "reviewed by FreeBSD" in " ".join(p.split())]
        self.assertEqual(len(judgement), 1)
        self.assertEqual(len(reviewed), 1)
        self.assertIn(words(judgement[0]), page)
        self.assertIn(words(reviewed[0].lstrip("- ")), page)


if __name__ == "__main__":
    unittest.main()
