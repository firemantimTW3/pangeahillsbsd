# Licences in this tree

**Our own work is under the BSD 2-Clause licence** (the licence FreeBSD itself uses): the file `LICENSE` at the top.
Who wrote it is in `AUTHORS.md`.
That covers every file here that does not say otherwise, including the installer, the themes, the widgets, the browser
rooms and the new files our kernel patch adds.

Some files are not ours, or change code that is not ours. They keep the licence they came with:

| What | Where | From | Licence | Its text |
|---|---|---|---|---|
| Patch to FreeBSD's Linux layer (seccomp, namespaces) | `linux-sandbox/patches/` | changes files of FreeBSD 15.2 (`sys/compat/linux` and others), which keep their own headers; the files it adds are ours | BSD-2-Clause | `LICENSE` |
| VirtIO graphics driver for virtual machines | `setup/vm-graphics/port/files/patch-daemonarchy-virtio` | the Linux 6.12 virtio-gpu driver and DRM helpers (Red Hat, Canonical, Noralf Trønnes and others), ported to FreeBSD in freebsd/drm-kmod pull request 499 by Denis Borovikov, and fitted to drm-kmod 6.12.110 by the Daemonarchy project in its ports tree (github.com/jordanhubbard/daemonarchy-ports, commit 75b9fba3), from where we took it unchanged | per file, as each file's header says: GPL-2.0, GPL-2.0-or-later (imported Linux files) and MIT (the FreeBSD glue) | `LICENSES/GPL-2.0.txt`, `LICENSES/MIT.txt` |
| A check added to that driver | `setup/vm-graphics/port/files/patch-virtio-fb-object-bounds` | Daemonarchy's ports tree, unchanged; its new file says MIT | MIT | `LICENSES/MIT.txt` |
| Two smaller patches to drm-kmod, and the note beside them | `setup/vm-graphics/port/files/` (`extra-patch-drm-ioctl-dumb-render`, `patch-amdgpu-efifb-reservation`, `README.daemonarchy-virtio`) | Daemonarchy's ports tree, unchanged. They carry no header of their own; Daemonarchy's licence file says such work of the project is BSD-2-Clause, with no copyright holder named | BSD-2-Clause | `LICENSES/Daemonarchy-LICENSE.txt` |
| The port's Makefile, `Makefile.version`, `distinfo`, `pkg-message.in` | `setup/vm-graphics/port/` | FreeBSD's port graphics/drm-612-kmod (The FreeBSD Project), as changed in Daemonarchy's ports tree | BSD-2-Clause | `LICENSES/FreeBSD-ports-COPYRIGHT.txt` |
| One patch to KRdp | `krdp/patches/RdpConnection.patch` | github.com/outwestai/krdp-freebsd, unchanged | MIT | `krdp/patches/RdpConnection.LICENSE` |
| Colour tables of ten themes (each file says so in its first line) | `base/themes/*.toml` | Omarchy (David Heinemeier Hansson) | MIT | `LICENSES/MIT-Omarchy.txt` |
| Signing keys of Debian, Google and Microsoft | `browser/keys/` | published by their owners, to check what is downloaded from them | public keys, unchanged | - |

The graphics driver that `setup/desktop.sh` builds in a virtual machine therefore contains GPL-2.0 code, exactly as
FreeBSD's own drm-kmod packages do. It is compiled on your computer from the sources named above; nothing compiled is
in this tree.

## What is downloaded and not kept here

The installer fetches these at installation time, each under its own licence, which travels with it:
FreeBSD's packages (KDE Plasma, Firefox, Chromium, LibreOffice and what they need), FreeBSD's kernel sources (BSD),
drm-kmod (BSD-2-Clause, MIT, GPL-2.0), KRdp (LGPL-2.1 or LGPL-3.0) and FreeRDP (Apache-2.0), whose licence texts are
put into the package that `krdp/build.sh` makes, and Debian 13 for the browser rooms.

Google Chrome and Microsoft Edge are not free software. They are fetched by Debian's package tool from Google's and
Microsoft's own servers into a room on your computer, and using them means accepting their makers' terms. Nothing of
either is in this tree, and nothing of them is passed on by us.

## Pictures

The wallpaper `base/themes/given/PangeaHillsBSD.png` is a photograph taken by Tim Bennett, the view from his back deck
in north Georgia, turned into muted watercolours with an AI image tool (ChatGPT) at his direction. The colour scheme
beside it was made with the same tool. The mountain mark is drawn by our own code (`base/mark.py`).

## Names that belong to others

FreeBSD is a registered trademark of The FreeBSD Foundation. KDE and Plasma are trademarks of KDE e.V. Google Chrome
is a trademark of Google LLC; Microsoft Edge is a trademark of the Microsoft group of companies. Debian is a
trademark of Software in the Public Interest. They are named here to say what this installer works with.
PangeaHillsBSD is not made, sponsored or endorsed by any of them.
