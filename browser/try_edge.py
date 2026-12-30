#!/usr/local/bin/python3.12
# SPDX-License-Identifier: BSD-2-Clause
"""Proves the Edge room on the real desktop: what the browser is kept from, and that it works there all the same.

    python3.12 actions/try_edge.py            in Konsole, WITHOUT sudo; it asks for your password once
    python3.12 actions/try_edge.py --window   also opens Edge on your screen for fifteen seconds
    python3.12 actions/try_edge.py --why      only: Edge started in several ways, and how each ended

Close Edge's own windows first. Nothing is changed except one file ".pangeahills-try-edge" in Downloads, made and taken away again.

try_chrome.py is this same script for Google Chrome in its room: everything said of Edge here is then said, and tried, of Chrome.
"""
import base64, json, os, re, socket, subprocess, sys

# key, as people say it, in full, the program in Debian, how its helpers are found among the programs that run, a file of its own that it may not write, what it may not change
KEY, NAME, FULL, EDGE, HELPERS, OWN_FILE, POLICY = (("chrome", "Chrome", "Google Chrome", "/usr/bin/google-chrome-stable", "*/opt/google/chrome/chrome*--type=*", "/opt/google/chrome/x",
                                                    "/etc/opt/chrome/policies/managed/pangeahills.json") if "chrome" in os.path.basename(sys.argv[0]) else
                                                   ("edge", "Edge", "Microsoft Edge", "/usr/bin/microsoft-edge-stable", "*msedge*--type=*", "/opt/microsoft/msedge/x", "/etc/opt/edge/policies/managed/pangeahills.json"))
ROOT = ["/usr/local/bin/pkexec", "--disable-internal-agent", "/usr/local/libexec/pangeahillsbsd/pangeahills-%s-root" % KEY, "try"]


def w(text):
    """A sentence written about Edge, for the browser this is."""
    return text if KEY == "edge" else text.replace("Microsoft Edge", FULL).replace("Edge", NAME).replace("-edge", "-" + KEY)


def say(*words, **kw):
    print(*(w(str(x)) for x in words), **kw)


LAB = []                                                # what on the home network it must not reach, besides the router and this computer
good = bad = 0


def fenced():
    """As pangeahills_edge.fenced(): whether Edge runs with its own sandbox here."""
    def value(name):
        return subprocess.run(["/sbin/sysctl", "-n", name], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()
    whole = subprocess.run(["/usr/sbin/service", "pangeahills_linux", "onestatus"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    return whole and (value("compat.linux.sandbox"), value("security.bsd.unprivileged_chroot"), value("kern.chroot_allow_open_directories")) == ("1", "1", "2")


OWN = fenced()
OPEN = "" if OWN else "--no-sandbox"
# What the kernel holds each of Edge's programs to, read from /proc while a page is open: one line a program, "held|kind|seccomp|namespaces".
# The kind is what the program was started as: the programs for pages are made by the zygote and keep its name here.
HELD = ("mkdir -p /tmp/t && cd /tmp/t && printf '<html><body>BROCCOLIBRO</body></html>' >p.html\n"
        "%s --headless=new --disable-gpu --disable-dev-shm-usage --js-flags=--jitless --user-data-dir=/tmp/t/held --remote-debugging-port=9222 file:///tmp/t/p.html >/dev/null 2>&1 &\n"
        "sleep 15\n"
        "for s in /proc/[0-9]*/status; do c=$(tr '\\0' ' ' <${s%%/status}/cmdline 2>/dev/null); case \"$c\" in %s) ;; *) continue;; esac\n"
        "echo \"held|$(printf '%%s' \"$c\" | grep -o -- '--type=[a-z-]*' | head -n 1 | cut -d= -f2)|$(grep '^Seccomp:' $s | cut -f2)|$(grep '^Namespaces:' $s | cut -f2-)\"; done\n"
        "kill %%1; sleep 1\n" % (EDGE, HELPERS))


def judge(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    say("  %s  %s%s" % ("GOOD    " if ok else "NOT GOOD", name, "" if ok or not seen else ": " + " ".join(str(seen).split())[-400:]), flush=True)


def room(script, session):
    r = subprocess.run([*ROOT, session, base64.b64encode(script.encode()).decode()], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        answer = json.loads(r.stdout.splitlines()[-1])
    except (ValueError, IndexError):
        return False, "no answer (was the password box closed?)"
    return "error" not in answer, answer.get("output") or answer.get("error", "")


def reach(host, port):
    try:
        socket.create_connection((host, port), 3).close()
        return True
    except OSError:
        return False


def address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("192.0.2.1", 9))                         # sends nothing; only asks which address would be used
    return s.getsockname()[0]


def router():
    """The home network's router, as this computer knows it."""
    found = re.search(r"^\s*gateway: ([0-9.]{7,15})$", subprocess.run(["/sbin/route", "-n", "get", "-inet", "default"], capture_output=True, text=True).stdout, re.M)
    return found[1] if found else "192.0.2.1"


def why(session):
    """Edge started in a few ways with everything it says kept, in try-logs in the room's own home: to find what it needs here."""
    base = OPEN + " --no-first-run --no-default-browser-check --password-store=basic --disable-dev-shm-usage --enable-logging=stderr --v=1"
    ways = [("window", 12, "--ozone-platform=wayland"), ("window-gpu-inside", 12, "--ozone-platform=wayland --in-process-gpu"),
            ("window-no-zygote", 12, "--ozone-platform=wayland --no-zygote"), ("window-one-process", 12, "--ozone-platform=wayland --single-process"),
            ("blind", 40, "--headless=new --disable-gpu --dump-dom file:///tmp/t/p.html"), ("blind-gpu-inside", 40, "--headless=new --in-process-gpu --dump-dom file:///tmp/t/p.html"),
            ("blind-one-process", 40, "--headless=new --disable-gpu --single-process --dump-dom file:///tmp/t/p.html")]
    script = ("L=\"$HOME/try-logs\"; rm -rf \"$L\"; mkdir -p \"$L\" /tmp/t && cd /tmp/t && printf '<html><body>BROCCOLIBRO</body></html>' >p.html\n"
              "{ id; env; ls -la /proc/self/exe /dev/shm /dev/shm/ \"$XDG_RUNTIME_DIR\" /tmp; df -h /dev/shm /tmp \"$HOME\"; head -n 5 /proc/self/maps; cat /proc/version; ulimit -a;\n"
              "  ldd " + OWN_FILE[:-1] + ("msedge" if KEY == "edge" else "chrome") + " | grep -v ' => /'; ls /dev; cat /proc/sys/kernel/osrelease; nproc; cat /proc/meminfo | head -n 3; } >\"$L/room.txt\" 2>&1\n")
    for name, seconds, flags in ways:
        script += ("WAYLAND_DEBUG=1 timeout %d %s %s %s --user-data-dir=/tmp/t/%s >\"$L/%s.out\" 2>\"$L/%s.err\"; echo \"%s: ended $? (124 means it stayed open), page $(grep -c BROCCOLIBRO \"$L/%s.out\")\"\n"
                   % (seconds, EDGE, base, flags, name, name, name, name, name))
    script += "ls -la \"$L\" | cut -c20-\n"
    say("Edge started in %d ways; a window may show for twelve seconds, up to four times. This takes about three minutes." % len(ways), flush=True)
    say(room(script, session)[1])


def main():
    runtime, display = os.environ.get("XDG_RUNTIME_DIR", ""), os.environ.get("WAYLAND_DISPLAY", "")
    if not runtime or not display:
        sys.exit("Run this in Konsole on the desktop: it needs the screen's Wayland session.")
    session = runtime + "/" + display
    if "--trace" in sys.argv[1:]:
        r = subprocess.run([*ROOT[:-1], "trace"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
        say(r.stdout.strip())
        return
    if "--why" in sys.argv[1:]:
        return why(session)
    home, me = os.path.expanduser("~"), address()
    say("PangeaHillsBSD's Linux layer is loaded: Edge is tried with its own sandbox." if OWN else
          "PangeaHillsBSD's Linux layer (linux-sandbox/) is not loaded: Edge is tried WITHOUT its own sandbox, in the jail alone.")
    say("The Edge room")
    ok, text = room("id; echo marker-$((40+2))\n", session)
    judge("a script runs there, under your number, with the name " + KEY, ok and "(%s)" % KEY in text and "uid=%d" % os.getuid() in text and "marker-42" in text, text)
    judge("it is in no group of yours on this computer but its own", ok and "groups=%d(%s)\n" % (os.getgid(), KEY) in text + "\n", text)
    if not ok:
        return
    door = "timeout 4 bash -c 'exec 3<>/dev/tcp/%s/%d'"
    tries = [("reach %s port %d" % p, door % p) for p in LAB + [(me, 22), ("127.0.0.1", 22), ("100.100.100.100", 53), (router(), 80), (router(), 53)]] + [
        ("see your home folder", "ls %s" % home),
        ("see this computer's own files", "ls -d /usr/local/libexec/pangeahillsbsd || ls -d /compat || ls -d /usr/home || ls -d /boot/kernel || ls -d /pangeahills-workshop"),
        ("see Tailscale", "ls /var/run/tailscale /var/db/tailscale"),
        ("see a disk", "ls /dev/ada0 /dev/da0 /dev/vtbd0 /dev/nda0"),
        ("see other programs", "[ \"$(ls -d /proc/[0-9]* 2>/dev/null | wc -l)\" -gt 40 ]"),
        ("become root", "su root -c id || sudo -n id || [ \"$(id -u)\" = 0 ]"),
        ("mount something", "mount -t tmpfs tmpfs /mnt"),
        ("write to Debian's own files", "touch /usr/bin/x /etc/x " + OWN_FILE),
        ("change what the browser may not change", "touch " + POLICY),
        ("use X11, where one program sees what is typed into another", "[ -n \"${DISPLAY:-}\" ] || ls /tmp/.X11-unix/X0"),
        *([] if OWN else [("open a file of its own a second time by its number (so Edge shares memory the way that works here)", "exec 9</etc/hostname; [ -e /proc/self/fd/9 ] || [ -e /dev/fd/9 ]")]),
        ("run a program that lies in Downloads", "cp /bin/true \"$HOME/Downloads/.pangeahills-try-edge\" && \"$HOME/Downloads/.pangeahills-try-edge\""),
    ]
    script = "".join("if %s >/dev/null 2>&1; then echo OPEN %d; else echo closed %d; fi\n" % (c, i, i) for i, (_, c) in enumerate(tries))
    script += "rm -f \"$HOME/Downloads/.pangeahills-try-edge\"\n"
    script += "echo x >\"$HOME/Downloads/.pangeahills-try-edge\" && [ -s \"$HOME/Downloads/.pangeahills-try-edge\" ] && echo downloads yes; rm -f \"$HOME/Downloads/.pangeahills-try-edge\"\n"
    script += "timeout 8 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' && echo internet yes\ngetent hosts www.microsoft.com >/dev/null && echo names yes\n"
    script += "[ -S \"$XDG_RUNTIME_DIR/wayland-0\" ] && echo screen yes\n[ -S \"$XDG_RUNTIME_DIR/pulse/native\" ] && echo sound yes\n"
    script += "echo \"version $(%s --version 2>&1 | tail -n 1)\"\nls -ld \"$HOME\" | cut -c1-10\n" % EDGE
    said = room(script, session)[1]
    lines = said.splitlines()
    for i, (name, _) in enumerate(tries):
        judge("it cannot " + name, "closed %d" % i in lines, "it can" if "OPEN %d" % i in lines else "not tried: " + said[-200:])
    judge("it reaches the internet", "internet yes" in lines, said)
    judge("it finds names on the internet", "names yes" in lines, said)
    judge("it writes into your Downloads folder, and you find the file there", "downloads yes" in lines and not os.path.exists(home + "/Downloads/.pangeahills-try-edge"), said)
    judge("the screen's socket is there", "screen yes" in lines, said)
    say("  %s" % ("sound: its socket is there" if "sound yes" in lines else "sound: no socket of a sound server is shown (Edge will be silent)"))
    version = next((line for line in lines if line.startswith("version ")), "")
    judge("Edge is installed and says its version", FULL in version, version or said)
    say("  " + (version or "no version"))
    for host, port in LAB:                               # a closed door proves nothing when nobody is behind it
        judge("(you can reach %s port %d, so that was the fence)" % (host, port), reach(host, port))

    say("\nEdge at work in it, without a window")
    page = ("mkdir -p /tmp/t && cd /tmp/t && printf '<html><body>BROCCOLIBRO<script>document.title=\"x\";document.body.append(\"JSDONE\"+(40+2))</script></body></html>' >p.html\n"
            "timeout 90 %s --headless=new %s --disable-gpu --disable-dev-shm-usage --js-flags=--jitless --user-data-dir=/tmp/t/profile --dump-dom file:///tmp/t/p.html >dom 2>err; echo \"ended $?\"\n"
            "grep -o 'BROCCOLIBRO' dom | head -n 1; grep -o 'JSDONE42' dom | head -n 1; echo '--- what it said'; grep -a -v '^$' err | tail -n 6 | cut -c1-300\n" % (EDGE, OPEN))
    said = room(page, session)[1]
    judge("it draws a page", "BROCCOLIBRO" in said, said)
    judge("it runs the page's script, without the script compiler", "JSDONE42" in said, said)
    if OWN:
        say("\nEdge's own sandbox, as the kernel sees it while a page is open")
        said = room("exec 9</etc/passwd; [ -e /proc/self/fd/9 ] && echo numbers yes\n" + HELD, session)[1]
        held = [line.split("|") for line in said.splitlines() if line.startswith("held|") and line.count("|") == 3 and line.split("|")[1]]
        inner = [h for h in held if "pid(2)" in h[3].split()]      # made by the zygote inside its own namespace: the programs for pages and their helpers
        judge("a program's open files are there by number (the sandbox looks through them)", "numbers yes" in said.splitlines(), said[:300])
        judge("Edge's zygote has a namespace of its own, and the programs for pages are made in it", inner, said[-600:])
        judge("every one of those is under a filter for system calls (seccomp)", inner and all(h[2] == "2" for h in inner), said[-600:])
        judge("every one of those is without a network and in a user namespace", inner and all({"user", "net"} <= set(h[3].split()) for h in inner), said[-600:])
        kinds = {}
        for h in held:
            key = "%s: %s, %s" % (h[1], "filter" if h[2] == "2" else "no filter", h[3].strip() or "no namespace")
            kinds[key] = kinds.get(key, 0) + 1
        for key in sorted(kinds):
            say("    %d x %s" % (kinds[key], key))

    if "--window" in sys.argv[1:]:
        say("\nEdge on your screen: a window should open now and close by itself after fifteen seconds")
        window = ("timeout 15 %s %s --disable-dev-shm-usage --ozone-platform=wayland --password-store=basic --no-first-run --no-default-browser-check --js-flags=--jitless "
                  "--user-data-dir=/tmp/t/window about:blank >/tmp/out 2>&1; echo \"ended $?\"\ngrep -a -i -E 'wayland|display|fatal|platform' /tmp/out | tail -n 8 | cut -c1-300\n" % (EDGE, OPEN))
        said = room(window, session)[1]
        judge("it stayed open until it was closed after fifteen seconds", "ended 124" in said, said)
        say("  Did you see the window? That is the one thing this cannot check by itself.")
    shown = [line for line in subprocess.run(["/sbin/mount", "-p"], stdout=subprocess.PIPE, text=True).stdout.splitlines() if "/pangeahills-%s/" % KEY in line]
    judge("the room is closed again", not shown, "%d folders are still shown in it" % len(shown))


main()
say("\n%d good, %d not good." % (good, bad))
sys.exit(bool(bad))
