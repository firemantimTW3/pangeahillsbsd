#!/bin/sh
# x-helper.sh NAME: start one of Plasma's X helpers (xembedsniproxy, gmenudbusmenuproxy, kaccess) and, while it
# fails at once, try again. Plasma starts these in the same second as its X server; on FreeBSD they
# lose that race at every login, abort, and nothing restarts them. No core file is left by the losers.
ulimit -c 0
bin="${X_HELPER_BIN:-/usr/local/bin}/$1"
tries=0
while [ "$tries" -lt "${X_HELPER_TRIES:-15}" ]; do
    started=$(date +%s)
    "$bin" && exit 0                                   # ran and ended normally (logout)
    [ $(( $(date +%s) - started )) -ge 10 ] && exit 1  # it had been running: a real crash, not the race
    tries=$((tries + 1))
    sleep "${X_HELPER_WAIT:-1}"
done
exit 1
