#!/bin/sh
# Builds PangeaHillsBSD's Linux layer for the FreeBSD kernel that runs on this computer, as one package. Run as an ordinary user:
#   ./linux-sandbox/build.sh        writes out/pangeahillsbsd-linux-sandbox-VERSION.pkg; installs and loads nothing
# It is FreeBSD's own Linux layer (the modules linux_common, linux64, linux, linprocfs) with patches/freebsd-*.patch on top:
# seccomp filters and the namespaces a browser's sandbox asks for. See README.md. The kernel itself stays FreeBSD's GENERIC.
# Needs FreeBSD's kernel sources of exactly this kernel:  sudo pkg install FreeBSD-src-sys
# It is built for the kernel the computer starts with next (/boot/kernel/kernel): after an update of FreeBSD that is the new
# one, before the restart. The update button does that by itself (pangeahills-root, with the copy of this folder that
# browser/install.py system puts in /usr/local/share/pangeahillsbsd/linux-sandbox); modules for another kernel are never loaded.
set -eu
REVISION=5
MODULES="linux_common linux64 linux linprocfs"
here=$(cd "$(dirname "$0")" && pwd); src=/usr/src/sys
at=/boot/modules/pangeahillsbsd-linux
fail() { echo "$*"; exit 1; }
if [ "$(id -u)" = 0 ]; then                                  # only the installed copy, for the update: root's own files in, root's own folder to work in
    [ "$here" = /usr/local/share/pangeahillsbsd/linux-sandbox ] || fail "run this as yourself, not with sudo"
    work=/var/db/pangeahillsbsd/linux-layer/work; out=/var/db/pangeahillsbsd/linux-layer/out
    mkdir -p -m 700 /var/db/pangeahillsbsd/linux-layer
else
    work=$here/work; out=$here/out
fi
stage=$work/stage

kernel=$(strings -a /boot/kernel/kernel | sed -n 's/^@(#)\(FreeBSD .*\)$/\1/p' | head -n 1)      # as uname -v says it once that kernel runs
[ -n "$kernel" ] || fail "/boot/kernel/kernel does not say which kernel it is"
release=${kernel#FreeBSD }; release=${release%%[- ]*}        # 15.2
ident=${kernel##* }
[ "$(uname -m)" = amd64 ] || fail "only for amd64"
[ "$ident" = GENERIC ] || fail "the kernel is not FreeBSD's GENERIC but $ident: the modules would not fit it"
patch=$here/patches/freebsd-$release.patch
[ -f "$patch" ] || fail "there is no patch for FreeBSD $release yet (patches/)"
[ -f "$src/compat/linux/linux_emul.c" ] || fail "FreeBSD's kernel sources are not in $src: sudo pkg install FreeBSD-src-sys"
# the sources must be this kernel's: a module built from others can bring the computer down
if pkg query %v FreeBSD-kernel-generic >/dev/null 2>&1; then
    [ "$(pkg query %v FreeBSD-src-sys 2>/dev/null)" = "$(pkg query %v FreeBSD-kernel-generic)" ] ||
        fail "the kernel sources (FreeBSD-src-sys $(pkg query %v FreeBSD-src-sys 2>/dev/null)) are not those of the kernel (FreeBSD-kernel-generic $(pkg query %v FreeBSD-kernel-generic)): sudo pkg upgrade FreeBSD-src-sys"
fi
grep -q "^REVISION=\"$release\"" "$src/conf/newvers.sh" || fail "the kernel sources in $src are not FreeBSD $release"

echo "== sources: a copy of $src, with $(basename "$patch")"
rm -rf "$work"; mkdir -p "$work/src" "$work/obj" "$out"
cp -R "$src" "$work/src/sys"
[ -f /usr/include/limits.h ] || fail "the C headers are not installed (/usr/include)"
ln -s /usr/include "$work/src/include"                       # the part of the layer that runs inside the Linux program (vdso) is built with them
patch -s -p1 -d "$work/src" < "$patch" || fail "the patch does not fit these sources"
if find "$work/src/sys" -name '*.rej' | grep -q .; then fail "the patch did not fit these sources"; fi
find "$work/src/sys" -name '*.orig' -newer "$work/obj" -delete        # patch's own copies of what it changed

for m in $MODULES; do
    echo "== $m"
    mkdir -p "$work/obj/$m"
    ( cd "$work/src/sys/modules/$m" && nice make -j"$(sysctl -n hw.ncpu)" SRCTOP="$work/src" SYSDIR="$work/src/sys" MAKEOBJDIR="$work/obj/$m" ) > "$work/$m.log" 2>&1 ||
        { echo "FAILED; from $work/$m.log:"; grep -n -A3 -E ': error|\*\*\*' "$work/$m.log" | head -40; tail -5 "$work/$m.log"; exit 1; }
    [ -f "$work/obj/$m/$m.ko" ] || fail "$m.ko was not built"
done

echo "== package"
mkdir -p "$stage$at" "$stage/etc/rc.d" "$stage/usr/local/share/licenses/pangeahillsbsd-linux-sandbox"
for m in $MODULES; do install -m 555 "$work/obj/$m/$m.ko" "$stage$at/$m.ko"; done
printf '%s\n' "$kernel" > "$stage$at/built-for"              # the one kernel these are for; pangeahills_linux loads them on no other
# in /etc/rc.d, not /usr/local/etc/rc.d: FreeBSD loads its own Linux layer before it looks into the second (rc.d/linux, rc.d/kld)
install -m 555 "$here/files/pangeahills_linux" "$stage/etc/rc.d/pangeahills_linux"
# the log: one line a minute by cron, which finds the entry by itself (files/pangeahills-linux-log)
mkdir -p "$stage/usr/local/libexec/pangeahillsbsd" "$stage/usr/local/etc/cron.d" "$stage/usr/local/etc/newsyslog.conf.d"
install -m 555 "$here/files/pangeahills-linux-log" "$stage/usr/local/libexec/pangeahillsbsd/pangeahills-linux-log"
install -m 644 "$here/files/pangeahills-linux.cron" "$stage/usr/local/etc/cron.d/pangeahills-linux"
install -m 644 "$here/files/pangeahills-linux.newsyslog" "$stage/usr/local/etc/newsyslog.conf.d/pangeahills-linux.conf"
install -m 444 "$patch" "$here/README.md" "$stage/usr/local/share/licenses/pangeahillsbsd-linux-sandbox/"
[ ! -f "$src/../COPYRIGHT" ] || install -m 444 "$src/../COPYRIGHT" "$stage/usr/local/share/licenses/pangeahillsbsd-linux-sandbox/FreeBSD-COPYRIGHT"
{ cat <<M
name: pangeahillsbsd-linux-sandbox
version: "${release}.${REVISION}"
origin: emulators/pangeahillsbsd-linux-sandbox
comment: "FreeBSD's Linux layer with seccomp filters and namespaces, built for PangeaHillsBSD"
desc: "The kernel modules linux_common, linux64, linux and linprocfs of FreeBSD $release with PangeaHillsBSD's patch: seccomp filter mode and the user, pid and net namespaces a browser's sandbox asks for. Built for the kernel: $kernel. Loaded at the start by pangeahills_linux, and only on that kernel. Not an official FreeBSD package."
maintainer: root@localhost
www: "https://www.freebsd.org/"
categories: [emulators]
licenses: [BSD2CLAUSE]
prefix: /
M
} > "$work/manifest"
{ echo "@owner root"; echo "@group wheel"; (cd "$stage" && find . \( -type f -o -type l \) | sed 's/^\.//' | sort); } > "$work/plist"
rm -f "$out"/pangeahillsbsd-linux-sandbox-*.pkg "$out"/*.sha256
pkg create -M "$work/manifest" -p "$work/plist" -r "$stage" -o "$out"
p=$(ls "$out"/pangeahillsbsd-linux-sandbox-*.pkg); sha256 -q "$p" > "$p.sha256"
if strings "$stage$at"/*.ko | grep -q "$work"; then echo "note: the modules name the folder they were built in"; fi
rm -rf "$work/src" "$work/obj" "$stage"                       # a third of a gigabyte; what each step said stays in $work
ls -l "$out"
echo "Built for: $kernel"
[ "$(id -u)" = 0 ] || echo "Next:  sudo ./linux-sandbox/install.sh"
