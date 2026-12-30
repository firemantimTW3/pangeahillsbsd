#!/bin/sh
# PipeWire and its session manager, for screen sharing and window previews in Plasma. Sound stays with
# PulseAudio. Nothing on FreeBSD starts these by itself. What is started here ends when Plasma's session does.
ulimit -c 0
dir=${XDG_RUNTIME_DIR:?}
pipe=; plumber=
if [ ! -S "$dir/pipewire-0" ] || ! pw-cli info 0 >/dev/null 2>&1; then
    pipewire & pipe=$!
    n=0
    while [ ! -S "$dir/pipewire-0" ] && [ "$n" -lt 50 ]; do n=$((n + 1)); sleep 0.1; done
fi
# There must be exactly one session manager: with two, both try to connect the picture and neither manages.
# FreeBSD's wireplumber package tells PipeWire to start it, so ask this PipeWire first, and give it a moment.
managed() { pw-cli ls Client 2>/dev/null | grep -q 'application.name = "WirePlumber'; }
n=0
while ! managed && [ "$n" -lt 20 ]; do n=$((n + 1)); sleep 0.2; done
managed || { wireplumber & plumber=$!; }
# Only what was started here is stopped. A session manager that PipeWire started ends when PipeWire does.
finish() { for p in $plumber $pipe; do kill "$p" 2>/dev/null; done; }
trap 'finish; exit 0' TERM INT HUP
[ -n "$pipe$plumber" ] || exit 0
while kill -0 ${pipe:-$plumber} 2>/dev/null; do
    [ -S "$dir/${WAYLAND_DISPLAY:-wayland-0}" ] || break        # kwin's display is gone when the session ends
    sleep 5 & wait $!
done
finish
