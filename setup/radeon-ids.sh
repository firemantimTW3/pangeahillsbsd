#!/bin/sh
# Writes setup/radeon-ids.txt anew from the driver's own table. Needs the network; run by hand when drm-kmod moves on.
set -eu
url=https://raw.githubusercontent.com/freebsd/drm-kmod/6.12-lts/include/drm/drm_pciids.h
sed -n '1,/^$/p' "$(dirname "$0")/radeon-ids.txt" | grep '^#'
if command -v fetch >/dev/null; then fetch -qo - "$url"; else curl -fsS "$url"; fi |
    grep -o '{0x1002, 0x[0-9A-Fa-f]*' | awk '{ print tolower($2) }' | sort -u
