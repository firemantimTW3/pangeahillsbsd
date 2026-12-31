#!/bin/sh
# PangeaHillsBSD, all of it, on a plain FreeBSD 15.2: from the text console to the finished desktop in one go.
#
#   su -                                   (root; no sudo is needed, this installs it)
#   sh /home/YOU/pangeahillsbsd/setup.sh   (or from the CD:  mount -t cd9660 /dev/cd0 /mnt ; sh /mnt/setup.sh)
#
# It asks a few questions first, then works without you (half an hour or more, mostly downloads), and ends with a restart.
# After the restart you sign in at the login screen; your panel, theme and settings are put on at that first sign-in.
#
#   sh setup.sh --users "ann bob" --yes          without questions: these people, everything, restart at the end
#   sh setup.sh --browsers chrome|edge|both|none which Linux browsers get a room (asked, when not given; --yes takes chrome)
#   sh setup.sh --no-office --no-rdp             leave parts out (--no-restart: do not restart at the end)
#   sh setup.sh status                           how far it is, and which version is installed
#   sh setup.sh update                           from a NEWER copy of this installer: bring a finished installation to its version
#
# Safe to run again: it goes on where it stopped, and steps that are done are only looked at.
# The way back from everything: the boot environment before-pangeahillsbsd, in the boot menu (or: bectl activate before-pangeahillsbsd).
# Colours are left out where the output is not a terminal, and with NO_COLOR set.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
state=${PANGEAHILLS_STATE:-/var/db/pangeahillsbsd/setup}          # another place only for trying the questions out
log=${PANGEAHILLS_LOG:-/var/log/pangeahillsbsd-setup.log}
share=/usr/local/share/pangeahillsbsd
first=before-pangeahillsbsd
STEPS=6

# ---- how it looks: quiet colours, one rule per step, a tick and the time when a step is done ----------------
if [ -n "${PANGEAHILLS_COLOR-}" ] || { [ -t 1 ] && [ -z "${NO_COLOR-}" ] && [ "${TERM:-dumb}" != dumb ]; }; then
    e=$(printf '\033'); B="$e[1m"; D="$e[2m"; G="$e[32m"; Y="$e[33m"; R="$e[31m"; C="$e[36m"; N="$e[0m"; PANGEAHILLS_COLOR=1
else B=; D=; G=; Y=; R=; C=; N=; PANGEAHILLS_COLOR=; fi
if [ "$(locale charmap 2>/dev/null)" = UTF-8 ]; then DASH=─; TICK=✓; DOT=·; SKIP=–; MARK=▲; else DASH=-; TICK=ok; DOT=-; SKIP=-; MARK='/\'; fi
WIDTH=76
rule() { n=$1; out=; while [ "$n" -gt 0 ]; do out=$out$DASH; n=$((n - 1)); done; printf '%s' "$out"; }
say() { printf '\n  %s\n' "$*"; }
text() { printf '  %s\n' "$@"; }                                         # each argument is a line
para() { printf '%s\n' "$*" | fold -s -w $WIDTH | sed 's/ *$//; s/^/  /'; echo; }      # the arguments are one paragraph, folded to the width
note() { printf '  %s%s%s\n' "$Y" "$*" "$N"; }
stop() { printf '\n  %sSTOPPED%s  %s\n\n' "$B$R" "$N" "$*" >&2; exit 1; }
took() { s=$1; if [ "$s" -ge 60 ]; then printf '%d min %d s' $((s / 60)) $((s % 60)); else printf '%d s' "$s"; fi; }
step() {                                                                # step NUMBER NAME
    now=$1; name=$2; began=$(date +%s); used=$((18 + ${#now} + ${#name})); [ $used -lt $((WIDTH - 2)) ] || used=$((WIDTH - 3))
    printf '\n\n  %s%s Step %s of %s %s%s %s%s %s%s%s\n\n' "$D" "$(rule 2)" "$now" $STEPS "$(rule 2)" "$N" "$B" "$name" "$N$D" "$(rule $((WIDTH - used)))" "$N"
}
ok() { spent=$(($(date +%s) - began)); echo $spent > "$state/$1.done"; tick; }      # ok KEY: the step is done now, and is remembered
tick() {
    spent=$(($(date +%s) - began))
    printf '\n  %s%s %s%s  %s%s %s%s\n' "$G" "$TICK" "$name" "$N" "$D" "$DOT" "$(took $spent)" "$N"
}
earlier() { printf '  %s%s done in an earlier run%s\n' "$G" "$TICK" "$N"; }
left_out() { printf '  %s%s left out%s  %s\n' "$D" "$SKIP" "$N" "$*"; }
done_() { [ -e "$state/$1.done" ]; }
ask() {                                     # ask QUESTION DEFAULT -> the answer in $answer
    if [ "$yes" = yes ]; then answer=$2; return; fi
    printf '  %s%s%s %s[%s]%s ' "$B" "$1" "$N" "$D" "$2" "$N"; read -r answer || answer=; [ -n "$answer" ] || answer=$2
}
yesno() { ask "$1 (y/n)" "$2"; case $answer in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac; }
people() { awk -F: '$3 >= 1001 && $3 < 60000 && $7 !~ /nologin$/ && $6 ~ /^\// { print $1 }' /etc/passwd | tr '\n' ' ' | sed 's/ $//'; }
has() { case " ${browsers:-both} " in *" $1 "*) return 0 ;; esac; [ "${browsers:-both}" = both ]; }      # has chrome | has edge
line() {                                                                # line KEY NAME: one row of the list of steps
    if done_ "$1"; then t=$(cat "$state/$1.done" 2>/dev/null); case $t in ''|*[!0-9]*) t= ;; *) t=$(took "$t") ;; esac
        printf '  %s%s%s %-34s %s%s%s\n' "$G" "$TICK" "$N" "$2" "$D" "$t" "$N"
    else printf '  %s%s %-34s not yet%s\n' "$D" "$SKIP" "$2" "$N"; fi
}
steps_list() {
    line snapshot "Snapshot of the system before"; line desktop "The desktop"; line look "The PangeaHillsBSD look"
    ! has chrome || line browser-chrome "Google Chrome"; ! has edge || line browser-edge "Microsoft Edge"       # only what was chosen
    [ "${rdp:-yes}" = no ] || line rdp "Remote desktop server"; line finish "Check after the restart"
}

# The look, the copy of this installer that the computer keeps, and what sets each person's desktop up at sign-in.
# Step 3 of the installation, and the main part of `update`.
look_files() {                              # look_files SNAPSHOT: the boot environment that was made before
    PANGEAHILLSBSD_SNAPSHOT=$1 "$here/install" system
    rm -rf $share/installer.new; mkdir -p $share/installer.new
    (cd "$here" && tar -cf - --exclude .git --exclude __pycache__ .) | tar -xf - -C $share/installer.new
    chown -R root:wheel $share/installer.new; chmod -R go-w $share/installer.new
    rm -rf $share/installer; mv $share/installer.new $share/installer
    cat > $share/first-sign-in.sh <<'F'
#!/bin/sh
# Written by PangeaHillsBSD (setup.sh). For every person, at their first sign-in to Plasma: the panel, the theme, the settings.
# And once more after `setup.sh update` brought a newer version: only what is new, the panel and the settings stay.
mark="${XDG_CONFIG_HOME:-$HOME/.config}/pangeahillsbsd-first-sign-in"
stamp=$(cat /usr/local/share/pangeahillsbsd/installer/VERSION 2>/dev/null || echo first)      # the mark holds the version that set this desktop up
again=no; [ ! -e "$mark" ] || again=yes
[ "$(cat "$mark" 2>/dev/null)" != "$stamp" ] || exit 0
mkdir -p "$HOME/.cache" "$(dirname "$mark")"
i=0; while ! qdbus6 org.kde.plasmashell /PlasmaShell >/dev/null 2>&1; do i=$((i+1)); [ $i -lt 120 ] || exit 1; sleep 1; done
sleep 3
if (cd /usr/local/share/pangeahillsbsd/installer && ./install user) > "$HOME/.cache/pangeahillsbsd-first-sign-in.log" 2>&1; then
    echo "$stamp" > "$mark"
    if [ $again = yes ]; then words="PangeaHillsBSD was updated ($stamp). Your desktop has its new parts; your panel and settings were left as they are."
    else words="Your desktop is set up. Sign out and in once more: the language, screen sharing and the start-up fixes begin then."; fi
else
    words="Your desktop could not be set up completely. What was said is in ~/.cache/pangeahillsbsd-first-sign-in.log"
fi
after=/var/db/pangeahillsbsd/after-restart
if [ -s $after ] && grep -q '^PROBLEM' $after; then words="$words
After the restart not everything was as it should be:
$(grep '^PROBLEM' $after)"; fi
notify-send -a PangeaHillsBSD -i pangeahillsbsd -t 0 "PangeaHillsBSD" "$words" 2>/dev/null || true
F
    chmod 555 $share/first-sign-in.sh
    mkdir -p /usr/local/etc/xdg/autostart
    cat > /usr/local/etc/xdg/autostart/org.pangeahillsbsd.first-sign-in.desktop <<'F'
[Desktop Entry]
Type=Application
Name=PangeaHillsBSD: set up this desktop
Exec=/usr/local/share/pangeahillsbsd/first-sign-in.sh
OnlyShowIn=KDE;
X-KDE-autostart-phase=2
F
}

# Started from a CD or another place that cannot be written to: work from a copy on the disk, which is also there after an interruption.
if [ "$(id -u)" = 0 ] && ! touch "$here/.writable" 2>/dev/null; then
    copy=/var/db/pangeahillsbsd/source
    text "This folder cannot be written to (a CD?), so the installer is copied to $copy and runs from there."
    rm -rf $copy; mkdir -p $copy; (cd "$here" && tar -cf - .) | tar -xf - -C $copy; chown -R root:wheel $copy; chmod -R u+w,go-w $copy
    exec sh $copy/setup.sh "$@"
else rm -f "$here/.writable"; fi

if [ "${1-}" = status ]; then
    [ -d "$state" ] || { text "Not started on this computer."; exit 0; }
    [ ! -r "$state/answers" ] || . "$state/answers"
    echo; steps_list
    [ ! -d $share/installer ] || printf '\n  %-22s %s\n  %-22s %s\n' "Installed version" "$(cat $share/installer/VERSION 2>/dev/null || echo 'an early one, without a number')" "This installer" "$(cat "$here/VERSION" 2>/dev/null || echo unknown)"
    [ ! -s /var/db/pangeahillsbsd/after-restart ] || { say "${B}After the last restart${N}"; sed 's/^/  /' /var/db/pangeahillsbsd/after-restart; }
    echo; exit 0
fi

if [ "$(id -u)" != 0 ]; then
    say "${B}This must be started as root.${N}"
    text "You do not need sudo for it: a plain FreeBSD has none, and this installer installs it" \
         "and gives the first person you name the right to use it." "" \
         "    su -                 (asks for root's password; works for members of the group wheel)" \
         "    sh $0" "" \
         "If su says 'Sorry', you are not in wheel: sign in as root at the console instead and start it there." ""
    exit 1
fi
[ "$(uname -s)" = FreeBSD ] && [ "$(uname -m)" = amd64 ] || stop "this is for FreeBSD on 64-bit Intel and AMD computers"
[ "$(uname -K)" -ge 1502000 ] && [ "$(uname -K)" -lt 1600000 ] || stop "this is for FreeBSD 15.2 or a later 15, not $(uname -r)"
bectl check >/dev/null 2>&1 || stop "FreeBSD is not installed on ZFS here, so there would be no way back. Nothing was changed"
mkdir -p "$state"

# Everything said goes to the log as well, without the colours.
if [ -z "${PANGEAHILLS_LOGGED-}" ]; then
    export PANGEAHILLS_LOGGED=1 PANGEAHILLS_COLOR
    pipe=$state/log.pipe; rm -f "$pipe"; mkfifo "$pipe"
    sed "s/$(printf '\033')\[[0-9;]*m//g" < "$pipe" >> "$log" &
    # The kernel writes its own lines (a USB keyboard that comes and goes, a drive that answers late) straight onto this
    # screen, between ours. While this runs they stay off it: they are still in dmesg and /var/log/messages. Put back
    # whatever happens, and never touched where somebody had it off already or PANGEAHILLS_STATE says this is a trial.
    loud() { [ -z "$hushed" ] || sysctl kern.consmute=0 > /dev/null 2>&1 || true; hushed=; }
    hushed=
    if [ -z "${PANGEAHILLS_STATE-}" ] && [ "$(sysctl -n kern.consmute 2>/dev/null)" = 0 ] && sysctl kern.consmute=1 > /dev/null 2>&1; then
        hushed=1; trap loud EXIT; trap 'loud; exit 130' INT TERM HUP
    fi
    { code=0; sh "$0" "$@" 2>&1 || code=$?; echo $code > "$state/exit"; } | tee "$pipe"
    wait; rm -f "$pipe"; loud; exit "$(cat "$state/exit")"
fi

# ---- update: a finished installation, brought to this installer's version -----------------------------------
# What it does NOT touch: FreeBSD's packages and the graphics driver (that is pangeahills-update, the panel's button),
# anybody's panel, theme or settings, and the browsers' profiles.
if [ "${1-}" = update ]; then
    yes=no; [ "${2-}" != --yes ] || yes=yes
    printf '\n  %s%s%s  %sPangeaHillsBSD%s\n  %sUpdate%s\n  %s%s%s\n' "$G" "$MARK" "$N" "$B" "$N" "$D" "$N" "$D" "$(rule $WIDTH)" "$N"
    { done_ finish && [ -s "$state/answers" ] && [ -d $share/installer ]; } || stop "PangeaHillsBSD is not installed completely on this computer: run  sh $0  (without update) first; it goes on where it stopped"
    [ "$(cd $share/installer && pwd -P)" != "$(cd "$here" && pwd -P)" ] || stop "this is the copy the computer keeps of the version it has. Start update from a newer copy of the installer"
    browsers=; chrome=; rdp=yes; . "$state/answers"; owner=${users%% *}
    [ -n "${browsers-}" ] || { if [ "$chrome" = yes ]; then browsers=chrome; else browsers=none; fi; }      # answers of an earlier version
    old=$(cat $share/installer/VERSION 2>/dev/null || echo "an early one, without a number"); new=$(cat "$here/VERSION" 2>/dev/null || echo unknown)
    echo; printf '  %-22s %s\n' "Installed version" "$old" "This installer" "$new"; echo
    if [ "$old" = "$new" ]; then yesno "That is the version this computer has. Put it on again anyway?" n || { text "" "Nothing was changed." ""; exit 0; }; fi
    para "A snapshot of the system is made first. Then the look, the panel's buttons, the manual pages and the" \
         "welcome page are put on anew, and the copy of the installer that the computer keeps is replaced by this one." \
         "A browser room gets this version's programs, and the Linux layer is built again if this version brings a" \
         "newer one. The remote desktop server is built again only if this version brings a newer one."
    para "Left alone: FreeBSD's own packages and the graphics driver (the update button in the panel is for those)," \
         "and everybody's panel, theme, settings and browser profiles."
    [ "${browsers:-none}" = none ] || note "Close Chrome and Edge before you begin: a room is not changed while its browser runs."
    yesno "Begin?" y || { text "" "Nothing was changed." ""; exit 0; }
    STEPS=4; again=no

    step 1 "A snapshot of the system as it is now"
    snap=before-update-$(date +%Y-%m-%d-%H%M)
    bectl create "$snap"; bectl list -H | cut -f1 | grep -qx "$snap" || stop "the snapshot could not be made. Nothing was changed"
    para "The boot environment $snap: choosing it in the boot menu brings back the system as it is at this moment."
    tick

    step 2 "The PangeaHillsBSD look, and the installer's copy"
    look_files "$snap"
    # Versions before 2026-12-30 looked for the login screen before it could be there, and wrote a problem that was none
    after=/var/db/pangeahillsbsd/after-restart
    if grep -q '^PROBLEM  the login screen (sddm) does not run$' $after 2>/dev/null && service sddm status >/dev/null 2>&1; then
        sed -i '' 's/^PROBLEM  the login screen (sddm) does not run$/ok       the login screen/' $after
        text "Set right: the note from the first restart said the login screen did not run. It did; the check had looked too early."
    fi
    tick

    step 3 "Browsers for Linux"
    if [ "${browsers:-none}" = none ]; then left_out "none was chosen on this computer"
    else
        layer_was=$(pkg query %v pangeahillsbsd-linux-sandbox 2>/dev/null || true)
        for one in chrome edge; do
            has $one || continue
            case $one in chrome) name="Google Chrome" ;; edge) name="Microsoft Edge" ;; esac
            say "${B}$name${N}"
            /usr/local/bin/python3.12 "$here/browser/install.py" $one "$owner" || stop "$name's room was not brought up to date (see above). The look is done; when the cause is gone, run  sh $0 update  again"
        done
        name="Browsers for Linux"
        [ "$layer_was" = "$(pkg query %v pangeahillsbsd-linux-sandbox 2>/dev/null || true)" ] || again=yes
        tick
    fi

    step 4 "The remote desktop server"
    want=$(sed -n 's/^KRDP=\([0-9.]*\);.*/\1/p' "$here/krdp/build.sh")_$(sed -n 's/^REVISION=//p' "$here/krdp/build.sh")
    have=$(pkg query %v pangeahillsbsd-krdp 2>/dev/null || true)
    if [ -z "$have" ]; then left_out "it is not installed on this computer"
    elif [ "$have" = "$want" ]; then text "It is this version's already ($have)."; tick
    else
        text "Installed: $have. This version brings $want, which is built now (a few minutes)."
        pkg install -y -r FreeBSD-ports cmake ninja pkgconf gettext-tools kf6-extra-cmake-modules plasma-wayland-protocols evdev-proto
        build=/var/db/pangeahillsbsd/krdp                 # built by $owner, not by root
        rm -rf $build; mkdir -p $build; cp -R "$here/krdp/." $build/; chown -R "$owner" $build
        su -m "$owner" -c "sh $build/build.sh" || stop "the remote desktop server did not build (logs in $build/work). The one that was installed is still there; everything else is updated"
        sh $build/install.sh
        rm -rf $build/work
        tick
    fi

    printf '\n\n  %s%s%s\n  %s%s Updated%s\n\n' "$D" "$(rule $WIDTH)" "$N" "$B$G" "$TICK" "$N"
    printf '  %-22s %s\n' "Version" "$new" "The way back" "restart, and choose $snap in the boot menu" "What was said here" "$log"
    echo
    para "Each person's desktop takes its new parts by itself at their next sign-in, and a notice says so. Their panel," \
         "theme and settings stay as they are."
    [ $again = no ] || note "The Linux layer was built anew. Restart the computer before Chrome or Edge is used again: until then the browser's own sandbox runs on the old one."
    echo; exit 0
fi

users=; yes=no; browsers=; office=yes; rdp=yes; restart=yes
while [ $# -gt 0 ]; do case $1 in
    --users) users=${2-}; shift 2 || stop "--users needs names" ;;
    --browsers) browsers=${2-}; shift 2 || stop "--browsers needs chrome, edge, both or none" ;;
    --yes) yes=yes; shift ;;
    --no-chrome) browsers=none; shift ;;
    --no-office) office=no; shift ;;
    --no-rdp) rdp=no; shift ;;
    --no-restart) restart=no; shift ;;
    *) stop "unknown: $1 (see the top of this file)" ;;
esac; done
case $browsers in ''|chrome|edge|both|none) ;; *) stop "--browsers takes chrome, edge, both or none" ;; esac

printf '\n  %s%s%s  %sPangeaHillsBSD%s\n  %sFreeBSD, as a desktop%s\n  %s%s%s\n' "$G" "$MARK" "$N" "$B" "$N" "$D" "$N" "$D" "$(rule $WIDTH)" "$N"

# ---- the questions, once: a second run takes the answers of the first ------------------------------------
if [ -s "$state/answers" ]; then
    chrome=; . "$state/answers"
    [ -n "${browsers-}" ] || { if [ "$chrome" = yes ]; then browsers=chrome; else browsers=none; fi; }      # answers of an earlier version
    say "Going on where it stopped."
    echo; steps_list
else
    text "" "This turns the FreeBSD on this computer into a desktop, in six steps:" "" \
        "  1  a snapshot of the system as it is now: the way back from everything below" \
        "  2  KDE Plasma on Wayland, the login screen, the graphics driver, Firefox, Chromium" \
        "  3  the PangeaHillsBSD look: themes, the panel with its vitals and update buttons" \
        "  4  Google Chrome or Microsoft Edge for Linux, each in a room of its own" \
        "  5  KDE's remote desktop server" \
        "  6  a restart; after it the result is checked and each desktop sets itself up" "" \
        "${D}About 5 GB are downloaded and about 12 GB of disk are used. Nothing is changed before you say so.${N}"
    found=$(people)
    [ -n "$found" ] || stop "there is no ordinary user on this computer yet. Make one (adduser), then run this again"

    say "${B}${C}Who will use the desktop?${N}"
    para "Only people named here can sign in to it: the graphics card is open to the group video alone." \
         "The first one named is the one in charge: sudo is installed and they may use it, they join the group wheel, and the" \
         "browser rooms are theirs. On this computer there are: ${B}$found${N}"
    if [ -z "$users" ]; then ask "People for the desktop" "$found"; users=$answer; else text "Given: $users"; fi
    for u in $users; do id "$u" >/dev/null 2>&1 && [ "$u" != root ] || stop "there is no ordinary user called $u"; done
    owner=${users%% *}

    say "${B}${C}Which parts?${N}"
    rel=$(freebsd-version -k); rel=${rel%%-*}             # 15.2: the browsers' sandbox is kernel code, patched per release
    if [ "$browsers" != none ] && [ ! -f "$here/linux-sandbox/patches/freebsd-$rel.patch" ]; then
        para "Chrome and Edge are left out: their sandbox needs a patch to FreeBSD's Linux layer, and there is one for" \
             "$(cd "$here/linux-sandbox/patches" && ls | sed 's/^freebsd-//; s/\.patch$//' | tr '\n' ' ')but none yet for FreeBSD $rel. Everything else is installed as usual."
        browsers=none
    fi
    if [ "$yes" = no ] && [ $office = yes ]; then yesno "LibreOffice, the office suite (1.5 GB)?" y || office=no; fi
    if [ -z "$browsers" ]; then
        text "" "Chrome and Edge exist for Linux only. Here each runs in a room of its own: a jail with Debian that" \
             "reaches the internet and nothing of your home network or your files but the Downloads folder, with" \
             "the browser's own sandbox. (Firefox and Chromium are FreeBSD programs and are installed anyway.)" "" \
             "    1  Google Chrome" "    2  Microsoft Edge" "    3  both" "    4  neither"
        while :; do
            ask "Browsers for Linux" 1
            case $answer in 1|chrome) browsers=chrome ;; 2|edge) browsers=edge ;; 3|both) browsers=both ;; 4|neither|none) browsers=none ;; *) note "1, 2, 3 or 4"; continue ;; esac
            break
        done
    fi
    if [ "$yes" = no ] && [ $rdp = yes ]; then yesno "The remote desktop server (built here, a few minutes; it runs only when you start it)?" y || rdp=no; fi

    owngroup=no
    if [ $browsers != none ] && [ "$(id -g "$owner")" = 0 ]; then
        say "${B}${C}One thing about $owner${N}"
        para "$owner's first group is wheel, which is root's group. A browser room does not take such a" \
             "person: inside it that would be root's group too."
        if yesno "Give $owner a group of their own name? ($owner stays in wheel; their files go to the new group)" y; then owngroup=yes
        else browsers=none; note "Then no browser room is made."; fi
    fi

    case $browsers in chrome) b="Google Chrome" ;; edge) b="Microsoft Edge" ;; both) b="Google Chrome and Microsoft Edge" ;; *) b=none ;; esac
    say "${B}${C}So:${N}"
    printf '  %-24s %s\n' "People" "$users" "In charge (sudo, wheel)" "$owner" "LibreOffice" "$office" "Browsers for Linux" "$b" "Remote desktop server" "$rdp" "The way back" "boot environment $first"
    echo
    yesno "Begin?" y || { text "" "Nothing was changed." ""; exit 0; }
    printf 'users="%s"\nbrowsers=%s\noffice=%s\nrdp=%s\nowngroup=%s\n' "$users" $browsers $office $rdp $owngroup > "$state/answers"
fi
owner=${users%% *}
home=$(pw usershow "$owner" | cut -d: -f9)

# ---- 1 ----------------------------------------------------------------------------------------------------
step 1 "A snapshot of the system as it is now"
para "A boot environment called $first. Choosing it in the boot menu brings back the system exactly" \
     "as it is at this moment (programs, settings, the kernel). Home folders are not part of it."
if ! done_ snapshot; then
    # Gáttir allar, áðr gangi fram, um skoðask skyli. (Hávamál 1)
    bectl list -H | cut -f1 | grep -qx $first || bectl create $first
    bectl list -H | cut -f1 | grep -qx $first || stop "the snapshot could not be made. Nothing was changed"
    bectl list | sed -n '1p;/'$first'/p' | sed 's/^/  /'
    ok snapshot
else earlier; fi

# ---- 2 ----------------------------------------------------------------------------------------------------
step 2 "The desktop"
para "Installs sudo and lets $owner use it (a rule in /usr/local/etc/sudoers.d/$owner, and membership of the group wheel, so that su works for them too; a sudo setup of your" \
     "own is left as it is). Then KDE Plasma, the login screen SDDM, the graphics driver and the programs, from" \
     "FreeBSD's own packages. In a virtual machine the driver for its display is built from source here." \
     "This is the long step: mostly downloads."
if ! done_ desktop; then
    # shellcheck disable=SC2086
    sh "$here/setup/desktop.sh" $users $([ $office = yes ] || echo --no-office)
    pw groupmod wheel -m "$owner"          # the one in charge may also become root with su; FreeBSD's installer adds nobody to wheel unasked
    ok desktop
else earlier; fi

# ---- 3 ----------------------------------------------------------------------------------------------------
step 3 "The PangeaHillsBSD look"
para "Themes, wallpapers, the panel's vitals and update buttons, the theme picker, the boot menu. And a copy of" \
     "this installer in $share/installer, which sets up each person's own" \
     "desktop at their first sign-in."
if ! done_ look; then
    look_files $first
    ok look
else earlier; fi

# ---- 4 ----------------------------------------------------------------------------------------------------
step 4 "Browsers for Linux, each in a room of its own"
if [ $browsers = none ]; then
    left_out "Later:  sudo python3.12 $share/installer/browser/install.py chrome NAME   (or: edge NAME)"
else
    para "A room is a jail with Debian 13 that reaches the internet and nothing of your home network or your files" \
         "but the Downloads folder. For the browser's own sandbox a part of FreeBSD's kernel (its Linux layer) is" \
         "built here with seccomp and namespaces added; it is loaded from the restart on. The firewall pf is" \
         "switched on for the rooms' cables."
    if [ $owngroup = yes ] && [ "$(id -g "$owner")" = 0 ]; then
        text "First: $owner gets a group of their own name."
        pw groupshow "$owner" >/dev/null 2>&1 || pw groupadd "$owner"
        pw usermod "$owner" -g "$owner"
        pw groupmod wheel -m "$owner"
        [ ! -d "$home" ] || chgrp -R -h "$owner" "$home"
        [ ! -d "/var/run/xdg/$owner" ] || chgrp -R -h "$owner" "/var/run/xdg/$owner"      # the login refuses a session folder of another group
    fi
    [ -d "$home/Downloads" ] || { mkdir -p "$home/Downloads"; chown "$owner:$(id -g "$owner")" "$home/Downloads"; }
    for one in chrome edge; do
        has $one || continue
        case $one in chrome) name="Google Chrome" ;; edge) name="Microsoft Edge" ;; esac
        began=$(date +%s)
        if ! done_ browser-$one; then
            say "${B}$name${N}"
            /usr/local/bin/python3.12 "$here/browser/install.py" $one "$owner"
            ok browser-$one
        else printf '  %s%s %s: done in an earlier run%s\n' "$G" "$TICK" "$name" "$N"; fi
    done
fi

# ---- 5 ----------------------------------------------------------------------------------------------------
step 5 "The remote desktop server"
if [ $rdp = no ]; then
    left_out "Later, as yourself, in a copy of $share/installer:  sh krdp/build.sh  then  sudo sh krdp/install.sh"
elif ! done_ rdp; then
    para "KDE's own remote desktop server, KRdp: another computer can see and use this desktop with any RDP program" \
         "(Windows' Remote Desktop, Remmina, the Mac's Windows App). FreeBSD has no package of it, so it is built here" \
         "from KDE's and FreeRDP's sources and installed as a package. Nothing listens until you start it from the menu" \
         "(Remote Desktop Server) and give it a name and password."
    pkg install -y -r FreeBSD-ports cmake ninja pkgconf gettext-tools kf6-extra-cmake-modules plasma-wayland-protocols evdev-proto
    build=/var/db/pangeahillsbsd/krdp                 # built by $owner, not by root
    rm -rf $build; mkdir -p $build; cp -R "$here/krdp/." $build/; chown -R "$owner" $build
    su -m "$owner" -c "sh $build/build.sh" || stop "the remote desktop server did not build (logs in $build/work). Everything else is in place: run this again, or with --no-rdp"
    sh $build/install.sh
    rm -rf $build/work
    ok rdp
else earlier; fi

# ---- 6 ----------------------------------------------------------------------------------------------------
step 6 "The restart, and what happens after it"
para "At the next start the computer checks by itself that the graphics driver, the login screen and (with a" \
     "browser room) the Linux layer and the firewall are there, and writes what it found to" \
     "/var/db/pangeahillsbsd/after-restart (sh setup.sh status shows it). Then each person signs in at the" \
     "login screen; their panel and theme are put on at that first sign-in, and a notice says so."
if ! done_ finish; then
    cat > /usr/local/etc/rc.d/pangeahillsbsd_finish <<'F'
#!/bin/sh
# Written by PangeaHillsBSD (setup.sh): once, at the first start after the installation, look whether everything came up.
# PROVIDE: pangeahillsbsd_finish
# REQUIRE: LOGIN sddm
# KEYWORD: nojail
. /etc/rc.subr
name=pangeahillsbsd_finish
rcvar=pangeahillsbsd_finish_enable
start_cmd=pangeahillsbsd_finish_start
stop_cmd=:
pangeahillsbsd_finish_start() {
    out=/var/db/pangeahillsbsd/after-restart
    # In the background, and patiently: sddm's own start waits (up to a minute) for the text consoles, which come after
    # every start script, this one included. Looked at from here at once, the login screen is never running yet.
    (
    i=0; while ! service sddm status >/dev/null 2>&1 && [ $i -lt 150 ]; do sleep 1; i=$((i + 1)); done
    {
        date
        if [ -e /dev/dri/card0 ]; then echo "ok       the graphics driver"; else echo "PROBLEM  no graphics driver is loaded (/dev/dri is empty): the desktop cannot start. See: kldstat, /var/log/messages"; fi
        if service sddm status >/dev/null 2>&1; then echo "ok       the login screen"; else echo "PROBLEM  the login screen (sddm) does not run"; fi
        browsers=none; [ ! -r /var/db/pangeahillsbsd/setup/answers ] || . /var/db/pangeahillsbsd/setup/answers
        if [ "$browsers" != none ]; then
            if service pangeahills_linux onestatus >/dev/null 2>&1; then echo "ok       the Linux layer, so the browser has its own sandbox"
            else echo "PROBLEM  the Linux layer is not loaded: the browser runs in its room, but without its own sandbox. See: service pangeahills_linux onestatus"; fi
            if pfctl -s info 2>/dev/null | grep -q 'Status: Enabled'; then echo "ok       the firewall for the browser's room"; else echo "PROBLEM  the firewall pf is off: the browser will not start"; fi
        fi
    } > $out.new 2>&1
    mv $out.new $out
    ) &
    sysrc -q pangeahillsbsd_finish_enable=NO >/dev/null
}
load_rc_config $name
: ${pangeahillsbsd_finish_enable:=NO}
run_rc_command "$1"
F
    chmod 555 /usr/local/etc/rc.d/pangeahillsbsd_finish
    sysrc -q pangeahillsbsd_finish_enable=YES >/dev/null
    ok finish
else earlier; fi

printf '\n\n  %s%s%s\n  %s%s Finished%s\n\n' "$D" "$(rule $WIDTH)" "$N" "$B$G" "$TICK" "$N"
steps_list
echo
printf '  %-22s %s\n' "Can sign in" "$users" "The way back" "restart, and choose $first in the boot menu" "What was said here" "$log" "The manual" "man pangeahillsbsd"
echo
if [ $restart = yes ] && yesno "Restart now?" y; then
    text "Restarting. Sign in at the login screen when it appears." ""
    shutdown -r now
else
    text "Restart when you are ready:  shutdown -r now" ""
fi
