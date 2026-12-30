#!/usr/local/bin/python3.12 -IBS
# SPDX-License-Identifier: BSD-2-Clause
"""Microsoft Edge for Linux, in a room of its own. Started through pkexec by /usr/local/bin/pangeahills-edge.
Google Chrome for Linux likewise, in another room: this same file, installed a second time as pangeahills-chrome-root and started by
/usr/local/bin/pangeahills-chrome. Which of the two it is, it takes from its own name (choose() below); everything said of Edge here holds for both.

    pangeahills-edge-root start SOCKET [ADDRESS]     the browser, on the screen whose Wayland socket this is
    pangeahills-edge-root update                     the newest Edge and Debian's fixes, from their signed lists
    pangeahills-edge-root try SOCKET SCRIPT          a test script in the room as the browser would be (try_edge.py; asks for the password)
    pangeahills-edge-root trace                      one start without a window, every system call written down (asks for the password)

Edge is built for Linux and runs through FreeBSD's Linux layer, which has neither seccomp nor Linux namespaces: the browser's own
sandbox cannot work, and everyone who runs it on FreeBSD switches that off (--no-sandbox). What a page that breaks out of the browser
could then reach is the whole account of the person. Here it is a jail (pangeahills_space.EDGE) instead:

  - Debian 13 and Edge, nothing of this computer's files; the person's Downloads folder is the one thing shown, without programs running from it
  - the internet through a cable of its own; the home network, Tailscale and this computer itself are closed by the firewall
  - of the desktop only the Wayland socket (a Wayland program sees no other window and no key typed elsewhere; X11 is not shown, for it would)
    and, when wanted, the sound socket
  - no setuid program works in it, and when the last window closes everything in it is ended

The jail alone does NOT give back the fence inside the browser: one page's process would not be kept from the browser's own data. For that
PangeaHillsBSD has a Linux layer of its own (linux-sandbox/ in the repository: seccomp filters and the namespaces Chromium asks for). Where it is
loaded (fenced() below), Edge runs with its own sandbox, in the jail; where it is not (FreeBSD's kernel was updated and the layer not yet built
again, say), Edge still starts, with --no-sandbox and the jail alone, and the log says so. Either way the browser is kept up to date (update; by
itself after the last window closed when a day has passed, and before a start when it has been days) and runs without the compiler for scripts unless asked.
Whoever calls this is not trusted: the socket must be the caller's own, the address is checked, and only the person the room was made for may call.
"""
import collections, fcntl, json, os, pwd, re, signal, socket as socket_, stat, subprocess, sys, time

LIB = "/usr/local/libexec/pangeahillsbsd"
sys.path.insert(0, LIB)
import pangeahills_room as space

# key: in the names of its files and of its helper; name, full: as people say it; bin: in Debian
Kind = collections.namedtuple("Kind", "key name full room bin")
EDGE = Kind("edge", "Edge", "Microsoft Edge", space.EDGE, "/usr/bin/microsoft-edge-stable")
CHROME = Kind("chrome", "Chrome", "Google Chrome", space.CHROME, "/usr/bin/google-chrome-stable")
KINDS = {k.key: k for k in (EDGE, CHROME)}


def choose(kind):
    """Which browser this is, from here on: its room and its own files. install.py calls it too, for the one it is putting in."""
    global KIND, ROOM, BIN, CONF, LOCK, LOG, STAMP, TRACE
    KIND, ROOM, BIN = kind, kind.room, kind.bin
    CONF = "/usr/local/etc/pangeahillsbsd/%s.json" % kind.key      # root's; written by install.py edge (or chrome): {"user": NAME, "sound": true, "jit": false}
    LOCK = "/var/run/pangeahillsbsd/" + kind.key
    LOG = "/var/log/pangeahillsbsd/%s.log" % kind.key
    STAMP = "/var/db/pangeahillsbsd/%s-updated" % kind.key         # when update last ran to its end
    # For finding out why it ends: one start without a window, with every system call it and its helpers make written down by FreeBSD's ktrace.
    TRACE = "/var/log/pangeahillsbsd/%s-trace" % kind.key


def w(text):
    """A sentence written about Edge, for the browser this is."""
    return text if KIND is EDGE else text.replace("Microsoft Edge", KIND.full).replace("Edge", KIND.name).replace("edge", KIND.key)


choose(CHROME if "chrome" in os.path.basename(__file__) else EDGE)
STALE, TOO_OLD = 20 * 3600, 3 * 86400    # looked for after the last window closed when a day has passed; before the start only when it has been days
ENV = {"PATH": "/sbin:/bin:/usr/sbin:/usr/bin:/usr/local/sbin:/usr/local/bin", "HOME": "/root", "LANG": "C.UTF-8"}
RUNTIME = "/run/user/%d"
# wayland: X11 is not there. basic: no keyring service is in the room.
# no /dev/shm: with it Edge ended at once here; its files for shared memory go to /tmp then.
FLAGS = ("--disable-dev-shm-usage", "--ozone-platform=wayland", "--password-store=basic", "--no-first-run", "--no-default-browser-check")
OPEN = "--no-sandbox"                    # only where fenced() says no; without it Edge ends at once there
# What Edge's own sandbox stands on: PangeaHillsBSD's Linux layer says it is there, and a program without rights may shut itself into an empty folder
# while it holds folders open (Chromium does: chroot into a folder of /proc that is gone a moment later). linux-sandbox/ sets all three at the start.
FENCED = (("compat.linux.sandbox", "1"), ("security.bsd.unprivileged_chroot", "1"), ("kern.chroot_allow_open_directories", "2"))
LAYER_STATUS = ("/usr/sbin/service", "pangeahills_linux", "onestatus")
SOCKET = re.compile(r"/(?:var/run/xdg/[a-z_][a-z0-9_-]{0,31}|var/run/user/[0-9]{1,10}|tmp/runtime-[a-z_][a-z0-9_-]{0,31})/wayland-[0-9]{1,3}", re.ASCII)
ADDRESS = re.compile(r"https?://[A-Za-z0-9][^\s\"'<>\\^`{|}]{0,2000}", re.ASCII)
PACKED = re.compile(r"[A-Za-z0-9+/]{2,30000}={0,2}", re.ASCII)
DEBIAN_PATHS = "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# Debian's fixes and the newest Edge; the lists are signed by Debian and by Microsoft, and apt takes nothing whose signature does not hold.
UPDATE = """export DEBIAN_FRONTEND=noninteractive
apt-get update 2>&1 | tail -n 8
apt-get -y --no-install-recommends -o Dpkg::Options::=--force-confold dist-upgrade 2>&1 | tail -n 25; code=$?
apt-get clean
exit $code
"""


class Stop(Exception):
    """Something is not right; the text is for the person. Written about Edge, said about the browser this is."""
    def __init__(self, text):
        super().__init__(w(text))


def look(*argv, timeout=600, **kw):
    try:
        r = subprocess.run(argv, **({} if "input" in kw else {"stdin": subprocess.DEVNULL}), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           errors="replace", env=kw.pop("env", ENV), cwd="/", timeout=timeout, start_new_session=True, **kw)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def settings(path=CONF):
    """Who the room was made for, and what they chose. Only a file that is root's own counts."""
    try:
        state = os.lstat(path)
        with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), encoding="utf-8") as f:
            read = json.load(f)
    except (OSError, ValueError):
        raise Stop("there is no Edge room on this computer (install.py edge makes one)")
    if state.st_uid != 0 or state.st_mode & 0o022 or not isinstance(read, dict) or not isinstance(read.get("user"), str):
        raise Stop("%s is not as install.py wrote it" % path)
    try:
        who = pwd.getpwnam(read["user"])
    except KeyError:
        raise Stop("the Edge room was made for %s, who is not a user of this computer any more" % read["user"])
    if who.pw_uid == 0:
        raise Stop("the Edge room is not for root")
    return who, {"sound": read.get("sound", True) is True, "jit": read.get("jit", False) is True}


def missing(who):
    """What is wrong with the room itself, "" when nothing is."""
    top = ROOM.top
    if not os.path.isfile(top + space.LINUX_READY) or os.path.islink(top + space.LINUX_READY):
        return w("there is no Edge room on this computer (install.py edge makes one)")
    if os.lstat(top).st_uid != 0 or os.lstat(top).st_mode & 0o022:
        return "%s is not root's own" % top
    home = top + ROOM.home
    if os.path.islink(home) or not os.path.isdir(home) or os.lstat(home).st_uid != who.pw_uid:
        return "%s is not the home of the person the room was made for" % home
    if not os.path.isfile(top + BIN) and not os.path.islink(top + BIN):
        return w("Edge is not installed in the room (install.py edge)")
    if "Status: Enabled" not in look("/sbin/pfctl", "-s", "info")[1]:
        return "the firewall is off"
    rules = [r.strip() for r in look("/sbin/pfctl", "-s", "rules")[1].splitlines()]
    end = ROOM.cable + "0"
    for rule in ("block return in quick on %s inet from any to <pangeahills_lab>" % end, "block return in quick on %s inet from any to (self)" % end, 'anchor "pangeahillsbsd/%s" all' % ROOM.cable,
                 "block drop in quick on %s all" % end, "block drop out quick on %s all" % end):
        if rule not in rules:
            return w("the firewall does not know the Edge room's cable (install.py system writes its rules)")
    if set(look("/sbin/pfctl", "-t", "pangeahills_lab", "-T", "show")[1].split()) != set(space.LAB):
        return "the firewall's list of the home network is not as it should be"
    return ""


def session(path, who):
    """The Wayland socket of the caller's own session, or Stop. The way to it is root's or the person's, and nothing on it is a link."""
    if not isinstance(path, str) or not SOCKET.fullmatch(path):
        raise Stop("this is not the socket of a Wayland session")
    at = ""
    for part in path.strip("/").split("/"):
        at += "/" + part
        try:
            state = os.lstat(at)
        except OSError:
            raise Stop("there is no Wayland session at " + path)
        if stat.S_ISLNK(state.st_mode) or state.st_uid not in (0, who.pw_uid):
            raise Stop("the way to the Wayland socket is not the person's own")
    if not stat.S_ISSOCK(state.st_mode) or state.st_uid != who.pw_uid:
        raise Stop("this is not the person's own Wayland socket")
    return path


def own_folder(path, who):
    """A folder of the person's that is no link, or ""."""
    try:
        state = os.lstat(path)
    except OSError:
        return ""
    return path if stat.S_ISDIR(state.st_mode) and state.st_uid == who.pw_uid else ""


def furnishing(who, socket, sound):
    """What open_linux is to show in the room besides Debian: a folder for the session's sockets that is gone afterwards, the Wayland socket in it,
    the sound socket when wanted, and the Downloads folder. Everything is mounted on what root has just made, never on something found there."""
    def furnish(must, top):
        run = top + RUNTIME % who.pw_uid
        os.makedirs(run, 0o755, exist_ok=True)         # /run is Debian's and root's; below it nothing is the browser's until the next line
        must("/sbin/mount", "-t", "tmpfs", "-o", "mode=700,uid=%d,gid=%d,size=64m,nosuid,noexec" % (who.pw_uid, who.pw_gid), "tmpfs", run)

        def place(name):                               # nullfs shows one socket only on another socket: so one that nobody listens on, in the folder made a line ago
            with socket_.socket(socket_.AF_UNIX) as s:
                s.bind(run + "/" + name)               # fails if something is there already
            os.chown(run + "/" + name, who.pw_uid, who.pw_gid, follow_symlinks=False)
            return run + "/" + name
        if socket:
            must("/sbin/mount", "-t", "nullfs", "-o", "rw,nosuid,noexec", socket, place("wayland-0"))
        pulse = os.path.dirname(socket) + "/pulse/native" if socket else ""
        if sound and pulse and os.path.exists(pulse) and stat.S_ISSOCK(os.lstat(pulse).st_mode) and os.lstat(pulse).st_uid == who.pw_uid and own_folder(os.path.dirname(pulse), who):
            os.mkdir(run + "/pulse", 0o700)
            os.chown(run + "/pulse", who.pw_uid, who.pw_gid)
            must("/sbin/mount", "-t", "nullfs", "-o", "rw,nosuid,noexec", pulse, place("pulse/native"))
        downloads = own_folder(who.pw_dir + "/Downloads", who) if own_folder(who.pw_dir, who) else ""
        there = top + ROOM.home + "/Downloads"
        if downloads and not os.path.islink(there):
            if not os.path.isdir(there):
                os.mkdir(there, 0o755)
                os.chown(there, who.pw_uid, who.pw_gid)
            must("/sbin/mount", "-t", "nullfs", "-o", "rw,nosuid,noexec", downloads, there)
    return furnish


def surroundings(who, sound=True):
    run = RUNTIME % who.pw_uid
    return ["/usr/bin/env", "-i", DEBIAN_PATHS, "HOME=" + ROOM.home, "USER=" + ROOM.user, "LOGNAME=" + ROOM.user, "LANG=C.UTF-8", "XDG_RUNTIME_DIR=" + run, "WAYLAND_DISPLAY=wayland-0",
            "XDG_SESSION_TYPE=wayland", "XDG_DOWNLOAD_DIR=" + ROOM.home + "/Downloads", *(["PULSE_SERVER=unix:%s/pulse/native" % run] if sound else [])]


def inside(who, argv, sound=True):
    """argv as the person, in the room. nonewprivs is set out here, before the jail is entered: FreeBSD's tool for it is not in there.
    Not jexec -u: that brings every group the person is in on this computer along, wheel among them, which is root's group in Debian.
    And not Debian's setpriv from inside: it wants Linux capabilities, which the Linux layer does not have (seen 2026-12-28). So enter() below."""
    return ["/usr/bin/limits", "-B", "-c", "0", "/usr/bin/proccontrol", "-m", "nonewprivs", "-s", "enable", sys.executable, "-IBS", os.path.abspath(__file__), "enter",
            ROOM.jail, str(who.pw_uid), str(who.pw_gid), *surroundings(who, sound), *argv]


def enter(jail, uid, gid, argv):
    """Into the jail, down to the person's number and their one group, and then the program: what jexec does, without the other groups. Never returns."""
    import ctypes
    code, out = look("/usr/sbin/jls", "-j", jail, "jid")
    if code or not out.strip().isdigit():
        raise Stop("the Edge room is not open")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.jail_attach(int(out)) != 0:
        raise OSError(ctypes.get_errno(), "the jail could not be entered")
    os.chdir("/")
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    if os.getuid() != uid or os.geteuid() != uid or os.getgid() != gid or os.getegid() != gid or [g for g in os.getgroups() if g != gid]:
        raise Stop("could not become the person alone")
    os.execv(argv[0], argv)


def fenced():
    """True when Edge can run with its own sandbox on this computer, now: the settings are right, and the layer's own start script
    (linux-sandbox/files/pangeahills_linux) finds all four of its modules in the kernel, none of them FreeBSD's."""
    return all(look("/sbin/sysctl", "-n", name) == (0, value + "\n") for name, value in FENCED) and look(*LAYER_STATUS)[0] == 0


def browser(who, chosen, address="", own=False):
    """own: with Edge's own sandbox; the room must have been opened for it (opened(..., own=True))."""
    return inside(who, [BIN, *(() if own else (OPEN,)), *FLAGS, *([] if chosen["jit"] else ["--js-flags=--jitless"]), *([address] if address else [])], chosen["sound"])


def as_root(script):
    """A script as root of the jail (apt). The jail's root cannot mount, load a module or reach this computer."""
    return ["/usr/sbin/jexec", ROOM.jail, "/usr/bin/env", "-i", DEBIAN_PATHS, "HOME=/root", "LANG=C.UTF-8", "/bin/bash", "-o", "pipefail", "-c", script]


def running():
    return look("/usr/sbin/jls", "-j", ROOM.jail, "jid")[0] == 0


def take(wait=False):
    """The lock of whoever holds the room open; None when someone else has it."""
    os.makedirs(os.path.dirname(LOCK), 0o755, exist_ok=True)
    fd = os.open(LOCK, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except OSError:
        os.close(fd)
        return None
    return fd


def stale(after=STALE):
    try:
        return time.time() - os.lstat(STAMP).st_mtime > after
    except OSError:
        return True


def updated(say=print):
    """apt in the open room. True when it ran to its end; the browser starts all the same when it did not (no internet, say)."""
    code, out = look(*as_root(UPDATE), timeout=1500)
    say(out.strip()[-1500:])
    if code == 0:
        os.makedirs(os.path.dirname(STAMP), 0o755, exist_ok=True)
        with open(STAMP, "w", encoding="utf-8") as f:
            f.write("%d\n" % time.time())
    return code == 0


def log(text):
    os.makedirs(os.path.dirname(LOG), 0o755, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))


def opened(who, chosen, socket, numbers=False, own=False):
    """numbers: see pangeahills_space.open_linux. Without Edge's own sandbox only apt gets them, in a room where no browser runs.
    own: for a browser with its own sandbox, which needs them, and the real ones."""
    wrong = missing(who)
    if wrong:
        raise Stop("the Edge room is closed: " + wrong)
    space.close(look, ROOM)                            # what an earlier one left that ended badly
    space.open_linux(look, ROOM, net=True, furnish=furnishing(who, socket, chosen["sound"]), numbers="real" if own else numbers)


def start(who, chosen, socket, address=""):
    """The browser until its last window closes; then the room is closed and nothing of it runs any more. A second start while it runs only hands the address over."""
    own = fenced()
    lock = take()
    if lock is None:                                   # it runs: Edge itself passes the address to the windows that are open, and this one ends
        if not running():
            raise Stop("the Edge room is being opened or updated just now; try again in a moment")
        return subprocess.run(browser(who, chosen, address, own), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV, cwd="/", timeout=60).returncode
    child = None

    def ended(*_):
        raise KeyboardInterrupt
    for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(number, ended)
    try:
        opened(who, chosen, socket, own=own)
        if stale(TOO_OLD):                             # not updated for days: first that, though the window comes later for it
            log(w("looking for a newer Edge before the start"))
            updated(log)
        if os.path.getsize(LOG) > 2_000_000 if os.path.exists(LOG) else False:
            os.replace(LOG, LOG + ".old")
        log("start %s, %s" % (address[:200] or "(no address)", w("with Edge's own sandbox" if own else
                              "WITHOUT Edge's own sandbox, in the jail alone: PangeaHillsBSD's Linux layer is not loaded (linux-sandbox/)")))
        with open(LOG, "ab") as out:
            child = subprocess.Popen(browser(who, chosen, address, own), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=ENV, cwd="/", start_new_session=True)
            code = child.wait()
        log("ended with %d" % code)
        if stale():                                    # now, when nobody waits for a window
            log(w("looking for a newer Edge"))
            updated(log)
        return code
    except KeyboardInterrupt:
        log("stopped from outside")
        return 0
    finally:
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(number, signal.SIG_IGN)
        space.close(look, ROOM)                        # ends the jail and everything in it, and takes the mounts away
        os.close(lock)


def update(who, chosen):
    lock = take()
    if lock is None:
        if not running():
            raise Stop("the Edge room is being opened just now; try again in a moment")
        ok = updated()                                 # into the running room: Edge asks for its restart itself, as on Linux
        return 0 if ok else 1
    try:
        opened(who, chosen, "", numbers=True)
        return 0 if updated() else 1
    finally:
        space.close(look, ROOM)
        os.close(lock)


def tried(who, chosen, socket, packed):
    """try_edge.py's script, as the person in the room, with everything shown that the browser is shown. (exit code, what it said)"""
    import base64
    script = base64.b64decode(packed, validate=True).decode("ascii")
    lock = take()
    if lock is None:
        raise Stop("Edge is running: close its windows first, then try again")
    try:
        opened(who, chosen, socket, own=fenced())
        return look(*inside(who, ["/bin/bash", "-c", script], chosen["sound"]), timeout=600)
    finally:
        space.close(look, ROOM)
        os.close(lock)


TRACED = ("mkdir -p /tmp/t && cd /tmp/t && printf '<html><body>BROCCOLIBRO</body></html>' >p.html\n"
          "%s --headless=new %s --disable-gpu --disable-dev-shm-usage --user-data-dir=/tmp/t/p --dump-dom file:///tmp/t/p.html >dom 2>/dev/null\n"
          "echo \"ended $? page $(grep -c BROCCOLIBRO dom)\"\n")


def traced(who, chosen):
    lock = take()
    if lock is None:
        raise Stop("Edge is running: close its windows first, then try again")
    own = fenced()
    try:
        opened(who, chosen, "", own=own)
        os.makedirs(os.path.dirname(TRACE), 0o755, exist_ok=True)      # root's; there already where the browser has run once
        for name in (TRACE + ".raw", TRACE + ".txt"):
            if os.path.lexists(name):
                os.remove(name)
        code, out = look("/usr/bin/ktrace", "-i", "-f", TRACE + ".raw", "-t", "cns", *inside(who, ["/bin/bash", "-c", TRACED % (BIN, "" if own else OPEN)], False), timeout=120)
        space.close(look, ROOM)
        with open(os.open(TRACE + ".txt", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "wb") as f:
            subprocess.run(["/usr/bin/kdump", "-H", "-R", "-f", TRACE + ".raw"], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=ENV, cwd="/", timeout=600)
        os.remove(TRACE + ".raw")
        return code, "%s\nwritten down in %s.txt (%d bytes)" % (out.strip()[-300:], TRACE, os.path.getsize(TRACE + ".txt"))
    finally:
        space.close(look, ROOM)
        os.close(lock)


def main(argv):
    if os.geteuid() != 0:
        print(w("this part is started by pangeahills-edge, as root"))
        return 1
    if argv[:1] == ["enter"] and len(argv) > 5 and "PKEXEC_UID" not in os.environ:      # the last step of inside(), started by this program itself
        try:
            if argv[1] != ROOM.jail or not all(re.fullmatch(r"[1-9][0-9]{0,9}", n, re.ASCII) for n in argv[2:4]) or argv[4] != "/usr/bin/env":
                raise Stop("this is not something pangeahills-edge-root does")
            enter(argv[1], int(argv[2]), int(argv[3]), argv[4:])
        except (Stop, OSError) as e:
            print(w("pangeahills-edge-root:") + " %s" % e)
            return 126
    uid = os.environ.get("PKEXEC_UID", "")
    os.environ.clear()
    os.environ.update(ENV)
    os.chdir("/")
    os.umask(0o022)
    os.closerange(3, 65536)
    try:
        who, chosen = settings()
        if not re.fullmatch(r"[0-9]{1,10}", uid, re.ASCII) or int(uid) != who.pw_uid:
            raise Stop("the Edge room on this computer is %s's" % who.pw_name)
        if argv[:1] == ["start"] and len(argv) in (2, 3) and (len(argv) == 2 or argv[2] == "" or ADDRESS.fullmatch(argv[2])):
            return start(who, chosen, session(argv[1], who), argv[2] if len(argv) == 3 else "")
        if argv == ["update"]:
            return update(who, chosen)
        if argv == ["trace"]:
            code, out = traced(who, chosen)
            print(json.dumps({"ok": code == 0, "code": code, "output": out}))
            return 0
        if argv[:1] == ["try"] and len(argv) == 3 and PACKED.fullmatch(argv[2]):
            code, out = tried(who, chosen, session(argv[1], who) if argv[1] != "-" else "", argv[2])
            print(json.dumps({"ok": code == 0, "code": code, "output": out[-12000:]}))
            return 0
        raise Stop("this is not something pangeahills-edge-root does")
    except (Stop, OSError, ValueError, subprocess.TimeoutExpired) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        try:
            log("refused: %s" % e)
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
