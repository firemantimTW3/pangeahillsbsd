#!/bin/sh
# A private, invisible Plasma session for tests: its own home, runtime folder, message bus and KWin.
# It never touches the desktop of whoever is logged in.
#   vm-session.sh DIR CMD [ARGS...]     run CMD inside it; everything is stopped when CMD ends
# DIR becomes the test home (kept, so results can be read). SHELL_TOO=1 also starts plasmashell and kded.
# Screenshot from CMD:  spectacle -b -n -f -o FILE
set -eu
D=$1; shift
mkdir -p "$D/home" "$D/run"; chmod 700 "$D/run"
exec env -i PATH=/usr/local/bin:/usr/bin:/bin:/usr/local/sbin:/usr/sbin:/sbin CARD="${CARD:-}" USER="$(id -un)" LOGNAME="$(id -un)" \
  HOME="$D/home" XDG_RUNTIME_DIR="$D/run" LANG=en_US.UTF-8 XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=6 \
  XDG_SESSION_TYPE=wayland QT_QPA_PLATFORM=wayland WAYLAND_DISPLAY=bf-test SHELL_TOO="${SHELL_TOO:-}" SIZE="${SIZE:-1280x800}" \
  XDG_DATA_DIRS="${EXTRA_DATA:+$EXTRA_DATA:}/usr/local/share:/usr/share" XDG_CONFIG_DIRS="${EXTRA_CONFIG:+$EXTRA_CONFIG:}/usr/local/etc/xdg:/etc/xdg" \
  LIBGL_ALWAYS_SOFTWARE=1 KWIN_COMPOSE="${KWIN_COMPOSE:-}" EXTRA_ENV_FILE="${EXTRA_ENV_FILE:-}" \
  dbus-run-session --dbus-daemon="$(dirname "$(realpath "$0")")/vm-bus.sh" -- sh -c '
    ulimit -c 0
    [ -z "$EXTRA_ENV_FILE" ] || . "$EXTRA_ENV_FILE"
    log=$HOME/../kwin.log
    QT_QPA_PLATFORM= WAYLAND_DISPLAY= kwin_wayland --virtual --width ${SIZE%x*} --height ${SIZE#*x} --no-lockscreen --no-global-shortcuts --socket bf-test >$log 2>&1 &
    kwin=$!; shell=; kded=
    trap "kill \$shell \$kded \$kwin 2>/dev/null; wait 2>/dev/null" EXIT INT TERM
    i=0; while [ ! -S "$XDG_RUNTIME_DIR/bf-test" ]; do i=$((i+1)); [ $i -gt 100 ] && { echo "KWin did not start:"; tail -5 $log; exit 1; }; sleep 0.1; done
    if [ -n "$SHELL_TOO" ]; then
      kded6 >$HOME/../kded.log 2>&1 & kded=$!
      plasmashell --no-respawn >$HOME/../shell.log 2>&1 & shell=$!
      i=0; while ! qdbus6 org.kde.plasmashell /PlasmaShell >/dev/null 2>&1; do i=$((i+1)); [ $i -gt 120 ] && { echo "plasmashell did not answer"; tail -5 $HOME/../shell.log; exit 1; }; sleep 0.25; done
      sleep 3
    fi
    "$@"; rc=$?; exit $rc' sh "$@"
