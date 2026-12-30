#!/bin/sh
# Puts the built Linux layer on this computer, or takes it away again. Needs sudo:
#   sudo ./linux-sandbox/install.sh            install; it is loaded at the next start of the computer, not before
#   sudo ./linux-sandbox/install.sh remove     FreeBSD's own Linux layer again, from the next start on
#   ./linux-sandbox/install.sh status          which one is loaded now
set -eu
if [ "${1-}" = status ]; then exec /usr/sbin/service pangeahills_linux onestatus; fi
[ "$(id -u)" = 0 ] || { echo "run this with sudo"; exit 1; }
if [ "${1-}" = remove ]; then pkg delete -y pangeahillsbsd-linux-sandbox; echo "Removed. Restart the computer: until then the modules that are loaded stay loaded."; exit 0; fi
here=$(cd "$(dirname "$0")" && pwd)
p=$(ls -t "$here"/out/pangeahillsbsd-linux-sandbox-*.pkg 2>/dev/null | head -1)
[ -n "$p" ] || { echo "there is no package yet: run  ./linux-sandbox/build.sh  as yourself first"; exit 1; }
[ ! -f "$p.sha256" ] || [ "$(sha256 -q "$p")" = "$(cat "$p.sha256")" ] || { echo "$p is damaged"; exit 1; }
pkg install -f -y "$p"                                       # -f: built again for a new kernel it has the same version
pkg check -s pangeahillsbsd-linux-sandbox
built=$(cat /boot/modules/pangeahillsbsd-linux/built-for)
next=$(strings -a /boot/kernel/kernel | sed -n 's/^@(#)\(FreeBSD .*\)$/\1/p' | head -n 1)
[ "$built" = "$next" ] || { echo "It was built for another kernel than the one this computer starts with:"; echo "  built for: $built"; echo "  kernel:    $next"; echo "It will not be loaded. Build it again on this computer."; exit 1; }
echo "Installed. Restart the computer; then  ./linux-sandbox/install.sh status  says which Linux layer is loaded,"
echo "and Edge starts with its own sandbox (python3.12 actions/try_edge.py proves it)."
