#!/usr/bin/env python3
"""PangeaHillsBSD's base: from FreeBSD with KDE to PangeaHillsBSD, and back.

    install.py plan              what would change; changes nothing
    sudo install.py system       the look, tools and boot menu, for the whole computer (snapshot first)
    install.py user              your own desktop; run it in a terminal inside Plasma, after `system`
    install.py user-undo         your desktop as it was
    sudo install.py system-undo  take the files of `system` away again and put back what they replaced
    install.py status            what is installed

Before `system` changes anything it makes a ZFS boot environment: `bectl activate NAME` and a restart return the
whole system to that moment. Every file that gets replaced is copied aside first, so the undo commands reverse
exactly what was done. Running a step again brings it up to date.
"""
import argparse, filecmp, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "base"))

PACKAGE = "org.pangeahillsbsd.desktop"
SHARE = "/usr/local/share"
WIDGETS = (
    "org.pangeahillsbsd.vitals", "org.pangeahillsbsd.update")
LOCALE = "en_US.UTF-8"
# Boot files are checked before they are put in place, and the switch that uses them (loader.conf.d) goes in last.
SWITCH = "boot/loader.conf.d/pangeahillsbsd.conf"
# Plasma's own settings that `user` changes. They are copied aside whole, and put back whole by `user-undo`.
SETTINGS = ("plasma-org.kde.plasma.desktop-appletsrc", "plasmashellrc", "kdeglobals", "kwinrc", "ksplashrc",
            "kscreenlockerrc", "kcminputrc", "konsolerc", "plasmarc", "plasma-localerc", "powerdevilrc",
            "kcm-about-distrorc", "kdedefaults")
NO_SLEEP = ("--file", "powerdevilrc", "--group", "AC", "--group", "SuspendAndShutdown", "--key", "AutoSuspendAction", "0")

# Three Plasma helpers that talk to X programs (tray icons of X applications, menus of GTK applications, keyboard
# accessibility). Plasma starts them in the same second as its X server; on FreeBSD they can lose that race, abort
# and leave a core file in the home folder, and nothing restarts them. These entries replace the system's own.
HELPERS = {"xembedsniproxy": 0, "gmenudbusmenuproxy": 1, "kaccess": 0}
HELPER = """[Desktop Entry]
Type=Application
Name=%(name)s (waits for the X server)
Exec=/usr/local/share/pangeahillsbsd/x-helper.sh %(name)s
StartupNotify=false
NoDisplay=true
OnlyShowIn=KDE;
X-KDE-autostart-phase=%(phase)d
X-PangeaHillsBSD=helper
"""
LOGIN_CONF = "me:\\\n\t:charset=UTF-8:\\\n\t:lang=" + LOCALE + ":\n"


class Host:
    """Everything that touches the machine goes through here, so tests can stand in for it."""
    def __init__(self, root="/", dry=False, out=print):
        self.root, self.dry, self.out = root, dry, out

    def path(self, p):
        return os.path.join(self.root, p.lstrip("/"))

    def run(self, *argv, change=False):
        """(exit status, output). A changing command is only printed in a dry run."""
        if change:
            self.out(("would run: " if self.dry else "run: ") + " ".join(argv))
            if self.dry:
                return 0, ""
        try:
            r = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        except OSError as e:
            return 127, str(e)
        if change and r.returncode:
            self.out("  failed (%d): %s" % (r.returncode, (r.stderr or r.stdout).strip()[-400:]))
        return r.returncode, r.stdout

    def is_root(self):
        return os.geteuid() == 0


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, sort_keys=True)
    os.replace(path + ".tmp", path)


def packages():
    with open(os.path.join(HERE, "base/packages.conf"), encoding="utf-8") as f:
        return [line.split("#")[0].strip() for line in f if line.split("#")[0].strip()]


def need_root(host):
    if not host.dry and not host.is_root():
        raise SystemExit("run this with sudo")


# ---- system --------------------------------------------------------------------------------------------
def system_file(host):
    return host.path("/var/db/pangeahillsbsd/system.json")


def missing(host):
    rc, out = host.run("pkg", "query", "-a", "%n")
    if rc:
        raise SystemExit("pkg did not answer: this needs FreeBSD's pkg")
    have = set(out.split())
    if "plasma6-plasma-desktop" not in have:
        raise SystemExit("KDE Plasma is not installed here; setup/desktop.sh does that part")
    return [p for p in packages() if p not in have]


def environments(host):
    rc, out = host.run("bectl", "list", "-H")
    return None if rc else [line.split("\t")[0] for line in out.splitlines() if line.strip()]


def snapshot(host, stamp):
    name = "before-pangeahillsbsd-" + stamp
    if environments(host) is None:
        raise SystemExit("no snapshot possible: this system has no ZFS boot environments. Nothing was changed.")
    if host.run("bectl", "create", name, change=True)[0] or (not host.dry and name not in environments(host)):
        raise SystemExit("the snapshot could not be made. Nothing was changed.")
    return name


def check_boot(host, tree):
    """The boot loader reads these before anything else runs, so a mistake here is the one that would hurt."""
    script = os.path.join(tree, "boot/lua/gfx-pangeahillsbsd.lua")
    test = ("local t = dofile(arg[1]); assert(#t.brand.ascii.image > 0 and #t.logo.ascii.image > 0); "
            "for _, d in pairs({t.brand, t.logo}) do for _, l in ipairs(d.ascii.image) do assert(type(l) == 'string') end; "
            "assert(d.fb.image:match('^/boot/images/pangeahillsbsd%-%a+%.png$')) end; print('fine')")
    with tempfile.NamedTemporaryFile("w", suffix=".lua") as f:
        f.write(test)
        f.flush()
        rc, out = host.run("/usr/libexec/flua", f.name, script)
    if rc or out.strip() != "fine":
        raise SystemExit("the boot menu's file did not pass its check, so nothing was installed: " + out.strip())
    for picture, size in (("brand", (375, 100)), ("logo", (240, 200))):
        with open(os.path.join(tree, "boot/images/pangeahillsbsd-%s.png" % picture), "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n" or (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")) != size:
            raise SystemExit("the boot menu's picture '%s' is not what it should be; nothing was installed" % picture)


def files(tree):
    """Every file of the tree, relative to it; the boot menu's switch last."""
    found = [os.path.relpath(os.path.join(folder, name), tree) for folder, _, names in os.walk(tree) for name in names]
    return sorted(found, key=lambda p: (p == SWITCH, p))


def put(host, tree, name, record, backups):
    """Copy one file into place, keeping what was there before us. Returns True when it changed something."""
    source, target = os.path.join(tree, name), host.path(name)
    if os.path.isfile(target) and filecmp.cmp(source, target, shallow=False):
        record.setdefault(name, {"backup": None, "found": True})
        return False
    if name not in record:                      # a second run must not take our own file for the original
        backup = None
        if os.path.lexists(target):
            backup = os.path.join(backups, name.replace("/", "__"))
            os.makedirs(backups, exist_ok=True)
            shutil.copy2(target, backup)
        record[name] = {"backup": backup, "found": False}
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(source, target + ".new")
    shutil.copymode(source, target + ".new")
    os.replace(target + ".new", target)
    return True


def remove(host, name, entry):
    target = host.path(name)
    if entry["found"]:
        return
    if entry["backup"] and os.path.exists(entry["backup"]):
        shutil.copy2(entry["backup"], target)
        return
    if os.path.exists(target):
        os.remove(target)
    folder = os.path.dirname(target)            # and the folders that were only ours
    while "pangeahills" in folder.lower().removeprefix(host.root.lower()) and os.path.isdir(folder) and not os.listdir(folder):
        os.rmdir(folder)
        folder = os.path.dirname(folder)


def system(host, stamp=None, build=None):
    need_root(host)
    want = missing(host)
    state = load(system_file(host))
    if host.dry:
        host.out("would make a snapshot (ZFS boot environment)" + (", then install: " + " ".join(want) if want else ""))
        host.out("would write PangeaHillsBSD's files; replaced (and kept aside): /etc/motd.template")
        return 0
    if not build:
        import build
    covered = os.environ.get("PANGEAHILLSBSD_SNAPSHOT")              # the installer that calls this made one a moment ago, and says what comes next
    if covered:
        host.out("snapshot: %s, made by the installer just now" % covered)
    else:
        name = snapshot(host, stamp or time.strftime("%Y%m%d-%H%M%S"))
        host.out("snapshot: %s   (to go back: sudo bectl activate %s, then restart)" % (name, name))
        state.setdefault("snapshots", []).append(name)
    state.setdefault("packages", [])
    save(system_file(host), state)
    if want:
        if host.run("pkg", "install", "-y", *want, change=True)[0]:
            raise SystemExit("the packages could not be installed; nothing else was changed")
        state["packages"] += want
        save(system_file(host), state)
    with tempfile.TemporaryDirectory() as tree:
        os.chmod(tree, 0o755)
        host.out("drawing the wallpapers (a few seconds)")
        build.tree(tree)
        check_boot(host, tree)
        record, backups = state.setdefault("files", {}), host.path("/var/db/pangeahillsbsd/backup")
        names = files(tree)
        save(system_file(host), state)
        changed = 0
        for name in names:
            changed += put(host, tree, name, record, backups)
            save(system_file(host), state)
        for name in [n for n in record if n not in names]:          # a file an older version had
            remove(host, name, record.pop(name))
        save(system_file(host), state)
    os.utime(host.path(SHARE + "/icons/hicolor"))                   # icon caches look at this date
    wrong = [n for n in names if not os.path.isfile(host.path(n))]
    if wrong:
        raise SystemExit("not in place after installing: " + ", ".join(wrong))
    host.out("%d files in place (%d changed)" % (len(names), changed))
    if not covered:
        host.out("Next, in a terminal inside Plasma and without sudo:  ./install user")
    return 0


def system_undo(host, home=None):
    need_root(host)
    state = load(system_file(host))
    if not state:
        raise SystemExit("nothing to undo: `system` has not been run here")
    if home and load(user_file(home)).get("done"):
        raise SystemExit("your own desktop still uses these files. First, inside Plasma and without sudo:  ./install user-undo\n"
                         "Nothing was changed.")
    record = state.get("files", {})
    for name in sorted(record, key=lambda n: n != SWITCH):          # the boot menu's switch goes first
        host.out(("would remove: " if host.dry else "remove: ") + "/" + name)
        if not host.dry:
            remove(host, name, record[name])
    if host.dry:
        return 0
    if state.get("packages"):
        host.out("left installed: " + " ".join(state["packages"]))
    if state.get("snapshots"):
        host.out("left in place, the snapshots: " + " ".join(state["snapshots"]))
    shutil.rmtree(host.path("/var/db/pangeahillsbsd/backup"), ignore_errors=True)
    os.remove(system_file(host))
    try:
        os.rmdir(host.path("/var/db/pangeahillsbsd"))
    except OSError:
        pass                                    # the actions step keeps its own record there
    host.out("Done. Log out and in once.")
    return 0


# ---- user ----------------------------------------------------------------------------------------------
def user_file(home):
    return os.path.join(home, ".local/state/pangeahillsbsd/user.json")


def shell_answers(host):
    return host.run("qdbus6", "org.kde.plasmashell", "/PlasmaShell")[0] == 0


def keep(home, name, store, record):
    """Copy a file or folder of the home folder aside, once."""
    if name in record:
        return
    source = os.path.join(home, name)
    record[name] = os.path.exists(source)
    if record[name]:
        target = os.path.join(store, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        (shutil.copytree if os.path.isdir(source) else shutil.copy2)(source, target)


def user(host, home):
    if host.is_root():
        raise SystemExit("run this as yourself, not with sudo: it sets up your own desktop")
    if not os.path.isfile(host.path(SHARE + "/plasma/look-and-feel/" + PACKAGE + "/metadata.json")):
        raise SystemExit("the system part comes first:  sudo ./install system")
    if not shell_answers(host):
        raise SystemExit("run this in a terminal inside Plasma")
    if host.dry:
        host.out("would keep a copy of your Plasma settings, then put on PangeaHillsBSD's theme and panel")
        return 0
    state = load(user_file(home))
    store = os.path.join(os.path.dirname(user_file(home)), "before")
    record = state.setdefault("before", {})
    names = [os.path.join(".config", s) for s in SETTINGS] + [".login_conf"] + [
        ".config/autostart/%s.desktop" % h for h in HELPERS]
    welcome = host.path(SHARE + "/applications/org.pangeahillsbsd.welcome.desktop")
    icon = "Desktop/org.pangeahillsbsd.welcome.desktop"      # a link, so the entry on the desktop is the system's own and changes with it
    for name in names + [icon] * os.path.isfile(welcome):
        keep(home, name, store, record)
    save(user_file(home), state)

    def must(what, *argv):
        if host.run(*argv, change=True)[0]:
            raise SystemExit("stopped: %s. Run `./install user` again, or `./install user-undo`" % what)

    # The panel is set only the first time: running this again must not throw away what was arranged since.
    if "panel" not in state.get("done", []):
        must("the desktop did not take the new look", "plasma-apply-lookandfeel", "-a", PACKAGE, "--resetLayout")
        time.sleep(3)
        must("the theme was not set", host.path("/usr/local/bin/pangeahills-theme"), "--set", "pangeahills")
        state.setdefault("done", []).append("panel")
        save(user_file(home), state)
    rc, out = host.run("qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript",
                       "panels().forEach(function (p) { p.widgets().forEach(function (w) { print(w.type + '\\n') }) })")
    if [w for w in WIDGETS if w not in out]:
        raise SystemExit("the look is on, but the panel does not have our buttons; `./install user-undo` goes back")

    if "settings" not in state.get("done", []):      # once: run again (after an update) it leaves a language chosen since alone
        must("the language was not set", "kwriteconfig6", "--file", "plasma-localerc", "--group", "Formats", "--key", "LANG", LOCALE)
        must("automatic sleep was not switched off", "kwriteconfig6", *NO_SLEEP)
    login = os.path.join(home, ".login_conf")
    text = open(login, encoding="utf-8").read() if os.path.exists(login) else ""
    if not any(line.startswith("me:") for line in text.splitlines()):
        with open(login, "a", encoding="utf-8") as f:
            f.write(("" if not text or text.endswith("\n") else "\n") + LOGIN_CONF)
    elif LOCALE not in text:
        host.out("note: ~/.login_conf has settings of its own; the language there was left alone")
    shutil.copyfile(os.path.join(HERE, "base/files/kcm-about-distrorc"), os.path.join(home, ".config/kcm-about-distrorc"))
    for name, phase in HELPERS.items():
        path = os.path.join(home, ".config/autostart", name + ".desktop")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path) or "X-PangeaHillsBSD=helper" in open(path, encoding="utf-8").read():
            with open(path, "w", encoding="utf-8") as f:
                f.write(HELPER % {"name": name, "phase": phase})
    if os.path.isfile(welcome) and "welcome" not in state["done"]:      # once: who takes it off the desktop does not get it again
        os.makedirs(os.path.join(home, "Desktop"), exist_ok=True)
        if not os.path.lexists(os.path.join(home, icon)):
            os.symlink("/usr/local/share/applications/org.pangeahillsbsd.welcome.desktop", os.path.join(home, icon))
        state["done"].append("welcome")
    if "settings" not in state["done"]:
        state["done"].append("settings")
    save(user_file(home), state)
    host.out("Done. Log out and in once: the language, screen sharing and the start-up fixes begin then.")
    return 0


def user_undo(host, home):
    if host.is_root():
        raise SystemExit("run this as yourself, not with sudo")
    state = load(user_file(home))
    if not state:
        raise SystemExit("nothing to undo: `user` has not been run for this account")
    store = os.path.join(os.path.dirname(user_file(home)), "before")
    for name, was_there in sorted(state["before"].items()):
        host.out(("would put back: " if host.dry else "put back: ") + "~/" + name + ("" if was_there else "  (was not there)"))
    if host.dry:
        return 0
    running = shell_answers(host)
    if running:                                 # stopped first, or it writes its own copy over the old one
        host.run("kquitapp6", "plasmashell")
        for _ in range(50):
            if not shell_answers(host):
                break
            time.sleep(0.2)
        else:
            raise SystemExit("Plasma's shell did not stop; nothing was changed")
    try:
        for name, was_there in state["before"].items():
            target = os.path.join(home, name)
            if os.path.isdir(target):
                shutil.rmtree(target)
            elif os.path.lexists(target):
                os.remove(target)
            if was_there:
                source = os.path.join(store, name)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                (shutil.copytree if os.path.isdir(source) else shutil.copy2)(source, target)
    finally:
        if running:
            subprocess.Popen(["plasmashell"], start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(os.path.dirname(user_file(home)))
    host.out("Done. Log out and in once, so that every program reads the old settings again.")
    return 0


# ---- looking -------------------------------------------------------------------------------------------
def plan(host, home):
    want = missing(host)
    host.out("PangeaHillsBSD's base, in two steps.\n")
    host.out("1. sudo ./install system")
    host.out("   - a snapshot of the system first (ZFS boot environment)")
    host.out("   - packages to add: " + (" ".join(want) or "none"))
    host.out("   - new files: twelve themes with wallpapers, the panel buttons, pangeahills-theme, pangeahills-update,")
    host.out("     the login screen's picture, and a name and picture for the boot menu")
    host.out("   - one file replaced, with a copy kept: /etc/motd.template (the greeting at a text login)")
    host.out("2. ./install user   (inside Plasma)")
    host.out("   - a copy of your Plasma settings first")
    host.out("   - the PangeaHillsBSD theme and panel, US English dates and times, no automatic sleep, the About page,")
    host.out("     and the fix for the helpers that crash at login")
    host.out("\nBoth have an undo. status:")
    return status(host, home)


def status(host, home):
    s, u = load(system_file(host)), load(user_file(home))
    host.out("system: " + ("%d files, last snapshot %s" % (len(s.get("files", {})), (s.get("snapshots") or ["none"])[-1])
                           if s else "not installed"))
    host.out("user:   " + (", ".join(u.get("done", [])) or "not set up"))
    return 0


def main(argv=None, host=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["plan", "system", "user", "user-undo", "system-undo", "status"])
    p.add_argument("--dry-run", action="store_true", help="say what would be done, change nothing")
    a = p.parse_args(argv)
    host = host or Host()
    host.dry = a.dry_run
    home = os.path.expanduser("~")
    if a.command == "system-undo" and os.environ.get("SUDO_USER"):
        import pwd                              # under sudo "~" is root's; the desktop is the caller's
        home = pwd.getpwnam(os.environ["SUDO_USER"]).pw_dir
    return {"plan": lambda: plan(host, home), "system": lambda: system(host), "user": lambda: user(host, home),
            "user-undo": lambda: user_undo(host, home), "system-undo": lambda: system_undo(host, home),
            "status": lambda: status(host, home)}[a.command]()


if __name__ == "__main__":
    sys.exit(main())
