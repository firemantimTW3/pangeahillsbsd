# Authors

**Tim Bennett** is the author and the copyright holder of PangeaHillsBSD: he set what it should be, decided what goes
in, and tested it on his own computers.

**Claude** (the AI model made by Anthropic, working through Claude Code) was the coding agent: it wrote the code and
the texts in this tree under Tim Bennett's direction and review. Claude holds no copyright; it is named here so that
nobody has to guess how this was made.

That goes for the whole tree, and in particular for the part that changes FreeBSD's kernel:

- **The Linux layer with seccomp and namespaces** (`linux-sandbox/`): designed and written by Tim Bennett and Claude
  together, on a test machine set aside for it. It was read twice by other AI models (not its author) and tested as
  `linux-sandbox/README.md` describes. It has not been reviewed by FreeBSD's developers and is not part of FreeBSD.

- **The remote desktop server** (`krdp/`): how to build FreeRDP's server parts and KDE's KRdp on FreeBSD was first worked
  out in December 2026 by a custom build agent of Tim Bennett's, which runs on a local AI model (Qwen) on his own
  computers and is not part of this tree. The build and install scripts here were written afterwards by Claude; one
  patch is outwestai's (see `CREDITS.md`).

What is not ours is listed, with its authors and licences, in `CREDITS.md` and `LICENSES/README.md`.
