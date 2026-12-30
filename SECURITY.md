# Reporting a security problem

PangeaHillsBSD contains new kernel code (`linux-sandbox/`: seccomp and namespaces for FreeBSD's Linux layer) that
programs from the internet talk to, and jails that are meant to keep a browser away from the rest of the computer.
A flaw in either matters, and we would rather hear of it before everyone else does.

**Please do not open a public issue for a security problem.** Use GitHub's private reporting instead: on this
repository's page, the *Security* tab, then *Report a vulnerability*. Only the maintainer sees what you send there.

It helps to say:

- what you did, and what happened that should not have (a way out of the room, a kernel panic, a filter that lets
  through what it should stop, a file that a room should not see);
- the version: `sh setup.sh status` prints it, or the commit you looked at;
- FreeBSD's version (`freebsd-version -kru`) and whether it was a real computer or a virtual machine.

This is a small project, maintained in spare time, with no promise of how fast an answer comes. A report is read, and
a confirmed flaw is fixed in the open and credited to whoever found it, unless they would rather not be named.
A confirmed flaw that cannot be mended soon is said so in the README, so that you can decide for yourself.

What is not ours to fix: flaws in FreeBSD itself, in KDE, or in Chrome and Edge. Those go to their own projects;
tell us too if PangeaHillsBSD makes one of them worse.
