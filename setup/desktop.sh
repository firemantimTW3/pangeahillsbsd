#!/bin/sh
# From a plain FreeBSD 15.2 to KDE Plasma on Wayland, on a real computer or in a virtual machine. The first step of PangeaHillsBSD; ./install comes after.
#   su -                                             (root, because a plain FreeBSD has no sudo yet)
#   sh /home/YOU/pangeahillsbsd/setup/desktop.sh YOU    then restart
# Everyone who will sign in to the desktop is named, YOU first:  desktop.sh YOU SOMEONE-ELSE . Only who may use the graphics card
# (the group video) gets a desktop; the others see the login screen come back. Later:  pw groupmod video -m NAME
# Safe to run again. The way back: choose the boot environment before-kde in the boot menu.
# Graphics: NVIDIA cards that driver 620 supports (Turing, 2018, and newer), and the VirtIO display of a virtual machine,
# whose driver is built here from source (vm-graphics/, some minutes). Intel and AMD graphics get FreeBSD's own driver
# package: i915kms for Intel, amdgpu for AMD's cards and radeonkms for AMD's older ones (radeon-ids.txt says which).
# --graphics nvidia|virtio|intel|amd|amdgpu|radeon|none overrides the look at the card.
# Programs: Firefox, Chromium and LibreOffice besides KDE's own; --no-office leaves LibreOffice out.
set -eu
say() { printf '\n== %s\n' "$*"; }
stop() { echo "STOPPED: $*" >&2; exit 1; }
user=; others=; graphics=; office=yes
while [ $# -gt 0 ]; do case $1 in
    --graphics) graphics=${2-}; shift 2 || stop "--graphics needs nvidia, virtio, intel, amd, amdgpu, radeon or none" ;;
    --no-office) office=no; shift ;;
    -*) stop "unknown option $1" ;;
    *) if [ -z "$user" ]; then user=$1; else others="$others $1"; fi; shift ;;
esac; done
[ "$(id -u)" = 0 ] || stop "run this as root (su -)"
[ -n "$user" ] || stop "say who will use the desktop:  sh $0 YOUR-LOGIN-NAME"
for u in $user $others; do id "$u" >/dev/null 2>&1 && [ "$u" != root ] || stop "there is no ordinary user called $u"; done
[ "$(uname -m)" = amd64 ] || stop "this is for 64-bit Intel and AMD computers"
[ "$(uname -K)" -ge 1502000 ] && [ "$(uname -K)" -lt 1600000 ] || stop "this is for FreeBSD 15.2 or a later 15, not $(uname -r)"

if [ -z "$graphics" ]; then
    vendors=$(pciconf -l | awk '$2 ~ /^class=0x03/ { for (i = 2; i <= NF; i++) if ($i ~ /^vendor=/) print substr($i, 8) }')
    case $vendors in
        *0x10de*) graphics=nvidia ;;
        *0x1002*) graphics=amd ;;                      # before Intel: a card that was put in beside the processor's own graphics
        *0x8086*) graphics=intel ;;
        *0x1af4*) graphics=virtio ;;
        *0x1234*|*0x15ad*|*0x80ee*|*0x1b36*) stop "this virtual machine has a display the desktop cannot draw on (saw: $vendors). Give it a VirtIO display (Proxmox: Hardware, Display, VirtIO-GPU) and start it again" ;;
        *) stop "no graphics card this knows (saw: ${vendors:-none}). It knows NVIDIA, AMD, Intel and the VirtIO display of a virtual machine" ;;
    esac
fi
here=$(cd "$(dirname "$0")" && pwd)
if [ "$graphics" = amd ]; then      # which of AMD's two drivers: the older one has a closed list of cards, the newer one has the rest
    card=$(pciconf -l | awk '$2 ~ /^class=0x03/ && /vendor=0x1002/ { for (i = 2; i <= NF; i++) if ($i ~ /^device=/) print substr($i, 8) }' | head -n 1)
    [ -n "$card" ] || stop "--graphics amd, and no AMD graphics card is here: say amdgpu or radeon"
    if grep -qix "$card" "$here/radeon-ids.txt"; then graphics=radeon; else graphics=amdgpu; fi
fi
case $graphics in nvidia|virtio|intel|amdgpu|radeon|none) ;; *) stop "--graphics is nvidia, virtio, intel, amd, amdgpu, radeon or none" ;; esac
case $graphics in intel) module=i915kms; firmware=intel ;; amdgpu) module=amdgpu; firmware=amd ;; radeon) module=radeonkms; firmware=radeon ;; *) module= ;; esac
if [ $graphics = virtio ]; then
    [ "$(uname -K)" = 1502000 ] || stop "the VirtIO display driver is written for FreeBSD 15.2 only, this is $(uname -r)"
    command -v cc >/dev/null || stop "the VirtIO display driver is built here and there is no compiler: pkg install FreeBSD-clang FreeBSD-lld, then again"
    su -m "$user" -c "test -r '$here/vm-graphics/build.sh'" || stop "$user cannot read $here: put this folder in the home of $user"
fi
# The T400 shows no mouse pointer unless the desktop draws it itself. Seen on that card only, so only it gets the fix.
soft_pointer=no; if pciconf -l | grep -q 'vendor=0x10de device=0x1ff2'; then soft_pointer=yes; fi
echo "user $user, graphics $graphics, pointer drawn by the desktop: $soft_pointer"
[ -z "$module" ] || echo "NOTE: $graphics graphics (driver $module) is new here and has been tried on few computers. If no desktop comes after the restart, choose before-kde in the boot menu, and tell us what card it was."

say "1/6 snapshot of the system as it is now"
bectl check >/dev/null 2>&1 || stop "no boot environments here: install FreeBSD on ZFS. Nothing was changed"
bectl list -H | cut -f1 | grep -qx before-kde || bectl create before-kde
bectl list

say "2/6 packages: the latest set, FreeBSD itself stays on its release"
export ASSUME_ALWAYS_YES=yes
pkg -N >/dev/null 2>&1 || pkg bootstrap -y
mkdir -p /usr/local/etc/pkg/repos
base=no; if pkg info -e FreeBSD-runtime; then base=yes; fi       # FreeBSD itself installed as packages
cat > /usr/local/etc/pkg/repos/FreeBSD.conf <<R
FreeBSD-ports: { url: "pkg+https://pkg.FreeBSD.org/\${ABI}/latest" }
FreeBSD-ports-kmods: { url: "pkg+https://pkg.FreeBSD.org/\${ABI}/kmods_latest_\${VERSION_MINOR}" }
FreeBSD-base: { enabled: $base }
R
pkg update -f

say "3/6 sudo for $user"
pkg install -y -r FreeBSD-ports sudo python312
rule=/usr/local/etc/sudoers.d/$user
if [ ! -e "$rule" ]; then
    printf '%s ALL=(ALL:ALL) ALL\n' "$user" > "$rule.new"; chmod 440 "$rule.new"
    visudo -cf "$rule.new" >/dev/null || { rm -f "$rule.new"; stop "the sudo rule did not pass its check"; }
    mv "$rule.new" "$rule"
fi
for u in $user $others; do pw groupmod video -m "$u"; done      # without it KWin finds no screen and the login screen comes back

say "4/6 KDE (about 2 GB to download)"
pkg install -y -r FreeBSD-ports plasma6-plasma-workspace plasma6-plasma-desktop plasma6-kwin plasma6-systemsettings \
  plasma6-breeze-qt6 plasma6-kscreen plasma6-kscreenlocker plasma6-powerdevil plasma6-plasma-pa \
  plasma6-polkit-kde-agent-1 plasma6-xdg-desktop-portal-kde plasma6-kde-cli-tools plasma6-plasma-integration-qt6 \
  plasma6-kde-gtk-config plasma6-breeze-gtk plasma6-kglobalacceld plasma6-kactivitymanagerd plasma6-kpipewire \
  plasma6-milou plasma6-kmenuedit plasma6-kinfocenter plasma6-sddm-kcm \
  konsole dolphin plasma6-spectacle ark kate firefox mesa-dri sddm
# FreeBSD's newest set lacks Chromium on days when its build failed; the desktop does not wait for it
pkg install -y -r FreeBSD-ports chromium || echo "NOTE: no Chromium today; later:  sudo pkg install chromium"
# The office suite, whole (Writer, Calc, Impress, Draw, Base, Math). About 1.5 GB on the disk; --no-office leaves it out
[ $office = no ] || pkg install -y -r FreeBSD-ports libreoffice || echo "NOTE: no LibreOffice today; later:  sudo pkg install libreoffice"

say "5/6 graphics driver"
# One driver is loaded at the start, the one for the card that is here now. A card that was changed since an earlier
# run leaves its driver's name behind, and that driver would be loaded for a card that is gone (seen: NVIDIA's for a Radeon).
loads() {
    for other in nvidia-drm i915kms amdgpu radeonkms virtio_gpu_drm; do
        [ "$other" = "$1" ] || case " $(sysrc -qn kld_list || true) " in *" $other "*) sysrc kld_list-="$other"; echo "no longer loaded at the start: $other" ;; esac
    done
    case " $(sysrc -qn kld_list || true) " in *" $1 "*) ;; *) sysrc kld_list+=" $1" ;; esac
}
if [ $graphics = nvidia ]; then
    pkg install -y nvidia-driver nvidia-drm-612-kmod
    # The driver's two halves refuse to work together unless their versions are the same.
    d=$(pkg query %v nvidia-driver); d=${d%%[_,]*}
    for p in nvidia-kmod nvidia-drm-612-kmod; do k=$(pkg query %v $p); case $k in "$d".*) echo "ok       $p $k" ;;
        *) stop "nvidia-driver is $d but $p is $k: FreeBSD's packages are between two versions. Try again in a day; do not restart into this" ;; esac; done
    echo 'hw.nvidiadrm.modeset="1"' > /boot/loader.conf.d/pangeahillsbsd-nvidia.conf
    loads nvidia-drm
fi
if [ -n "$module" ]; then
    # FreeBSD's own driver package holds all three drivers; the firmware a card needs comes in packages of its own, one per chip.
    pkg install -y drm-612-kmod
    pkg install -y -g "gpu-firmware-$firmware-kmod-*"
    # At rc time, never from loader.conf (FreeBSD's handbook)
    loads $module
fi
if [ $graphics = virtio ]; then
    # Built as $user, not as root. A second run builds again only after a new FreeBSD or a new driver version.
    work=/var/db/pangeahillsbsd/vm-graphics; mark="$(freebsd-version -k) $(cksum < "$here/vm-graphics/port/distinfo")"
    mkdir -p $work; chown "$user" $work
    if [ "$(cat $work/built 2>/dev/null)" != "$mark" ]; then
        echo "building the display driver from source; this takes some minutes"
        su -m "$user" -c "sh '$here/vm-graphics/build.sh' $work" || stop "the display driver did not build (see $work/make.log); nothing of it was installed"
        echo "$mark" > $work/built
    fi
    for m in dmabuf drm ttm virtio_gpu_drm; do [ -s $work/out/$m.ko ] || stop "the build left no $m.ko"; done
    for m in dmabuf drm ttm virtio_gpu_drm; do install -o root -g wheel -m 555 $work/out/$m.ko /boot/modules/; done
    kldxref /boot/modules
    # At rc time, never from loader.conf (the driver's own notes)
    loads virtio_gpu_drm
fi
if grep -q Intel /var/run/dmesg.boot; then
    case " $(sysrc -qn kld_list || true) " in *" coretemp "*) ;; *) sysrc kld_list+=" coretemp" ;; esac      # processor temperature
fi

say "6/6 login screen on Wayland"
pointer=; [ $soft_pointer = no ] || pointer='env KWIN_FORCE_SW_CURSOR=1 '
mkdir -p /usr/local/etc/sddm.conf.d /etc/xdg/plasma-workspace/env
cat > /usr/local/etc/sddm.conf.d/10-wayland.conf <<S
# From the FreeBSD sddm port's own sddm.conf: the login screen on KWin, without X.org
[General]
DisplayServer=wayland
GreeterEnvironment=QT_WAYLAND_SHELL_INTEGRATION=layer-shell

[Wayland]
CompositorCommand=${pointer}dbus-run-session ck-launch-session -- kwin_wayland --drm --no-lockscreen --no-global-shortcuts

[Theme]
Current=breeze
S
# /etc/xdg and not /usr/local/etc/xdg: Plasma reads these files before it knows of the second one (seen with truss, 6.8.4)
env=/etc/xdg/plasma-workspace/env/pangeahillsbsd-pointer.sh
if [ $soft_pointer = yes ]; then echo 'export KWIN_FORCE_SW_CURSOR=1' > $env; else rm -f $env; fi
sysrc dbus_enable=YES sddm_enable=YES
sysrc ntpd_enable=YES ntpd_sync_on_start=YES        # the right time: sign-ins and logs need it

say "check"
bad=0
set -- /usr/local/bin/kwin_wayland /usr/local/bin/startplasma-wayland /usr/local/bin/sddm /usr/local/bin/python3.12 /usr/local/bin/sudo \
    /usr/local/share/sddm/themes/breeze/Main.qml /usr/local/share/wayland-sessions/plasma.desktop
[ $graphics != virtio ] || set -- "$@" /boot/modules/virtio_gpu_drm.ko /boot/modules/drm.ko /boot/modules/ttm.ko /boot/modules/dmabuf.ko
[ $graphics != nvidia ] || set -- "$@" /boot/modules/nvidia.ko /boot/modules/nvidia-modeset.ko /boot/modules/nvidia-drm.ko /boot/modules/drm.ko
[ -z "$module" ] || set -- "$@" /boot/modules/$module.ko /boot/modules/drm.ko
for f in "$@"; do if [ -e "$f" ]; then echo "ok       $f"; else echo "MISSING  $f"; bad=1; fi; done
[ $bad = 0 ] || stop "something is missing; do not restart yet"
echo; echo "All steps finished. Restart with:  shutdown -r now"
