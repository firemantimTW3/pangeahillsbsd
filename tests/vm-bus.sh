#!/bin/sh
# The test session's message bus, with its chatter (and that of what it starts) in a file instead of on the screen.
exec /usr/local/bin/dbus-daemon "$@" 2>"$HOME/../bus.log"
