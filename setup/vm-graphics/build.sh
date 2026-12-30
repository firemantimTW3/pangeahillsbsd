#!/bin/sh
# Graphics driver for a virtual machine with a VirtIO display (Proxmox, QEMU, virt-manager) running FreeBSD 15.2.
# FreeBSD has no such driver yet. This builds one from Daemonarchy's graphics/drm-612-kmod port (daemonarchy-ports 75b9fba3),
# which carries freebsd/drm-kmod PR #499. setup/desktop.sh runs it; by hand:  sh build.sh WORK-FOLDER
# Compiles as an ordinary user, in the folder given. Installs and loads nothing: the modules end up in WORK-FOLDER/out.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
W=${1:?say the folder to build in}; mkdir -p "$W"; cd "$W"
R=https://download.freebsd.org/releases/amd64/15.2-RELEASE
[ -f MANIFEST ] || fetch -q $R/MANIFEST
[ -f src.txz ] || fetch -q $R/src.txz
[ "$(sha256 -q src.txz)" = "$(awk '$1=="src.txz"{print $2}' MANIFEST)" ] || { echo "STEP src checksum BAD"; exit 1; }
echo "STEP source checksum ok"
[ -d usr/src/sys ] || tar -xf src.txz usr/src/sys usr/src/tools 2>/dev/null || tar -xf src.txz
grep -E '^(REVISION|BRANCH)=' usr/src/sys/conf/newvers.sh
D=drm.tgz
[ -f $D ] || fetch -q -o $D https://codeload.github.com/freebsd/drm-kmod/tar.gz/refs/tags/drm_v6.12.110_1
[ "$(sha256 -q $D)" = "$(awk '/^SHA256/{print $4}' "$here/port/distinfo")" ] || { echo "STEP driver checksum BAD"; exit 1; }
echo "STEP driver checksum ok"
rm -rf drm; mkdir drm; tar -xf $D -C drm --strip-components 1; cd drm
for p in extra-patch-drm-ioctl-dumb-render patch-amdgpu-efifb-reservation patch-daemonarchy-virtio patch-virtio-fb-object-bounds; do
  patch -s -p0 -E < "$here/port/files/$p" || { echo "STEP patch $p FAILED"; exit 1; }; echo "STEP patched $p"; done
find . -name '*.rej' | head
mkdir -p obj; export MAKEOBJDIRPREFIX=$PWD/obj SYSDIR=$W/usr/src/sys
for f in virtgpu_drv virtgpu_ioctl; do echo "CFLAGS.$f.c+= -include $here/compat_15.h" >> virtio/Makefile; done
make KMODS="dmabuf ttm drm virtio" SYSDIR=$SYSDIR obj > ../obj.log 2>&1
echo "STEP compiling $(date +%T)"
make -j"$(sysctl -n hw.ncpu)" KMODS="dmabuf ttm drm virtio" SYSDIR=$SYSDIR NO_XREF=yes > ../make.log 2>&1 || { echo "STEP compile FAILED $(date +%T)"; grep -nE "error:|\*\*\*" ../make.log | head -20; exit 1; }
echo "STEP compiled $(date +%T)"; rm -rf ../out; mkdir ../out; find obj -name '*.ko' -exec cp {} ../out/ \;
cc -std=c11 -Wall -Wextra -Werror tests/test_virtio_fb_layout.c -o obj/fbtest && obj/fbtest
ls -l ../out
