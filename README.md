# PangeaHillsBSD

From stock FreeBSD to KDE Plasma Desktop on Wayland with sandboxed Chrome in one go.

The sandbox is what is different here. Google Chrome and Microsoft Edge exist for Linux only, and elsewhere on FreeBSD
they start only with their own sandbox switched off. Here each runs in a room of its own with that sandbox on, as on
Linux. The result is still FreeBSD 15.2: its handbook, its package manager and its update tools apply as they are.

![The desktop on a real computer: the welcome page, freebsd.org in a second browser, a terminal and the panel's vitals](docs/desktop.jpg)

**Status: in development, not released.** The tested starting point is a clean, fresh installation of FreeBSD 15.2 on ZFS
with one ordinary user, and nothing else done to it. It has been run that way in a virtual machine (VirtIO display) and on one real
computer, once with an NVIDIA card and once with an older AMD card, the author's own computers only, on 64-bit Intel and AMD processors (amd64) and in English. A system that has been in use, has its own firewall rules or its own desktop is not a tested
starting point.

## All of it, in one go

On a plain FreeBSD 15.2 installed on ZFS, with one ordinary user, at the text console or over ssh. A plain FreeBSD
has no git, and none is needed; `fetch` and `tar` are part of it:

    su -
    fetch -o pangeahillsbsd.tar.gz https://github.com/firemantimTW3/pangeahillsbsd/archive/refs/heads/main.tar.gz
    tar xf pangeahillsbsd.tar.gz
    sh pangeahillsbsd-main/setup.sh

No sudo is needed to begin: a plain FreeBSD has none, so it is started as root, and it installs sudo and lets the first person named use it.

It asks who will use the desktop and what to leave out, then works by itself and ends with a restart:

1. a boot environment `before-pangeahillsbsd`, the way back from everything that follows
2. KDE Plasma on Wayland, the login screen, the graphics driver, Firefox, Chromium, LibreOffice
3. the look: themes, the panel with its vitals and update buttons, the boot menu, and a Network window (automatic or fixed address)
4. Google Chrome, Microsoft Edge, both or neither (it asks): each for Linux, in a room of its own, with its own sandbox
5. KDE's remote desktop server (KRdp), built from source; it runs only when you start it
6. the restart; the computer then checks by itself that everything came up, and each person's panel and theme are put on at their first sign-in

Run again after an interruption it goes on where it stopped. `sh setup.sh status` says how far it is.

## Moving to a newer version

Fetch the newer installer as above, into a folder that holds no older copy, and as root:

    sh pangeahillsbsd-main/setup.sh update

It makes a snapshot first (a boot environment `before-update-DATE`), then puts the look, the panel's buttons, the manual
pages and the welcome page on anew, replaces the copy of the installer that the computer keeps, brings a browser room's
programs up to date, and builds the Linux layer or the remote desktop server again only where the newer version brings
a newer one. Each person's desktop takes its new parts at their next sign-in; their panel, theme and settings stay.

It does not update FreeBSD's packages or the graphics driver: that is `pangeahills-update`, the update button in the
panel. `sh setup.sh status` says which version is installed.

## The same in single steps

| Step | Command | What it does | The way back |
|---|---|---|---|
| 1 | `su -` then `sh setup/desktop.sh YOUR-LOGIN-NAME` | KDE Plasma on Wayland with the SDDM login screen, Firefox, Chromium and LibreOffice, on a computer with an NVIDIA card (Turing, 2018, or newer), with Intel or AMD graphics (new: see "Not there yet"), or in a virtual machine with a VirtIO display (its driver is built from source in this step) | the boot environment `before-kde` in the boot menu |
| 2 | `./install plan`, `sudo ./install system`, then `./install user` in a terminal inside Plasma | themes, a panel with a vitals widget and an update button (`pangeahills-update`: plan, snapshot, update, check), boot menu, wallpapers | `./install user-undo`, `sudo ./install system-undo` |
| 3 | `sudo python3.12 browser/install.py chrome YOUR-LOGIN-NAME`, then restart | Google Chrome for Linux in a room of its own (a jail with Debian 13 that reaches the internet and nothing of your home network or files but Downloads), running with Chrome's own sandbox through a Linux layer with seccomp and namespaces, built for your kernel. `edge` instead of `chrome` gives Microsoft Edge the same way | `sudo python3.12 browser/install.py undo` |
| 4 | `sh krdp/build.sh` as yourself, then `sudo sh krdp/install.sh` | KDE's remote desktop server (RDP), which FreeBSD has no package of; in the menu as Remote Desktop Server, and it runs only when you start it | `sudo sh krdp/install.sh remove` |

Name everyone who will sign in to the desktop in step 1 (`sh setup/desktop.sh YOU SOMEONE-ELSE`): only members of the group `video` get a desktop. For someone added later: `sudo pw groupmod video -m NAME`.

FreeBSD must be installed on ZFS: every step that changes the system makes a boot environment first.

## Chrome and Edge: what you get, and what you should know

Neither browser exists for FreeBSD. Firefox and Chromium do, as FreeBSD's own packages, and both are installed; if they
are all you need, answer "neither" and skip this part. Chrome and Edge are for the sites, the accounts and the habits
that want exactly them.

**What you get.** The browsers their makers publish for Linux, fetched from Google's and Microsoft's own servers and
kept up to date from there, running through FreeBSD's Linux layer. Two walls stand around each:

- *The room.* A jail with Debian 13 and the browser in it. It reaches the internet and nothing of your home network or
  this computer, and of your files it sees the Downloads folder only. The profile lives in the room.
- *The browser's own sandbox.* Chromium locks every page's program away with two Linux features, seccomp and
  namespaces. FreeBSD's Linux layer has neither, so elsewhere on FreeBSD these browsers start only with that sandbox
  switched off. Here the layer is built with both added, and the sandbox is on, as it is on Linux.

![Edge and Chrome each showing their own sandbox page: namespaces and seccomp all Yes, "You are adequately sandboxed"](docs/sandbox.png)

Each browser's own report, at `edge://sandbox` and `chrome://sandbox`, on a real computer. The two red rows are Yama, a
separate Linux security module that FreeBSD does not have; it is not one of the two features above. The line under
each table is the browser's own verdict.

One thing this brings that FreeBSD's own browsers lack: protected video. Chrome and Edge carry Widevine, the copy
protection that streaming services ask for, and it runs here inside the sandbox. A Widevine test clip plays in both
browsers on a real computer; the services themselves (Netflix and the like) have not been tried by the author. As on
any Linux desktop, expect such services to hold the picture to 720p.

**What you should know.**

- The added part is new kernel code, and pages from the internet talk to it. It was written by the author with an AI
  coding agent, read twice by other AI models, fuzzed, and in use on the author's own computer since 28 December 2026. It has not been
  reviewed by FreeBSD's developers and is not part of FreeBSD. The room does not depend on it and stays the outer wall,
  but a room is a jail, not a virtual machine: the browser talks to this computer's own kernel.
- It replaces FreeBSD's Linux modules with patched ones built for one kernel. After an update of the kernel they are
  built again (`pangeahills-update` does that); until then the browser runs in its room without its own sandbox.
- Two of FreeBSD's settings are changed so that the sandbox can work, and held to Linux programs that need them.
  `linux-sandbox/README.md` says exactly what was added, what is missing, and how it was tested.
- Pages are drawn by the processor, not the graphics card, and the JavaScript engine runs without its just-in-time
  compiler unless you switch that on: safer, and slower on heavy pages.
- Chrome and Edge are not free software. They come under their makers' terms and are not part of this tree.

As with anything on the internet, use good judgement with Chrome and Edge. This way of running them makes them safer
on FreeBSD than they are without it, but it is new work from a small project: it has not yet had the years of use and
the professional review that prove a thing. If you would rather not trust it with your bank, your email or other
personal information, Firefox and Chromium are right there: FreeBSD's own packages, maintained by its ports developers
and in use by many people for many years.

## Why a remote desktop server

A desktop is not always used from its own chair: it may be a virtual machine, or a computer in another room.
PangeaHillsBSD includes KRdp, KDE's own remote desktop server for Plasma on Wayland, which FreeBSD has no package of. It
speaks RDP, so the other end needs nothing special: Windows has a client built in, and there are free ones for Mac,
Linux and phones. The desktop appears in a window or full screen, with mouse, keyboard and text clipboard, and stays
smooth over an ordinary network. VNC can do some of this, but its clipboard and its behaviour on Wayland depend on which
programs are paired, and in our experience it is the rougher road. KRdp runs only when you start it.

One limit to know: KRdp shares a desktop that somebody is signed in to. It cannot show the sign-in screen, so it cannot
log you in from afar. Sign out, and the sharing ends with the desktop; it starts again only after someone has signed
in at the computer itself and started the server. For a computer you reach only over the network, lock the screen
instead of signing out.

## Not there yet

- Other processors than 64-bit Intel and AMD (amd64). The installer stops on anything else: the Linux layer, the
  browsers and the graphics drivers are built and tested for amd64 only.
- Other languages than English. The installer sets each person's desktop to US English (`en_US.UTF-8`), and nothing
  has been tried in another language or with another keyboard layout. Both can be changed afterwards in KDE's System
  Settings, untested.
- Intel and AMD graphics are new and barely tried. The installer picks FreeBSD's own driver for them (`i915kms`,
  `amdgpu`, or `radeonkms` for AMD's older cards) and says so before it begins. Seen working so far: one older AMD card
  (a FirePro W2100 on `radeonkms`, from a fresh FreeBSD install with nothing done by hand: the desktop drawn by the
  card, remote desktop). Not tried at all: a current AMD card (`amdgpu`) and Intel graphics. If you try it, an
  issue saying which card it was and whether the desktop came up is the test we cannot run ourselves.
- NVIDIA cards older than the Turing generation (2018): FreeBSD's current NVIDIA driver does not drive them.
- Updates of FreeBSD itself where it was not installed as packages (pkgbase): there `freebsd-update` is still yours to run.

## The manual

On the desktop itself there is a page that says all of this for whoever sits down at it: the icon "Welcome to
PangeaHillsBSD", also in the menu.

Every part brings its manual page. `man pangeahillsbsd` is the one to start with; it names the others:
`pangeahills-update`, `pangeahills-theme`, `pangeahills-network`, `pangeahills-edge` (and `pangeahills-chrome`), `pangeahills_linux`,
`pangeahills-rdp`, and `krdpserver`, which KDE ships without one.

## Why "Pangea Hills"

I live in the foothills of the Blue Ridge, in north Georgia. The Appalachians rose some 300 million years ago, when
the continents came together to form the supercontinent Pangea, and they once stood as high as any mountains on
Earth. Time has worn those peaks down to the rolling hills outside my window. The name is my homage to them: to what
they were, and to how beautiful they still are.

The wallpaper is that view: a photograph I took from my back deck, turned into watercolours.

— Tim Bennett

## Who made this, and what to expect

I am not a programmer. I wanted this desktop for myself, and built it with an AI coding agent (Claude) doing the
writing while I decided what it should do and tried it on my own computers. `AUTHORS.md` says who did what. I share it
because it works for me and may be useful to someone else, or a starting point for someone who can do it better.

**Getting help.** This is a personal project, shared as it is; there is no support desk behind it. If something does
not work, open an issue: I read them and mend what I can, but I cannot promise an answer or a date. For FreeBSD itself,
its handbook and forums know far more than I do.

Hardware support comes from FreeBSD, not from this installer. If a Wi-Fi card, a Bluetooth chip or another device does
not work on plain FreeBSD, it will not work here either; FreeBSD's forums are the place to ask about it.

**Contributing.** Improvements are welcome, as issues or pull requests, large or small. And nothing here needs to stay
here: if FreeBSD's developers, or anyone else, would like to take the Linux layer's sandbox, the remote desktop build
or any other part and do it properly, the licence is BSD 2-Clause so that they can. I would be glad to see it.

## Where it lives

https://github.com/firemantimTW3/pangeahillsbsd. Questions and problems: the *Issues* tab there. A security problem: privately, as
`SECURITY.md` says.

## Licence

BSD 2-Clause (`LICENSE`) for our own work. Parts that come from others keep their licences: see `LICENSES/README.md`.
