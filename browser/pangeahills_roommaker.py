# SPDX-License-Identifier: BSD-2-Clause
"""Makes a room with Debian in it, and puts a browser there (pangeahills_edge.py runs it afterwards). Used by install.py, as root.
Also what an installer needs for any file it writes: a record of it, and a copy of what was there before (Place)."""
import hashlib, json, os, pwd, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True               # as root this would leave files in the source folder
import pangeahills_room as space
import pangeahills_edge as edge              # after pangeahills_room: it would otherwise take the installed one, which may be older
if edge.LIB in sys.path:
    sys.path.remove(edge.LIB)

LIBEXEC = "/usr/local/libexec/pangeahillsbsd"
PF = "/etc/pf.conf"
RECORD = "/var/db/pangeahillsbsd/actions.json"
KEPT = "/var/db/pangeahillsbsd/kept"

# The polkit package's own file says "session include system", and that has pam_xdg: it makes a file in /var/run/xdg/root for every session, a hundred at most, and takes
# one away when a session is closed. pkexec never closes one. So call 101 since the last start, and every one after it, killed pkexec ("Too many sessions" is something
# said, and pkexec aborts when a module says anything; seen 2026-12-23). PAM looks here before it looks in /usr/local/etc/pam.d.
PAM = "/etc/pam.d/polkit-1"
PAM_TEXT = """# From PangeaHillsBSD: as the polkit package has it, but without a session, because pkexec never closes one and pam_xdg allows a hundred
auth       include      system
account    include      system
password   include      system
session    required     pam_permit.so
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Place:
    """The system below one folder, with a record of what was written there."""
    def __init__(self, into):
        self.into = into.rstrip("/")
        try:
            with open(self.real(RECORD), encoding="utf-8") as f:
                self.record = json.load(f)
        except FileNotFoundError:
            self.record = {}

    def real(self, path):
        return self.into + path

    def there(self, path):
        """The file's content, None when there is none."""
        if os.path.islink(self.real(path)):
            raise SystemExit("%s is a link; look at it first. Nothing more was done." % path)
        try:
            with open(self.real(path), "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def ours(self, path):
        data = self.there(path)
        return data is not None and digest(data) == self.record.get(path, {}).get("sha256")

    def write(self, path, data, mode):
        folder = os.path.dirname(self.real(path))
        os.makedirs(folder, 0o755, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            os.fchmod(f.fileno(), mode)
            if os.geteuid() == 0:
                os.fchown(f.fileno(), 0, 0)
        os.replace(tmp, self.real(path))

    def save(self):
        self.write(RECORD, (json.dumps(self.record, indent=1) + "\n").encode(), 0o644)

    def put(self, path, text, mode):
        """Write one file. What was there and is not ours is kept first, and the record is saved before the change."""
        entry = dict(self.record.get(path, {"kept": None}))
        old = self.there(path)
        if old == text.encode() and self.ours(path) and os.stat(self.real(path)).st_mode & 0o777 == mode:
            return                                     # it is there as it should be: nothing to write, nothing to say
        if old is not None and not self.ours(path):
            entry["kept"] = "%s/%s.%s" % (KEPT, os.path.basename(path), digest(old)[:12])
            self.write(entry["kept"], old, 0o600)
            entry["kept_mode"] = os.stat(self.real(path)).st_mode & 0o777
            print("kept a copy of the earlier %s in %s" % (path, entry["kept"]))
        entry["sha256"] = digest(text.encode())
        self.record[path] = entry
        self.save()
        self.write(path, text.encode(), mode)
        print("wrote " + path)

    def take(self, path):
        """Take one file away. One that was changed since is kept, not lost."""
        entry = self.record.get(path)
        if not entry:
            return
        now = self.there(path)
        if now is not None and not self.ours(path):
            copy = "%s/%s.%s" % (KEPT, os.path.basename(path), digest(now)[:12])
            self.write(copy, now, 0o600)
            print("%s was changed after it was installed; kept a copy in %s" % (path, copy))
        if entry["kept"]:
            self.write(path, self.there(entry["kept"]), entry["kept_mode"])
            print("put back the earlier " + path)
        elif now is not None:
            os.remove(self.real(path))
            print("removed " + path)
        del self.record[path]
        self.save()


def sh(*argv, fine=False, **kw):
    r = subprocess.run(argv, **kw or {"stdin": subprocess.DEVNULL}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode and not fine:
        raise SystemExit("%s\n%s\nNothing after this was done. To take back what was: install.py powers-undo" % (" ".join(argv), r.stdout.strip()))
    return r.returncode, r.stdout


def pool_of():
    return sh("/sbin/zfs", "list", "-H", "-o", "name", "/")[1].split("/")[0].strip()


DEBOOTSTRAP = "/usr/local/sbin/debootstrap"
KEYS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keys", "debian-archive-keyring.pgp")      # from Debian's package debian-archive-keyring 2025.1
KEYS_ARE = "506b815cbb32d9b6066b4a2aa524071e071761e7e7f68c3ac74f3061ba852017"
DEBIAN, MIRROR = "trixie", "http://deb.debian.org/debian"         # plain http is how Debian does it: what counts is the signature on the lists


def look_(*argv, **kw):
    env = kw.pop("env", None)
    r = subprocess.run(argv, **({} if "input" in kw else {"stdin": subprocess.DEVNULL}), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", cwd="/",
                       env=env or {"PATH": "/sbin:/bin:/usr/sbin:/usr/bin:/usr/local/sbin:/usr/local/bin", "HOME": "/root", "LANG": "C.UTF-8"}, timeout=kw.pop("timeout", 1800), **kw)
    return r.returncode, r.stdout


def linux_fetched(top):
    """(done, what it said). FreeBSD's debootstrap asks for "gpgv2" before it begins and then uses "gpgv", the name GnuPG has here: a folder of root's with that one name in it."""
    names = tempfile.mkdtemp(prefix="pangeahills-names-")
    os.symlink("/usr/local/bin/gpgv", names + "/gpgv2")
    try:
        code, out = look_(DEBOOTSTRAP, "--foreign", "--arch=amd64", "--variant=minbase", "--keyring=" + KEYS, "--include=ca-certificates", DEBIAN, top, MIRROR,
                          env={"PATH": "/sbin:/bin:/usr/sbin:/usr/bin:/usr/local/sbin:/usr/local/bin:" + names, "HOME": "/root", "LANG": "C.UTF-8"})
    finally:
        os.remove(names + "/gpgv2")
        os.rmdir(names)
    return code == 0 and "Valid Release signature" in out and os.path.isfile(top + "/debootstrap/debootstrap"), out


def linux_mended(top):
    """Two things FreeBSD's debootstrap leaves that Debian's side of it cannot use; plain files that this computer wrote, for nothing of Debian has run yet.
    The lists are named with FreeBSD's sed, which keeps the "http://" that Debian's takes off, and the copied functions call two programs by their FreeBSD names."""
    lists = top + "/var/lib/apt/lists"
    for name in os.listdir(lists):
        bare = re.sub(r"^[a-z]+:__", "", name)
        if bare != name and not os.path.islink(lists + "/" + name) and os.path.isfile(lists + "/" + name) and not os.path.lexists(lists + "/" + bare):
            os.rename(lists + "/" + name, lists + "/" + bare)
    path = top + "/debootstrap/functions"
    with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), encoding="utf-8") as f:
        text = f.read()
    with open(os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW), "w", encoding="utf-8") as f:
        f.write(text.replace("pcre2grep ", "grep -E ").replace("gtar ", "tar "))
    for folder in ("/dev", "/proc", "/sys", "/tmp"):
        os.makedirs(top + folder, 0o755, exist_ok=True)
    os.chmod(top + "/tmp", 0o1777)


def linux_furnished(room, who, called="Room"):
    """After Debian made its list of users: ours in it, a home, name servers, and the mark that the room is ready."""
    top = room.top
    for name, line in (("passwd", "%s:x:%d:%d:%s:%s:/bin/sh\n" % (room.user, who.pw_uid, who.pw_gid, called, room.home)), ("group", "%s:x:%d:\n" % (room.user, who.pw_gid))):
        with open(os.open(top + "/etc/" + name, os.O_RDWR | os.O_NOFOLLOW), "r+", encoding="utf-8") as f:
            if not any(row.startswith(room.user + ":") for row in f):
                f.write(line)
    os.makedirs(top + "/home", 0o755, exist_ok=True)
    if not os.path.isdir(top + room.home):
        os.mkdir(top + room.home, 0o700)
        os.chown(top + room.home, who.pw_uid, who.pw_gid)
    for name, text in (("resolv.conf", "# not the home network's name servers: they cannot be reached from here\nnameserver 1.1.1.1\nnameserver 9.9.9.9\n"),
                       ("hosts", "127.0.0.1 localhost %s\n::1 localhost\n" % room.host), (space.LINUX_READY[5:], "Debian %s, set up by PangeaHillsBSD\n" % DEBIAN)):
        if os.path.islink(top + "/etc/" + name):
            os.remove(top + "/etc/" + name)
        with open(top + "/etc/" + name, "w", encoding="utf-8") as f:
            f.write(text)


def debian_room(room, who, quota, called, wrong, person="Room"):
    """Once. Whatever goes wrong here leaves no half room behind, and everything else as it is: the workshop does not need this one.
    wrong(look): what is not right with the finished room, "". True when the room is there afterwards."""
    pool = pool_of()
    name = pool + room.top
    if os.path.isfile(room.top + space.LINUX_READY):
        return True
    if not os.path.exists(DEBOOTSTRAP):
        print("no %s yet: it needs FreeBSD's debootstrap once (pkg install debootstrap); then run this again" % called)
        return False
    with open(KEYS, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != KEYS_ARE:
            print("no %s: %s is not the file of Debian's keys that this was written with" % (called, KEYS))
            return False
    if not sh("/sbin/zfs", "list", name, fine=True)[0]:
        print("no %s: %s is there, but was never finished. Look at it, delete it with  zfs destroy -r %s  and run this again" % (called, room.top, name))
        return False
    sh("/sbin/zfs", "create", "-o", "mountpoint=" + room.top, "-o", "quota=" + quota, "-o", "setuid=off", "-o", "pangeahills:backup=no", name)
    print("making the %s %s: fetching Debian 13, which takes a minute or two" % (called, room.top), flush=True)

    def look(*argv, **kw):
        return look_(*argv, **kw)
    why = ""
    try:
        done, out = linux_fetched(room.top)
        if not done:
            why = "Debian could not be fetched and checked: " + out.strip()[-400:]
        else:
            linux_mended(room.top)
            try:                                       # container=lxc: debootstrap would test the room by making a device, which a jail may not; said like this it knows that devices are there
                space.open_linux(look, room, net=False)
                code, out = look("/usr/sbin/jexec", room.jail, "/usr/bin/env", "-i", space.LINUX_PATHS, "HOME=/root", "LANG=C.UTF-8", "container=lxc", "/bin/bash", "-c",
                                 "/bin/bash /debootstrap/debootstrap --second-stage 2>&1 | tail -n 6; test ! -e /debootstrap")
            finally:
                space.close(look, room)
            if code:
                why = "Debian could not set itself up in the jail: " + out.strip()[-400:]
            else:
                linux_furnished(room, who, person)
                why = wrong(look)
    except (OSError, subprocess.TimeoutExpired) as e:
        why = str(e)
    if why:
        for _ in range(15):                            # a jail that has just ended holds its folder for a moment longer
            if not sh("/sbin/zfs", "destroy", "-r", name, fine=True)[0]:
                break
            time.sleep(1)
        print("NO %s was made: %s\nEverything else is as it should be." % (called, why))
        return False
    print("made the %s %s: Debian 13, at most %sB" % (called, room.top, quota))
    return True


# ---- Microsoft Edge in a room of its own (pangeahills_edge.py) ---------------------------------------------
# Edge comes from Microsoft's own package lists, which apt checks against Microsoft's key before it takes anything; the key is the file below,
# fetched from https://packages.microsoft.com/keys/microsoft.asc on 2026-12-28 (BC52 8686 B50D 79E3 39D3 721C EB3E 94AD BE12 29CF, the one
# that signs the lists of the edge repository). Debian's own packages are checked against Debian's keys, as in the Linux room.
EDGE_KEY = os.path.join(HERE, "keys", "microsoft.asc")
EDGE_KEY_IS = "2fa9c05d591a1582a9aba276272478c262e95ad00acf60eaee1644d93941e3c6"
EDGE_SOURCES = {"/etc/apt/sources.list": "deb http://deb.debian.org/debian trixie main\ndeb http://deb.debian.org/debian trixie-updates main\ndeb http://security.debian.org/debian-security trixie-security main\n",
                # named and written as Edge's own package would write it, so that the package leaves it alone and apt never finds the place named twice
                "/etc/apt/sources.list.d/microsoft-edge.list": "deb [arch=amd64] https://packages.microsoft.com/repos/edge/ stable main\n"}
# systemd cannot set itself up in a jail under the Linux layer (it wants a lock on /etc/passwd that is not there: seen 2026-12-28), and nothing here needs it.
# A library for settings asks for "a session bus", for which apt would take the one that brings systemd; dbus-x11 below is the other, and this keeps apt from ever choosing the first.
EDGE_PINS = "Package: systemd systemd-sysv libpam-systemd dbus-user-session\nPin: release *\nPin-Priority: -1\n"
# The browser, letters for the world's writing, and what it draws and sounds with. Nothing else is asked for; apt adds what these need.
EDGE_PACKAGES = ("microsoft-edge-stable", "fonts-liberation", "fonts-dejavu-core", "fonts-noto-core", "fonts-noto-cjk", "fonts-noto-color-emoji", "libpulse0", "libegl1", "libgles2", "libvulkan1", "ca-certificates", "dbus-x11")
EDGE_INSTALL = """export DEBIAN_FRONTEND=noninteractive
apt-get update 2>&1 | tail -n 8
apt-get install -y --no-install-recommends -- %s 2>&1 | tail -n 30; code=$?
apt-get clean
exit $code
""" % " ".join(EDGE_PACKAGES)
# What the person cannot change from inside the browser. No background mode: when the last window closes Edge ends, and the room with it.
# Drawing without the graphics card: the Linux layer has no driver for it in the room, and Edge would only try and fall back.
EDGE_POLICY = {"BackgroundModeEnabled": False, "StartupBoostEnabled": False, "HardwareAccelerationModeEnabled": False, "DefaultBrowserSettingEnabled": False,
               "DownloadDirectory": space.EDGE.home + "/Downloads"}
EDGE_ENTRY = "/usr/local/share/applications/microsoft-edge.desktop"
START = """#!/bin/sh
# Written by PangeaHillsBSD (install.py system). Microsoft Edge in its own room; see pangeahills-edge-root.
if [ "${1:-}" = update ]; then
    exec /usr/local/bin/pkexec --disable-internal-agent /usr/local/libexec/pangeahillsbsd/pangeahills-edge-root update
fi
if [ -z "${XDG_RUNTIME_DIR:-}" ] || [ -z "${WAYLAND_DISPLAY:-}" ]; then
    echo "pangeahills-edge: this is started from the desktop (a Wayland session)" >&2
    exit 1
fi
exec /usr/local/bin/pkexec --disable-internal-agent /usr/local/libexec/pangeahillsbsd/pangeahills-edge-root start "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" "${1:-}"
"""
EDGE_START = START

# ---- Google Chrome, the same way, in another room ---------------------------------------------------------
# Chrome comes from Google's own package lists. Their key is the file below, fetched from https://dl.google.com/linux/linux_signing_key.pub on
# 2026-12-28 (EB4C 1BFD 4F04 2F6D DDCC EC91 7721 F63B D38B 4796, as https://www.google.com/linuxrepositories/ names it). Google signs with a
# part of it that they replace every year or so; Chrome's own package brings the newer ones (/etc/apt/trusted.gpg.d/google-chrome.gpg), so
# a room that is kept up to date keeps trusting, and this file only has to hold on the day the room is made.
CHROME_KEY = os.path.join(HERE, "keys", "google.asc")
CHROME_KEY_IS = "54dea5f6c2a26091578cf52a999cebc6b64df478d37ad4dce96376b711e3b27c"
# The list is named and written as Chrome's own package writes it, so that apt never finds the place named twice.
CHROME_SOURCES = {"/etc/apt/sources.list": EDGE_SOURCES["/etc/apt/sources.list"],
                  "/etc/apt/sources.list.d/google-chrome.list": "deb [arch=amd64] https://dl.google.com/linux/chrome/deb/ stable main\n"}
CHROME_PACKAGES = ("google-chrome-stable",) + EDGE_PACKAGES[1:]
CHROME_POLICY = {"BackgroundModeEnabled": False, "HardwareAccelerationModeEnabled": False, "DefaultBrowserSettingEnabled": False, "DownloadDirectory": space.CHROME.home + "/Downloads"}
CHROME_ENTRY = "/usr/local/share/applications/google-chrome.desktop"
CHROME_START = START.replace("Microsoft Edge", "Google Chrome").replace("edge", "chrome")
# What differs between the two, for what is written below once.
Maker = __import__("collections").namedtuple("Maker", "kind key_file key_is key_as whose sources packages policy policy_at entry icon window")
MAKERS = {"edge": Maker(edge.EDGE, EDGE_KEY, EDGE_KEY_IS, "microsoft.asc", "Microsoft", EDGE_SOURCES, EDGE_PACKAGES, EDGE_POLICY, "/etc/opt/edge/policies/managed/pangeahills.json",
                        EDGE_ENTRY, "/opt/microsoft/msedge/product_logo_256.png", "microsoft-edge"),
          "chrome": Maker(edge.CHROME, CHROME_KEY, CHROME_KEY_IS, "google.asc", "Google", CHROME_SOURCES, CHROME_PACKAGES, CHROME_POLICY, "/etc/opt/chrome/policies/managed/pangeahills.json",
                          CHROME_ENTRY, "/opt/google/chrome/product_logo_256.png", "google-chrome")}


def edge_entry(which="edge"):
    m = MAKERS[which]
    return """[Desktop Entry]
Type=Application
Name=%s
GenericName=Web Browser
Comment=%s for Linux, in a room of its own (PangeaHillsBSD)
Exec=/usr/local/bin/pangeahills-%s %%U
Icon=%s%s
Terminal=false
Categories=Network;WebBrowser;
MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;
StartupWMClass=%s
StartupNotify=true
""" % (m.kind.full, m.kind.full, m.kind.key, m.kind.room.top, m.icon, m.window)


def edge_written(top, which="edge"):
    """What root writes into the room before Debian's apt runs there: where the packages come from, the maker's key, and what the browser may not change."""
    m = MAKERS[which]
    with open(m.key_file, "rb") as f:
        key = f.read()
    if hashlib.sha256(key).hexdigest() != m.key_is:
        raise OSError("%s is not the file of %s's key that this was written with" % (m.key_file, m.whose))
    texts = {**{path: text.encode() for path, text in m.sources.items()}, "/etc/apt/trusted.gpg.d/" + m.key_as: key, "/etc/apt/preferences.d/no-systemd": EDGE_PINS.encode(),
             m.policy_at: (json.dumps(m.policy, indent=1) + "\n").encode()}
    for path, data in texts.items():
        at = top
        for part in os.path.dirname(path).strip("/").split("/"):      # every folder on the way is root's and no link: Debian made them, nobody else was in here yet
            at += "/" + part
            if os.path.islink(at):
                raise OSError("%s is a link" % at)
            if not os.path.isdir(at):
                os.mkdir(at, 0o755)
        if os.path.islink(top + path):
            os.remove(top + path)
        with open(os.open(top + path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644), "wb") as f:
            f.write(data)


NOTES = "compat.linux.debug"


class hushed:
    """While a room is made, FreeBSD's Linux layer says nothing on the console: Debian's own tools ask it for things it does not have (statx flags, fsopen, splice,
    prctl options), go another way, and each asking is a line there, a screenful of them, that looks like trouble and is none.
    The same switch carries what the layer says about seccomp, which pangeahills-linux-log reads: so only when no Linux program runs yet, and put back whatever happens."""
    def __enter__(self):
        self.was = None
        sh("/sbin/kldload", "-n", "linux64", fine=True)                # the room loads it anyway; before it there is no such switch
        code, out = sh("/sbin/sysctl", "-n", NOTES, fine=True)
        if code or not out.strip().isdigit() or out.strip() == "0":
            return self
        if any(line.startswith("Linux") for line in sh("/bin/ps", "-ax", "-o", "emul=", fine=True)[1].splitlines()):
            print("(lines on the console that begin with \"linux:\" are Debian's tools asking FreeBSD for what it does not have; they go another way, nothing is wrong)", flush=True)
            return self
        if not sh("/sbin/sysctl", NOTES + "=0", fine=True)[0]:
            self.was = out.strip()
        return self

    def __exit__(self, *_):
        if self.was is not None:
            sh("/sbin/sysctl", "%s=%s" % (NOTES, self.was), fine=True)
        return False


def settings(there, user):
    """The browser's settings file for `user`. What its person chose since (sound, jit) is kept when this runs again."""
    chosen = {"sound": True, "jit": False}
    try:
        was = json.loads(there.decode()) if there else {}
    except (ValueError, UnicodeDecodeError):
        was = {}
    if isinstance(was, dict):
        chosen.update({k: was[k] for k in chosen if isinstance(was.get(k), bool)})
    return {"user": user, **chosen}


def make_edge(place, user, which="edge"):
    """The room, the browser in it, and the entry in the menu. Run again it only brings the browser and Debian up to date."""
    m = MAKERS[which]
    edge.choose(m.kind)                                # its room, its lock, its files
    try:
        with hushed():
            return make_browser(place, user, m)
    except SystemExit as e:                            # written about Edge, said about the one this is
        raise SystemExit(edge.w(str(e))) from None


def make_browser(place, user, m):
    full = m.kind.full
    who = pwd.getpwnam(user)
    if who.pw_uid == 0 or not os.path.isdir(who.pw_dir):
        raise SystemExit("the Edge room is for a person with a home folder, not for %s" % user)
    if who.pw_gid == 0:                                # root's group in Debian; the room would refuse to start anything under it
        raise SystemExit("the Edge room is for a person with a group of their own: %s has wheel as the first group (pw usermod %s -g %s, after pw groupadd %s)" % (user, user, user, user))
    room = m.kind.room
    # the firewall's rules name each room's cable; one that came with a newer PangeaHillsBSD is in them only after install.py system ran again
    if not place.ours(LIBEXEC + "/pangeahills-%s-root" % m.kind.key) or not place.ours(PF) or 'anchor "pangeahillsbsd/%s" all' % room.cable not in sh("/sbin/pfctl", "-s", "rules", fine=True)[1]:
        raise SystemExit("the programs and the firewall come first: install.py system")

    def look(*argv, **kw):
        return look_(*argv, **kw)
    if edge.take() is None:
        raise SystemExit("Edge is running: close its windows first")
    if not debian_room(room, who, room.quota, m.kind.name + " room", lambda look: "", m.kind.name):
        return
    had = os.path.exists(edge.STAMP)                   # it was put in before: this run only brings it and Debian up to date
    print(("bringing %s and the Debian in its room up to date" if had else "putting %s into the room: Debian fetches it and what it needs, which takes a few minutes") % full, flush=True)
    try:
        space.close(look, room)
        edge_written(room.top, m.kind.key)
        try:
            space.open_linux(look, room, net=True)
            code, out = look(*edge.as_root(EDGE_INSTALL.replace(" ".join(EDGE_PACKAGES), " ".join(m.packages))), timeout=3000)
        finally:
            space.close(look, room)
    except (OSError, subprocess.TimeoutExpired) as e:
        code, out = 1, str(e)
    if code:
        raise SystemExit("Edge could NOT be put into the room: %s\nThe room is kept; run this again when the cause is gone." % out.strip()[-1500:])
    os.makedirs(os.path.dirname(edge.STAMP), 0o755, exist_ok=True)
    with open(edge.STAMP, "w", encoding="utf-8") as f:
        f.write("%d\n" % time.time())
    place.put(edge.CONF, json.dumps(settings(place.there(edge.CONF), user), indent=1) + "\n", 0o644)
    place.put(m.entry, edge_entry(m.kind.key), 0o644)
    wrong = edge.missing(who)
    if wrong:
        raise SystemExit("not finished: %s" % wrong)
    if had:
        print("Done: %s is up to date, and in the menu for %s as before." % (full, user))
    else:
        print("Done: %s is in the menu, for %s. Prove it on the desktop, in Konsole:  python3.12 %s/try_%s.py" % (full, user, os.path.basename(HERE), m.kind.key))
