# PangeaHillsBSD's Linux layer: seccomp filters and namespaces

FreeBSD runs Linux programs through its Linux layer (the kernel modules `linux_common`, `linux64`, `linux`, `linprocfs`).
That layer has neither seccomp nor Linux namespaces, and Chromium's sandbox is built on exactly those two. So every
Chromium browser on FreeBSD's Linux layer is started with `--no-sandbox`: a page that takes over its own process then
has the whole browser, with every password and session in it.

This folder is FreeBSD 15.2's Linux layer with one patch on top (`patches/freebsd-15.2.patch`, about 2,200 lines) that
adds both, as far as a browser's sandbox uses them. FreeBSD's kernel itself is not touched: the same four modules are
built again from FreeBSD's sources and loaded in place of FreeBSD's own. Edge (`actions/pangeahills_edge.py`) then runs
with its own sandbox inside its jail, and without `--no-sandbox`. So does Google Chrome, which the same program keeps
in a second jail (`install.py chrome`); what is said of Edge below holds for both.

## What is added

**seccomp filter mode** (`linux_seccomp.c`). `prctl(PR_SET_SECCOMP)` and `seccomp(2)` with `SECCOMP_SET_MODE_FILTER`
and `SECCOMP_GET_ACTION_AVAIL`. A classic BPF program is checked when it is installed (the rules Linux has: only loads
from the system-call record, no backward jumps, every path ends in a return, a word of scratch memory is read only
where it has been written on every way there) and run by an interpreter of its own on every system call of the thread,
before the call. Filters are kept per thread, inherited over fork, clone and exec, never removed, and all of them run,
the strictest answer winning, as on Linux; `TSYNC` gives a new filter to all threads of the process. Answers: allow,
log, errno, trap (SIGSYS with the call's number and address, which Chromium uses to report and to emulate), kill.
What is logged (the answer "log", every kill, and what a filter installed with `SECCOMP_FILTER_FLAG_LOG` refuses) is a
line in the kernel's messages, at most ten a second. A filter needs no-new-privileges or root, as on Linux.

**Namespaces, as a program uses them to fence itself in** (`linux_ns.c`). `clone` and `unshare` with `CLONE_NEWUSER`,
`CLONE_NEWPID`, `CLONE_NEWNET`:

- *user*: only for a process that can never gain rights again (no-new-privileges), and only with its own numbers mapped
  to themselves (`/proc/self/uid_map`, `gid_map`, `setgroups`). What it gets is Linux's capability numbers
  (`capget`/`capset`), which decide only what this layer itself allows next: making the other two namespaces. Nothing
  FreeBSD checks is changed; the process has exactly the rights it had.
- *pid*: the first process is number 1 to itself and its children, with no parent. Processes in it can signal, trace or
  reschedule only each other (a MAC policy inside `linux_common`), can name only each other to get a file's signals
  (`F_SETOWN`), and when number 1 ends, all of them are killed and no new one can be made.
- *net*: no socket but local (unix) ones can be made. Sockets handed in from outside keep working, which is how a
  renderer talks to its browser.
- `chroot` into an empty folder is FreeBSD's own, opened by two settings and kept to a sandbox by the same MAC policy
  (see "Two settings" below).

**What else Chromium trips over**: `/proc/self/fd/N` opens memory to share (memfd) anew with the access asked for,
instead of handing out the same writable open file; `/proc/PID/status` has the `Seccomp:`, `NoNewPrivs:` and `Cap*:`
lines and one of its own, `Namespaces:`; `/proc/self/ns/*`, `fdinfo`; `pread` on a memfd returned an error after a
successful read (a bug in FreeBSD 15.2). A second bug of FreeBSD 15.2 is mended along the way: the names of extended
attributes (`getxattr` and its kin) were compared past the end of a shorter name, which the memory-checking kernel
(KASAN) reported as soon as Edge ran under it.

**Kept closed on purpose**: a process under a filter or in a namespace that starts a FreeBSD program or a 32 bit Linux
program is killed (neither is filtered, so it would be a way out). 32 bit programs cannot get filters or namespaces.

`sysctl compat.linux.sandbox` is 1 where this layer is loaded.

## What it is not

- Not Linux's namespaces in general: no containers, no mounts, no id mapping, no network of its own. Docker, bubblewrap
  and Flatpak will not work on it; it is what Chromium's sandbox (and programs built like it) needs.
- No seccomp user notifications and no ptrace answers (`SECCOMP_RET_TRACE`): both answer "no such call", as Linux
  does when nobody listens. "Kill the thread" kills the process.
- No-new-privileges is the whole process's here (FreeBSD's `PROC_NO_NEW_PRIVS`), where Linux keeps it per thread.
- `/proc/PID/status` shows the capabilities and filters of the process's first thread, and `CapBnd`/`CapAmb` are the
  same for every process: nothing here changes them.
- The memory of installed filters is not counted against the user who installed them (at most 256 KB a thread's chain).
- A process in a pid namespace still *sees* other processes of its jail in `/proc` and with `kill(pid, 0)` answered
  "no permission"; it cannot touch them. Chromium's renderers have no `/proc` at that point.
- Process groups and sessions are not translated for number 1, and a process in a pid namespace cannot name a group
  to get a file's signals.
- It is new kernel code that a hostile page talks to directly. The jail around Edge stays, and stays the outer wall.

## Two settings, kept to the sandbox

`files/pangeahills_linux` sets them when it loads the layer, and says so if it could not:

- `security.bsd.unprivileged_chroot=1`: FreeBSD's own switch; chroot without root, for a process that can gain no rights
  by starting another program (no-new-privileges).
- `kern.chroot_allow_open_directories=2`: chroot although folders are held open, also for a process that is already in
  a chroot or jail. Chromium holds `/proc` open while it shuts itself in.

Both are settings for every program on the computer, which no program but a sandbox should get anything from. So the
layer's MAC policy (`linux_ns_check_chroot`) is asked on every chroot and gives the rest of the computer FreeBSD's
defaults back:

- without privilege, only a Linux program in a user namespace of its own changes its root, and only once (its root must
  still be its jail's, or the computer's);
- with privilege, a program that is already in a changed root or a jail and holds a folder open does not (what
  `kern.chroot_allow_open_directories=1`, FreeBSD's default, says).

`sysctl compat.linux.sandbox_chroot_any=1` switches that off, for someone who wants the two settings for every program.
What the settings could open at all is little, since FreeBSD stops every step up at the first changed root and at a
jail's root whatever folder is held; the policy is there so that nobody has to work that out for each program.

`service pangeahills_linux status` (and `./linux-sandbox/install.sh status`) answers 0 only when all four modules in the
kernel are this package's and both settings are made. A layer that is only partly loaded (one module failed) is reported
as such, and Edge's launcher then runs Edge without its own sandbox: it asks this status.

## Build, install, remove

    sudo pkg install FreeBSD-src-sys
    ./linux-sandbox/build.sh
    sudo ./linux-sandbox/install.sh

and restart. `./linux-sandbox/install.sh status` says which layer is loaded; `python3.12 actions/try_edge.py` on the
desktop proves Edge's sandbox from the kernel's side (every page process under a filter, in its namespaces).

The modules fit one kernel only. `built-for` holds its name (`uname -v`), and `pangeahills_linux` loads them on no other.

**An update of FreeBSD's kernel is taken care of by the update button** (`pangeahills-update`, `pangeahills-root`): the kernel
and its sources (`FreeBSD-src-sys`, a package like any other) are renewed together, and right after that, before the
restart, the layer is built for the new kernel and installed, from root's own copy of this folder
(`/usr/local/share/pangeahillsbsd/linux-sandbox`, put there by `actions/install.py system`). One restart, and Edge keeps
its sandbox. The card says so beforehand, and the last line says how it went.

When that cannot be done (the patch does not fit the new sources, as with a new FreeBSD release, which needs a patch
of its own in `patches/`), the update still goes through. FreeBSD's own layer is then loaded at the next start and Edge
starts with `--no-sandbox` in its jail, as before. The update says so in capitals, the button keeps a dot with
"Edge's sandbox needs an update" until it is built, and Edge's log (`/var/log/pangeahillsbsd/edge.log`) says on every start
which way it runs. The same holds when the kernel was renewed by other means (`pkg upgrade` by hand): the button
notices, and Update… builds the layer. By hand it is `./linux-sandbox/build.sh` and `sudo ./linux-sandbox/install.sh`;
both build for the kernel the computer starts with next, so they can be run before the restart.

`sudo ./linux-sandbox/install.sh remove` and a restart bring FreeBSD's own layer back. If the computer does not come up
with the layer: at the loader's menu choose single user, then `sysrc pangeahills_linux_enable=NO` and restart.

## The log

`/var/log/pangeahills-linux.log` gets one line of JSON a minute (`files/pangeahills-linux-log`, started by cron from
`/usr/local/etc/cron.d/pangeahills-linux`; a new file at 1 MB, seven old ones kept). It only looks. In each line:

- `layer` (`ours`, `stock`, `mixed`, `none`), `version`, `settings` (the two for chroot and the layer's own are made);
- `linux`: how many Linux programs run; `filtered`, `user_ns`, `inner`: how many are under a seccomp filter, in a
  user namespace, and made inside a pid namespace;
- `edge`, `chrome`: how many of them run in that browser's room, and `edge_filtered`, `chrome_filtered`: how many of
  those under a filter. A browser that is open with none is named in `problems` (`edge-unsandboxed`, `chrome-unsandboxed`);
- `ns`, `seccomp`, `seccomp_bytes`: what the layer holds in the kernel's memory. With no Linux program left it is 0;
- `kills`, `logged`, `ended`: what the kernel said since the line before: a call a filter killed, one it logged, a
  program in a jail that ended by a signal; the last three of each in `kills_last` and so on;
- `panics`, and `panic_new` with the kernel's reason when the computer has come back from one;
- `problems`: what is wrong in this one look, by name. Empty is good.

`sudo /usr/local/libexec/pangeahillsbsd/pangeahills-linux-log --show` prints the line for now and writes nothing.
`tail -f /var/log/pangeahills-linux.log` is the watch. Nothing leaves the computer by itself: who wants to be told reads
the file (a watchdog elsewhere, say, once an hour, which says nothing when the computer is off).

## Tests

All are plain Linux programs in `tests/`; build them on any Linux (`cc -static -O1 -o sc sc.c -lpthread`, the same for
`st`; `cc -static -O1 -o ns ns.c`, the same for `fz`) and run them as an ordinary user, on Linux and here.

- `sc` (seccomp, 27 checks) and `ns` (namespaces, 18 checks) say the same on both. Four checks are for this layer
  only and are counted as skipped on Linux (a FreeBSD program started under a filter, in a namespace, or by a
  namespace's process 1, which want one at `/native/true`; a sandbox changing its root a second time). One more is
  skipped on a Linux that runs out of memory for filters before their lengths count (seen on Debian's 6.12: three
  programs of 4,096 instructions and no more). `ns` wants `/proc/self/fd` to be real
  (`mount -t fdescfs -o linrdlnk,nodup`).
- `fz FIRST COUNT` makes filter programs at random (sound ones, nearly sound ones, nonsense), installs them, makes a
  few calls and prints what came of it. Everything follows from the case's number, so the output on Linux and here must
  be the same line for line: `./fz 0 300000 | md5sum` on both. This is how the scratch-memory rule and Linux's way
  with shifts by 32 and more were found.
- `st SECONDS` is stress: threads and processes installing filters, calling, starting, ending and being killed at once,
  threads that take a filter of their own and end while another asks for one for all of them, and pid namespaces
  whose first process ends while its members make more. It is for a kernel that checks.

Run on 2026-12-28, on Linux 6.12 and on this layer (15.2.3, as packaged): `sc` 27 good, `ns` 18 good; 900,000 cases
of `fz` the same on both. Under FreeBSD's checking kernels, with the tests, `fz`, `st` and Edge's trial with a window:
INVARIANTS and WITNESS (run on 15.2.2) found no assertion and no lock order problem in this code (the lock order
reports that came are FreeBSD's own, while unmounting and in resource accounting); KASAN, which sees every read and
write outside what was allocated, found nothing in this code as it is now, and nothing was left allocated.

Who has read it. Two reviews by other models than its author, both of the patch as a text, without running it:

- Codex: the scripts, the settings and how it compares with Linux. Ten findings, all mended in 15.2.2.
- GPT-6.2 Sol, of the version before 15.2.2: the filter checker and interpreter, who owns a filter through fork,
  clone, exec and exit, and the locking of those paths. Seven findings, all mended by 15.2.3:
  - A thread's record was read after the lock that kept it was dropped (`TSYNC` naming a thread that went its own
    way). KASAN had not seen it; with the gap held open for two ticks it reported it 310 times in twenty seconds,
    and nothing since the id is read under the lock.
  - A process added to a pid namespace while its process 1 ended could be missed (found in testing as well, mended
    in 15.2.2), and process 1 turning into a FreeBSD program ended alone, leaving its namespace's processes. Both
    ends now go the same way, and `ns` checks the second.
  - A new process's records could be found half made. They are filled first and stored whole, under its lock.
  - Capabilities and namespace flags were written without the lock their readers take. The rules are written down at
    the top of `linux_ns.c` and kept.
  - `prlimit64` did not know process 1 by that number; nor did `ioprio_get`/`ioprio_set`, `kcmp`, `ptrace` and the
    processor-time clocks, which were found on the way.
  - The scratch-memory rule (15.2.2) and the count of how much filter fits, which was four instructions short.

What has not been done: nobody has gone through every system call for what it lets a filtered or namespaced program
reach, or through every lock order; the modules have not been unloaded with a sandbox running (the start script never
does that; `install.sh remove` asks for a restart). Sol's review names these as outside what it covered.

## Whose work this stands on

The patch and the files beside it were designed and written by Tim Bennett together with Claude (Anthropic's AI
model, as coding agent); the copyright is Tim Bennett's.

FreeBSD's Linux layer (BSD-2-Clause; the patch is under the same licence). The behaviour was taken from Linux's manual
pages (seccomp(2), user_namespaces(7), pid_namespaces(7)) and from reading what Chromium's sandbox asks for
(`sandbox/linux/` in Chromium's sources, BSD-3-Clause); no code of either is in it. The rule for scratch memory is
Linux's (a word is read only where every way there has written it); the function that checks it was written by
someone given that rule in plain words and nothing of Linux's code, and `fz` holds it to the same answers.
