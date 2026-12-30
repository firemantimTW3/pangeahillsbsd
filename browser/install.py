#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""Google Chrome (or Microsoft Edge) for Linux on this FreeBSD desktop, in a room of its own, with the browser's own sandbox.

    sudo python3.12 browser/install.py plan            what would be done; changes nothing
    sudo python3.12 browser/install.py chrome USER     Google Chrome for USER, with an entry in the menu; run again it brings it up to date
    sudo python3.12 browser/install.py edge USER       Microsoft Edge the same way, in another room
    sudo python3.12 browser/install.py undo            the programs, the firewall rules and the menu entries go; the rooms stay until you delete them

What it sets up, in this order, each left alone when it is there already:
  1. packages: debootstrap and gnupg (to fetch and check Debian), and FreeBSD's kernel sources (for step 2)
  2. the Linux layer: FreeBSD's own, with seccomp and the namespaces a browser's sandbox asks for (linux-sandbox/). Built here for this
     computer's kernel; it is loaded from the next start of the computer on. Until then the browser runs in its room without its own sandbox.
  3. the firewall (pf): the room's cable reaches the internet and nothing of the home network or this computer. If this computer has
     firewall rules of its own, nothing is changed and you are told.
  4. the room (a ZFS dataset with Debian 13 in a jail) and the browser in it, from the maker's own signed package lists
"""
import os, pwd, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import pangeahills_roommaker as maker
import pangeahills_room as rooms
import make_policy
from pangeahills_roommaker import Place, sh, edge

LAYER = "/usr/local/share/pangeahillsbsd/linux-sandbox"      # root's copy; pangeahills-update builds from it again after a new kernel
LAYER_OUT = "/var/db/pangeahillsbsd/linux-layer/out"
LAYER_PACKAGE = "pangeahillsbsd-linux-sandbox"
MARK = "# The rooms of the browsers (PangeaHillsBSD)."
NAMES = {"chrome": ("Google Chrome", "Chrome"), "edge": ("Microsoft Edge", "Edge")}


def firewall():
    """pf.conf. It names only the rooms' cables, so nothing changes for anything else on this computer."""
    return """%s The rules name only the cables of the rooms.
# A room reaches the internet, but not the home network, a VPN or this computer, and nobody can connect to it.
set ruleset-optimization none
table <pangeahills_lab> const { %s }
nat-anchor "pangeahillsbsd/*"
%s
""" % (MARK, " ".join(rooms.LAB), "\n".join(r.replace("block drop", "block") for room in rooms.BROWSERS for r in rooms.cable_rules(room)))


def source(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8") as f:
        return f.read()


def layer_files():
    top = os.path.join(HERE, "..", "linux-sandbox")
    names = ["build.sh", "README.md"] + sorted("files/" + n for n in os.listdir(top + "/files") if not n.startswith("__")) + \
        sorted("patches/" + n for n in os.listdir(top + "/patches") if n.endswith(".patch"))
    return {LAYER + "/" + n: (source(top, n), 0o555 if n == "build.sh" else 0o444) for n in names}


def files():
    found = {maker.LIBEXEC + "/pangeahills_room.py": (source("pangeahills_room.py"), 0o444), maker.PAM: (maker.PAM_TEXT, 0o444), **layer_files()}
    for key, (full, name) in NAMES.items():
        found[maker.LIBEXEC + "/pangeahills-%s-root" % key] = (source("pangeahills_edge.py"), 0o555)      # one program: it takes which browser it is from its name
        found["/usr/local/bin/pangeahills-" + key] = (maker.EDGE_START if key == "edge" else maker.CHROME_START, 0o555)
        found["/usr/local/share/polkit-1/actions/org.pangeahillsbsd.%s.policy" % key] = (make_policy.edge_policy(key, full, name), 0o444)
    man = "/usr/local/share/man"
    found[man + "/man1/pangeahills-edge.1"] = (source("man", "pangeahills-edge.1"), 0o444)
    found[man + "/man1/pangeahills-chrome.1"] = (".so man1/pangeahills-edge.1\n", 0o444)
    found[man + "/man8/pangeahills_linux.8"] = (source("..", "linux-sandbox", "files", "pangeahills_linux.8"), 0o444)      # here and not in the layer's package: it also says what is when that is not loaded
    found[man + "/man8/pangeahills-linux-log.8"] = (".so man8/pangeahills_linux.8\n", 0o444)
    return found


def plan(place):
    for path, (text, mode) in files().items():
        now = place.there(path)
        print("%s %s" % ("write" if now is None else "leave (same)" if now == text.encode() else "renew" if place.ours(path) else "replace, keeping a copy of,", path))
    print("firewall: " + ("this computer has rules of its own in %s: they are NOT touched, and no room can be made until that is sorted out" % maker.PF
                          if foreign_firewall(place) else "the rooms' rules in %s, and pf switched on" % maker.PF))
    print("Linux layer: " + ("installed" if layer_installed() else "built for this kernel (a few minutes) and installed; loaded from the next restart on"))


def foreign_firewall(place):
    pf_on = sh("/usr/sbin/sysrc", "-n", "pf_enable", fine=True)[1].strip().upper() == "YES"
    return place.there(maker.PF) is not None and not place.ours(maker.PF) or pf_on and not place.ours(maker.PF)


def layer_installed():
    return sh("/usr/sbin/pkg", "info", "-e", LAYER_PACKAGE, fine=True)[0] == 0


def layer_current():
    """The installed layer is the one this installer brings (the last part of its version is build.sh's REVISION)."""
    with open(LAYER + "/build.sh", encoding="utf-8") as f:
        want = re.search(r"(?m)^REVISION=(\d+)", f.read())
    have = sh("/usr/sbin/pkg", "query", "%v", LAYER_PACKAGE, fine=True)[1].strip()
    return bool(want) and have.rpartition(".")[2] == want[1]


def loud(*argv):
    """A long step, shown as it runs. True when it ended well."""
    return subprocess.run(argv, stdin=subprocess.DEVNULL).returncode == 0


def system(place):
    if os.uname().sysname != "FreeBSD" or not os.uname().release.startswith("15."):
        raise SystemExit("this is for FreeBSD 15")
    if sh("/sbin/bectl", "check", fine=True)[0] != 0:
        raise SystemExit("FreeBSD is not on ZFS here: the room is a ZFS dataset. Nothing was changed")
    if foreign_firewall(place):
        raise SystemExit("this computer has a firewall of its own already (%s). This does not mix into it; nothing was changed" % maker.PF)
    print("== 1/4 packages", flush=True)
    wanted = ["debootstrap", "gnupg"] + (["FreeBSD-src-sys"] if sh("/usr/sbin/pkg", "info", "-e", "FreeBSD-runtime", fine=True)[0] == 0 else [])
    if not loud("/usr/sbin/pkg", "install", "-y", *wanted):
        raise SystemExit("the packages could not be installed; nothing else was changed")
    for path, (text, mode) in files().items():
        if place.there(path) != text.encode():
            place.put(path, text, mode)
    print("== 2/4 the Linux layer", flush=True)
    current = layer_installed() and layer_current()
    if current and sh("/usr/sbin/service", "pangeahills_linux", "onestatus", fine=True)[0] == 0:
        print("loaded")
    elif current and open("/boot/modules/pangeahillsbsd-linux/built-for").read().strip() == kernel_on_disk():
        print("installed; it is loaded from the next restart of the computer on")
    else:
        print("building it for this computer's kernel; this takes a few minutes", flush=True)
        if not loud("/bin/sh", LAYER + "/build.sh"):
            raise SystemExit("the Linux layer could not be built (see above). The browser can still be put in its room, without its own sandbox: fix this and run again")
        made = [n for n in os.listdir(LAYER_OUT) if n.startswith(LAYER_PACKAGE + "-") and n.endswith(".pkg")]
        if len(made) != 1 or not loud("/usr/sbin/pkg", "install", "-f", "-y", os.path.join(LAYER_OUT, made[0])):
            raise SystemExit("the Linux layer was built but could not be installed")
        print("installed; it is loaded from the next restart of the computer on")
    print("== 3/4 the firewall", flush=True)
    if place.there(maker.PF) != firewall().encode():
        place.put(maker.PF, firewall(), 0o600)
    sh("/usr/sbin/sysrc", "pf_enable=YES")
    sh("/usr/sbin/service", "pf", "restart" if "Status: Enabled" in sh("/sbin/pfctl", "-s", "info", fine=True)[1] else "start")
    if "Status: Enabled" not in sh("/sbin/pfctl", "-s", "info", fine=True)[1]:
        raise SystemExit("the firewall did not start; no room is made without it")


def kernel_on_disk():
    out = subprocess.run("strings -a /boot/kernel/kernel | sed -n 's/^@(#)\\(FreeBSD .*\\)$/\\1/p' | head -n 1", shell=True, capture_output=True, text=True).stdout
    return " ".join(out.split())


def undo(place):
    for key in NAMES:
        m = maker.MAKERS[key]
        edge.choose(m.kind)
        if edge.take() is None:
            raise SystemExit("%s is running: close its windows first" % NAMES[key][0])
    had_pf = bool(place.record.get(maker.PF))
    for path in reversed(list(place.record)):
        place.take(path)
    if had_pf:
        sh("/usr/sbin/service", "pf", "stop", fine=True)
        sh("/usr/sbin/sysrc", "-x", "pf_enable", fine=True)
    if os.path.exists(place.real(maker.RECORD)):
        os.remove(place.real(maker.RECORD))
    print("Taken away. Still there, for you to decide:")
    print("  the Linux layer:   sudo pkg delete %s   (then restart)" % LAYER_PACKAGE)
    for room in rooms.BROWSERS:
        if os.path.isdir(room.top):
            print("  the room %s with its bookmarks and settings:   sudo zfs destroy -r %s%s" % (room.top, maker.pool_of(), room.top))


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in ("plan", "undo", *NAMES) or (argv[0] in NAMES) != (len(argv) == 2):
        print(__doc__)
        return 2
    if os.geteuid() != 0:
        print("run this with sudo")
        return 1
    place = Place("")
    if argv[0] == "plan":
        plan(place)
    elif argv[0] == "undo":
        undo(place)
    else:
        try:
            who = pwd.getpwnam(argv[1])
        except KeyError:
            raise SystemExit("there is no user %s" % argv[1])
        if who.pw_uid == 0:
            raise SystemExit("the room is for a person, not for root")
        system(place)
        print("== 4/4 the room and %s" % NAMES[argv[0]][0], flush=True)
        maker.make_edge(place, argv[1], argv[0])
        if sh("/usr/sbin/service", "pangeahills_linux", "onestatus", fine=True)[0] != 0:
            print("RESTART THE COMPUTER before you use it: the browser's own sandbox works only with the Linux layer that was installed just now.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
