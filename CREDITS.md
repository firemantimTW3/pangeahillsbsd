# Credits

PangeaHillsBSD is an installer that turns a stock FreeBSD system into a KDE Plasma desktop on Wayland. It is not a
product of, or endorsed by, any project named here. The system still calls itself FreeBSD wherever a program asks.

- **FreeBSD**: the operating system, and the way its boot menu takes a name and a picture. https://www.FreeBSD.org
- **KDE**: Plasma, KWin, Konsole, Dolphin and the Breeze style that the themes build on. https://kde.org
- **Daemonarchy** (Jordan Hubbard's FreeBSD desktop, BSD 2-Clause): one thing of theirs is in this tree, the port
  that builds the VirtIO graphics driver for virtual machines (`setup/vm-graphics/port/`, from their ports tree,
  unchanged). Nothing else here is theirs: the desktop, Wayland and KDE come from FreeBSD's own packages. Our vitals
  widget and our themes began as additions we wrote ourselves for a Daemonarchy install; no code of Daemonarchy's is
  in them.
- **Omarchy** (David Heinemeier Hansson, MIT licence): the colour tables of the themes Ethereal, Everforest, Flexoki
  Light, Gruvbox, Kanagawa, Matte Black, Nord, Rose Pine, Tokyo Night and Vantablack, which in turn follow the
  palettes published under those names by their own authors.
- **GhostBSD** and **MidnightBSD**: studied for how a FreeBSD desktop can be put together. No code was taken.

- **freebsd/drm-kmod** and **Denis Borovikov** (pull request 499): the VirtIO graphics driver itself, a port of the
  Linux driver by Red Hat and others, which Daemonarchy's port carries.
- **The FreeBSD Project**: the ports collection, whose port graphics/drm-612-kmod that port is built on.
- **outwestai/krdp-freebsd** (MIT licence): one patch that lets KRdp run on FreeBSD.
- **KDE's KRdp** and **FreeRDP**: the remote desktop server, built from their sources.

The PangeaHillsBSD name, mark and wallpapers, and the code in this folder, are our own, under the BSD 2-Clause licence
(`LICENSE`); who wrote it is in `AUTHORS.md`. What is not ours keeps its own licence: `LICENSES/README.md` lists each piece.
