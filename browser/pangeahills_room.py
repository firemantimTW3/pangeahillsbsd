# SPDX-License-Identifier: BSD-2-Clause
"""A room: a jail with a cable of its own to the internet and to nothing else, and Debian in it through FreeBSD's Linux layer.
What the browsers' rooms are made of (pangeahills_edge.py); pangeahills_space.py builds its other rooms from the same parts.

  a jail        its own folder tree, nothing of this computer's files; when it is closed everything started in it ends
  the network   a cable of its own (an epair) with nothing but the internet at the other end: pf looks at what comes out of the
                cable, whoever sent it, and lets nothing through to the home network, Tailscale or this computer
"""
import collections, os, re, time

Room = collections.namedtuple("Room", "top jail host quota seconds quiet longest cable near far user home")      # home: as seen from inside; cable: its two ends are called that with 0 (here) and 1 (there), with these addresses; seconds: the most a script gets; quiet: the most without a word; longest: characters handed back, the first and the last part
# The addresses are link-local ones, because Tailscale rebuilds its connections whenever a card with any other address comes or goes.
# Microsoft Edge for Linux, for the person at the screen: Debian 13 like the Linux room, with a cable of its own, so that it runs whatever else is open.
# Edge cannot have its own sandbox here (FreeBSD's Linux layer has neither seccomp nor Linux namespaces), so the whole browser is kept in this jail:
# it reaches the internet and nothing of the home network or this computer, and sees no file but its own and the Downloads folder (pangeahills_edge.py).
# user: the name inside; outside, its programs run under the person's own number, because the screen's socket takes nobody else.
EDGE = Room("/pangeahills-edge", "pangeahillsedge", "edge-room", "15G", 0, 0, 5600, "bfedge", "169.254.77.9", "169.254.77.10", "edge", "/home/edge")
# Google Chrome for Linux, the same way and for the same person, in a room of its own: neither browser sees the other's files, and both can be open at once.
CHROME = Room("/pangeahills-chrome", "pangeahillschrome", "chrome-room", "15G", 0, 0, 5600, "bfchrome", "169.254.77.13", "169.254.77.14", "chrome", "/home/chrome")
BROWSERS = (EDGE, CHROME)
LINUX_READY = "/etc/pangeahills-room"      # written by install.py when Debian has set itself up and the user is in it
LINUX_PATHS = "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
LAB = ("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16", "224.0.0.0/3")


def cable_rules(room):
    """The firewall rules for one room's cable that never change, as pfctl shows them. What the room may do while it is open is in a
    list of its own (anchor), read only after these."""
    end = room.cable + "0"
    return ["block return in quick on %s inet from any to <pangeahills_lab>" % end, "block return in quick on %s inet from any to (self)" % end,
            'anchor "pangeahillsbsd/%s" all' % room.cable, "block drop in quick on %s all" % end, "block drop out quick on %s all" % end]


def way_out(room, card, gateway):
    """The rules of an open room. route-to and reply-to carry its packets from the cable to the network card and back, so this computer need not become a router for everyone."""
    return """nat on {card} inet from {far} to any -> ({card})
pass in quick on {end} route-to ({card} {gateway}) inet proto {{ tcp udp }} from {far} to any keep state tag PANGEAHILLS_{name}
pass out quick on {card} reply-to ({end} {far}) inet proto {{ tcp udp }} all tagged PANGEAHILLS_{name} keep state
""".format(card=card, gateway=gateway, far=room.far, end=room.cable + "0", name=room.cable.upper())




def unplug(look, room):
    look("/sbin/pfctl", "-a", "pangeahillsbsd/" + room.cable, "-F", "all")
    look("/sbin/pfctl", "-k", room.far)
    end = room.cable + "0"
    if end in look("/sbin/ifconfig", "-l")[1].split():
        look("/sbin/ifconfig", end, "destroy")         # both ends go


def plug_in(must, room, net=True):
    """The cable, with one end in the jail, and the way out. Without net there is only the loopback."""
    if not net:
        return lambda: must("/sbin/ifconfig", "-j", room.jail, "lo0", "inet", "127.0.0.1/8", "up")
    here, there = room.cable + "0", room.cable + "1"
    route = must("/sbin/route", "-n", "get", "-inet", "default")
    card, gateway = (re.search(r"^\s*%s: (\S+)$" % word, route, re.M) for word in ("interface", "gateway"))
    if not card or not gateway or not re.fullmatch(r"[a-z0-9_.]{1,15}", card[1]) or not re.fullmatch(r"[0-9.]{7,15}", gateway[1]):
        raise OSError("this computer has no way to the internet just now")
    must("/sbin/kldload", "-n", "if_epair")
    made = must("/sbin/ifconfig", "epair", "create").strip()
    try:
        must("/sbin/ifconfig", made[:-1] + "b", "name", there)
        must("/sbin/ifconfig", made, "name", here)
    except OSError:
        must("/sbin/ifconfig", made, "destroy")
        raise
    must("/sbin/ifconfig", here, "inet", room.near + "/30", "up")
    return lambda: (must("/sbin/ifconfig", "-j", room.jail, "lo0", "inet", "127.0.0.1/8", "up"),
                    must("/sbin/ifconfig", "-j", room.jail, there, "inet", room.far + "/30", "up"),
                    must("/sbin/route", "-j", room.jail, "add", "default", room.near),
                    must("/sbin/pfctl", "-a", "pangeahillsbsd/" + room.cable, "-f", "-", input=way_out(room, card[1], gateway[1])))


def linux_views(must, at, numbers=True):
    """What a Linux program takes for granted below its root: devices, its open files by number, memory to share, /proc and /sys.
    Chromium ends at once without /proc/self/exe and /dev/shm (Edge, 2026-12-28). /proc shows only the jail's own programs."""
    must("/sbin/kldload", "-n", "linux64")
    must("/sbin/mount", "-t", "devfs", "-o", "ruleset=4", "devfs", at + "/dev")
    there = set(os.listdir(at + "/dev"))
    if "null" not in there or there & {"mem", "kmem", "pf", "bpf", "console", "geom.ctl", "vtbd0", "ada0", "nda0", "da0"}:
        raise OSError("the devices of this computer would be visible in it")
    if numbers:                                        # see open_linux
        must("/sbin/mount", "-t", "fdescfs", "-o", "linrdlnk,nodup" if numbers == "real" else "linrdlnk", "fdescfs", at + "/dev/fd")
    must("/sbin/devfs", "-m", at + "/dev", "rule", "apply", "path", "shm", "unhide")      # an empty folder that the rules for jails hide; Linux programs share memory through it
    must("/sbin/mount", "-t", "tmpfs", "-o", "mode=1777,size=2g,nosuid", "tmpfs", at + "/dev/shm")
    must("/sbin/mount", "-t", "linprocfs", "linprocfs", at + "/proc")
    must("/sbin/mount", "-t", "linsysfs", "linsysfs", at + "/sys")


def open_linux(look, room, net=True, share=None, furnish=None, numbers=True):
    """share: a folder of the workshop and where it is seen in there, for reading and writing.
    furnish(must, top): what else is to be shown in it, mounted before the jail is there.
    numbers=False: without a program's open files by number (/dev/fd, and /proc/self/fd through it). Chromium makes memory to share and opens it a second
    time through that folder, for reading only; FreeBSD hands out the same open file there, still writable, and every helper of the browser ends on finding that
    (a trap right after fcntl F_GETFL; Edge 159 on seen 2026-12-28). Without the folder that open fails, and Chromium takes its older way, which works.
    numbers="real": the folder, and a number in it opens the file itself anew, as on Linux (fdescfs nodup; memory to share is opened anew by PangeaHillsBSD's
    Linux layer, linux-sandbox/). Chromium's own sandbox needs the folder: it looks through it for folders left open."""
    top = room.top

    def must(*argv, **kw):
        code, out = look(*argv, **kw)
        if code:
            raise OSError("%s: %s" % (os.path.basename(argv[0]), out.strip()[-200:]))
        return out
    linux_views(must, top, numbers)
    must("/sbin/mount", "-t", "tmpfs", "-o", "mode=1777,size=4g,nosuid", "tmpfs", top + "/tmp")      # gone with every run, as in the workshop
    if share:
        must("/sbin/mount", "-t", "nullfs", "-o", "rw,nosuid", share[0], top + share[1])
    if furnish:
        furnish(must, top)
    connect = plug_in(must, room, net)
    must("/usr/sbin/jail", "-c", "name=" + room.jail, "path=" + top, "host.hostname=" + room.host, "vnet", *["vnet.interface=%s1" % room.cable] * net, "persist",
         "enforce_statfs=2", "children.max=0", "securelevel=3", "allow.noset_hostname", "allow.noraw_sockets", "allow.nochflags", "allow.nomount",
         "sysvshm=disable", "sysvsem=disable", "sysvmsg=disable")
    seen = must("/sbin/ifconfig", "-j", room.jail, "-l").split()
    if sorted(seen) != sorted(["lo0"] + [room.cable + "1"] * net):
        raise OSError("it would see other network cards of this computer: " + " ".join(seen))
    connect()
    restrain(look, room)


def restrain(look, room):
    """So that the desktop stays quick whatever is built: one processor core and 40 % of the memory are never the room's. A courtesy, not a fence: without it the room still opens."""
    def number(name):
        text = look("/sbin/sysctl", "-n", name)[1].strip()
        return int(text) if text.isdigit() else 0
    cores = number("hw.ncpu")
    if cores >= 4:
        look("/usr/bin/cpuset", "-l", "1-%d" % (cores - 1), "-j", room.jail)
    if number("kern.racct.enable") == 1:               # only after a restart with LIMITS in the loader's settings
        look("/usr/bin/rctl", "-a", "jail:%s:memoryuse:sigkill=%d" % (room.jail, number("hw.physmem") * 6 // 10))


def close(look, room):
    """End the jail with everything in it, and take the shown folders away again."""
    if look("/usr/sbin/jls", "-j", room.jail, "jid")[0] == 0:
        look("/usr/sbin/jail", "-R", room.jail)
    unplug(look, room)
    look("/usr/bin/rctl", "-r", "jail:" + room.jail)
    for _ in range(20):
        # not a project's own dataset: that is part of the room, like its folders
        left = [os.path.normpath(p) for p, kind in re.findall(r"^\S+\s+(%s/\S+)\s+(\S+)" % room.top, look("/sbin/mount", "-p")[1], re.M) if kind != "zfs"]
        if not left:
            return
        for path in sorted(left, key=len, reverse=True):
            look("/sbin/umount", "-f", path)
        time.sleep(0.1)
    raise OSError("the folders shown in %s could not be taken away" % room.top)
