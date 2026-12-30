#!/bin/sh
# Puts the built package on this computer, or takes it away again. Needs sudo:
#   sudo ./krdp/install.sh            install (nothing starts by itself)
#   sudo ./krdp/install.sh remove
set -eu
[ "$(id -u)" = 0 ] || { echo "run this with sudo"; exit 1; }
if [ "${1-}" = remove ]; then pkill -TERM -x krdpserver || true; exec pkg delete -y pangeahillsbsd-krdp; fi
here=$(cd "$(dirname "$0")" && pwd)
p=$(ls -t "$here"/out/pangeahillsbsd-krdp-*.pkg 2>/dev/null | head -1)
[ -n "$p" ] || { echo "there is no package yet: run  ./krdp/build.sh  as yourself first"; exit 1; }
[ ! -f "$p.sha256" ] || [ "$(sha256 -q "$p")" = "$(cat "$p.sha256")" ] || { echo "$p is damaged"; exit 1; }
pkg install -y "$p"
pkg check -s pangeahillsbsd-krdp
if ldd /usr/local/bin/krdpserver | grep "not found"; then echo "a library is missing"; exit 1; fi
echo "Installed. In the start menu: Remote Desktop Server. Nothing runs until you start it."
