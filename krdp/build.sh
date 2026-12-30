#!/bin/sh
# Builds KDE's remote desktop server (KRdp) for this FreeBSD as one package. Run as an ordinary user:
#   ./build.sh            writes out/pangeahillsbsd-krdp-VERSION.pkg; installs nothing
# FreeBSD has no KRdp package, and its freerdp3 comes without the server library KRdp needs. So the FreeRDP
# parts are built here too, and live in a folder of their own (lib/pangeahillsbsd-krdp) where they clash with nothing.
# Needs: cmake ninja pkgconf gettext-tools kf6-extra-cmake-modules plasma-wayland-protocols evdev-proto, and Plasma.
set -eu
[ "$(id -u)" != 0 ] || { echo "run this as yourself, not with sudo"; exit 1; }
KRDP=6.8.4;      KRDP_SUM=bbfe6ed90ebb405d5a0d46e01b4cbd198af9c286dfc98b3b93c97ba2982bfd47       # download.kde.org
FREERDP=3.35.0;  FREERDP_SUM=573106e98d0a5cc74d7321ac0966bc0a73a5e02f2c0acca72a2de30fbe39acb8    # FreeBSD's port net/freerdp3
REVISION=3
here=$(cd "$(dirname "$0")" && pwd); work=$here/work; stage=$work/stage; own=/usr/local/lib/pangeahillsbsd-krdp
mkdir -p "$work" "$here/out"; cd "$work"

get() {     # url sum
    f=${1##*/}
    [ -f "$f" ] || fetch -q -o "$f" "$1"
    [ "$(sha256 -q "$f")" = "$2" ] || { echo "$f is not the file we expect; removing it"; rm -f "$f"; exit 1; }
}
run() { log=$work/$1.log; shift; "$@" >"$log" 2>&1 || { echo "FAILED; from $log:"; grep -n -A3 -E 'error:|CMake Error' "$log" | head -40; tail -5 "$log"; exit 1; }; }

echo "== sources"
get "https://pub.freerdp.com/releases/freerdp-$FREERDP.tar.gz" $FREERDP_SUM
get "https://download.kde.org/stable/plasma/$KRDP/krdp-$KRDP.tar.xz" $KRDP_SUM
rm -rf src "$stage" build-freerdp build-krdp; mkdir src
tar xf freerdp-$FREERDP.tar.gz -C src; tar xf krdp-$KRDP.tar.xz -C src
patch -s -d src/krdp-$KRDP -p0 < "$here/patches/RdpConnection.patch"

echo "== FreeRDP $FREERDP, the server parts only"
run freerdp-configure cmake -G Ninja -S src/freerdp-$FREERDP -B build-freerdp -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=$own -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_INSTALL_RPATH=$own/lib \
    -DWITH_SERVER=ON -DWITH_SERVER_CHANNELS=ON -DWITH_SHADOW=OFF -DWITH_PROXY=OFF -DWITH_PLATFORM_SERVER=OFF \
    -DWITH_CLIENT_COMMON=OFF -DWITH_CLIENT=OFF -DWITH_X11=OFF -DWITH_WAYLAND=OFF -DWITH_KRB5=OFF -DWITH_FUSE=OFF \
    -DWITH_FFMPEG=OFF -DWITH_SWSCALE=OFF -DWITH_CUPS=OFF -DWITH_PCSC=OFF -DWITH_OPUS=OFF -DWITH_VERBOSE_WINPR_ASSERT=OFF \
    -DWITH_WINPR_TOOLS=OFF -DWITH_MANPAGES=OFF -DWITH_SAMPLE=OFF -DBUILD_TESTING=OFF
run freerdp-build nice ninja -C build-freerdp
run freerdp-install env DESTDIR="$stage" cmake --install build-freerdp

echo "== KRdp $KRDP"
# The staged FreeRDP describes itself by its final place, so its files are pointed at the stage for building.
rm -rf dev; cp -R "$stage$own" dev
grep -rl "$own" dev/lib/cmake dev/lib/pkgconfig 2>/dev/null | xargs sed -i '' "s#$own#$work/dev#g"
# KDE's build settings write a library path of their own; ours must come first, before any freerdp3 of FreeBSD's.
path="-Wl,-rpath,$own/lib:/usr/local/lib:/usr/local/lib/qt6 -Wl,-rpath-link,$work/dev/lib"
run krdp-configure cmake -G Ninja -S src/krdp-$KRDP -B build-krdp -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr/local -DKDE_INSTALL_LIBDIR=lib -DCMAKE_PREFIX_PATH="$work/dev" \
    -DCMAKE_SKIP_RPATH=ON -DCMAKE_EXE_LINKER_FLAGS="$path" -DCMAKE_SHARED_LINKER_FLAGS="$path" \
    -DCMAKE_MODULE_LINKER_FLAGS="$path" -DBUILD_TESTING=OFF -DBUILD_EXAMPLES=OFF
run krdp-build nice ninja -C build-krdp
run krdp-install env DESTDIR="$stage" cmake --install build-krdp

echo "== package"
u=$stage/usr/local
# only what runs: no headers, no build descriptions, nothing of systemd
rm -rf "$stage$own/include" "$stage$own/lib/cmake" "$stage$own/lib/pkgconfig" "$stage$own/share" "$stage$own/bin" \
    "$u/lib/cmake" "$u/lib/systemd" "$u/include"
find "$stage$own" -name '*.a' -delete
rm -f "$u/lib/libKRdp.so"
strip "$u/bin/krdpserver" "$u"/lib/libKRdp.so.*.* "$stage$own"/lib/*.so.*.*.* 2>/dev/null || true
install -m 755 "$here/files/pangeahills-rdp" "$u/bin/pangeahills-rdp"
install -m 644 "$here/files/org.pangeahillsbsd.rdp.desktop" "$u/share/applications/"
mkdir -p "$u/share/man/man1"; install -m 444 "$here/files/pangeahills-rdp.1" "$here/files/krdpserver.1" "$u/share/man/man1/"      # KDE ships no manual page
lic=$u/share/licenses/pangeahillsbsd-krdp; mkdir -p "$lic"
cp src/freerdp-$FREERDP/LICENSE "$lic/FreeRDP-LICENSE"; cp src/krdp-$KRDP/LICENSES/* "$lic/"; cp "$here/patches/RdpConnection.LICENSE" "$lic/patch-MIT.txt"
# the packages its libraries come from, asked of this computer
needs=$(find "$stage" -type f \( -name '*.so*' -o -name krdpserver \) -exec readelf -d {} + 2>/dev/null | sed -n 's/.*(NEEDED).*\[\(.*\)\].*/\1/p' | sort -u)
{ for l in $needs; do [ ! -e "$stage$own/lib/$l" ] || continue; for d in /usr/local/lib /usr/local/lib/qt6; do [ ! -e "$d/$l" ] || pkg which -q "$d/$l"; done; done | sed 's/-[^-]*$//'
  printf '%s\n' pipewire wireplumber plasma6-xdg-desktop-portal-kde kirigami-addons-qt6 libnotify; } | sort -u > deps
: > deps.lines
while read -r p; do pkg query '  "%n": {origin: "%o", version: "%v"}' "$p" >> deps.lines || pkg rquery -U '  "%n": {origin: "%o", version: "%v"}' "$p" >> deps.lines || { echo "note: $p is not here, so it is left out of the list"; }; done < deps
{ cat <<M
name: pangeahillsbsd-krdp
version: "${KRDP}_$REVISION"
origin: net/pangeahillsbsd-krdp
comment: "KDE's remote desktop server, built for PangeaHillsBSD"
desc: "KRdp $KRDP with the server parts of FreeRDP $FREERDP. Built by PangeaHillsBSD; not an official FreeBSD or KDE package."
maintainer: root@localhost
www: "https://invent.kde.org/plasma/krdp"
categories: [net]
licenselogic: multi
licenses: [LGPL21, LGPL3, APACHE20, MIT]
prefix: /usr/local
deps: {
M
cat deps.lines; echo "}"; } > manifest
{ echo "@owner root"; echo "@group wheel"; (cd "$stage" && find . \( -type f -o -type l \) | sed 's/^\.//' | sort); } > plist
pkg create -M manifest -p plist -r "$stage" -o "$here/out"
# nothing in it may point at the folder it was built in
if grep -rl "$work" "$stage" | grep .; then echo "these still name the build folder"; exit 1; fi
ls -l "$here/out"
