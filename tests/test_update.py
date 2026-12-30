import datetime, importlib.machinery, importlib.util, os, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("update_tool", os.path.join(HERE, "../base/files/pangeahills-update"))
u = importlib.util.module_from_spec(importlib.util.spec_from_loader("update_tool", loader))
loader.exec_module(u)

PLAN = """Checking for upgrades (3 candidates): ... done
The following 4 package(s) will be affected (of 0 checked):

New packages to be INSTALLED:
\tlibfoo: 1.0 [FreeBSD-ports]

Installed packages to be UPGRADED:
\tFreeBSD-kernel-generic: 15.2 -> 15.2p1 [FreeBSD-base]
\tfirefox: 150.0,2 -> 151.0,2 [FreeBSD-ports]
\tplasma6-kwin: 6.8.4 -> 6.8.5 [FreeBSD-ports]

Number of packages to be installed: 1
Number of packages to be upgraded: 3

212 MiB to be downloaded.
"""


class Update(unittest.TestCase):
    def test_a_plan_is_read_and_counted(self):
        plan = u.parse_plan(PLAN)
        self.assertEqual(u.total(plan), 4)
        self.assertEqual(plan["upgrade"]["firefox"], ["150.0,2", "151.0,2"])
        self.assertEqual(plan["download"], "212 MiB")
        self.assertTrue(u.needs_restart(plan))
        self.assertEqual(u.notable(plan)[0], "FreeBSD-kernel-generic 15.2 → 15.2p1")
        self.assertIn("Updates 3: FreeBSD-kernel-generic, firefox, plasma6-kwin", u.describe(plan))
        self.assertEqual(u.total(u.parse_plan("Your packages are up to date.\n")), 0)

    def test_a_plan_that_does_not_add_up_is_not_used(self):
        with self.assertRaises(u.Stop):
            u.parse_plan(PLAN.replace("upgraded: 3", "upgraded: 2"))
        with self.assertRaises(u.Stop):
            u.parse_plan("pkg: Repository FreeBSD-ports cannot be opened\n")
        with self.assertRaises(u.Stop):
            u.parse_plan(PLAN.replace("UPGRADED", "EXPLODED"))

    def test_the_fingerprint_changes_with_the_plan_not_with_the_size(self):
        self.assertEqual(u.digest(u.parse_plan(PLAN)), u.digest(u.parse_plan(PLAN.replace("212 MiB", "1 MiB"))))
        self.assertNotEqual(u.digest(u.parse_plan(PLAN)), u.digest(u.parse_plan(PLAN.replace("151.0,2", "151.0.1,2"))))

    def test_programs_alone_need_no_restart(self):
        plan = u.parse_plan(PLAN.replace("\tFreeBSD-kernel-generic: 15.2 -> 15.2p1 [FreeBSD-base]\n", "").replace("upgraded: 3", "upgraded: 2"))
        self.assertFalse(u.needs_restart(plan))

    def test_where_the_linux_layer_stands(self):
        with tempfile.TemporaryDirectory() as top:
            kernel, built = os.path.join(top, "kernel"), os.path.join(top, "built-for")
            with open(kernel, "wb") as f:
                f.write(b"\x7fELF...\x00@(#)FreeBSD 15.2-RELEASE-p1 releng/15.2-n1 GENERIC\x00more")
            old = (u.KERNEL, u.LAYER)
            u.KERNEL, u.LAYER = kernel, built
            try:
                self.assertEqual(u.kernel_named(), "FreeBSD 15.2-RELEASE-p1 releng/15.2-n1 GENERIC")
                self.assertEqual(u.layer(""), "")                      # not installed here
                with open(built, "w") as f:
                    f.write("FreeBSD 15.2-RELEASE releng/15.2-n0 GENERIC\n")
                self.assertEqual(u.layer("FreeBSD 15.2-RELEASE releng/15.2-n0 GENERIC"), "build")
                with open(built, "w") as f:
                    f.write("FreeBSD 15.2-RELEASE-p1 releng/15.2-n1 GENERIC\n")
                self.assertEqual(u.layer("FreeBSD 15.2-RELEASE releng/15.2-n0 GENERIC"), "restart")
                self.assertEqual(u.layer("FreeBSD 15.2-RELEASE-p1 releng/15.2-n1 GENERIC"), "ok")
            finally:
                u.KERNEL, u.LAYER = old

    def test_old_snapshots_of_ours_go_and_no_others(self):
        now = datetime.datetime(2027, 3, 1, 12, 0, 0)
        there = {"default": ("NR", "x"), "before-kde": ("-", "x"), "before-update-20270228-090000": ("-", "x")}
        there.update({"before-update-202701%02d-090000" % d: ("-", "x") for d in range(1, 9)})
        there["before-update-20270101-090000"] = ("N", "x")                    # in use
        gone = u.too_many(there, now)
        self.assertEqual(gone, ["before-update-20270104-090000", "before-update-20270103-090000", "before-update-20270102-090000"])
        self.assertEqual(u.too_many(there, datetime.datetime(2027, 1, 20)), [])     # none is a month old


if __name__ == "__main__":
    unittest.main()
