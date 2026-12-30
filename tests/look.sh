#!/bin/sh
# Inside the private session: put on our look with its panel, and take pictures.
shot() { sleep "${2:-2}"; spectacle -b -n -f -o "$HOME/$1.png" >/dev/null 2>&1; }
plasma-apply-lookandfeel -a org.pangeahillsbsd.desktop --resetLayout; echo "apply: $?"
sleep 4; pangeahills-theme --set pangeahills; pangeahills-theme --current; shot 1-desktop 3
qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript 'panels().forEach(function(p){p.widgets().forEach(function(w){print(w.type+" ")})})'; echo
konsole >/dev/null 2>&1 & k=$!
dolphin >/dev/null 2>&1 & d=$!
shot 2-windows 4; kill $k $d
pangeahills-theme --set nord; pangeahills-theme --list | head -4
QT_FORCE_STDERR_LOGGING=1 pangeahills-theme --picker & p=$!
shot 3-picker 4; kill $p; pkill -P $p 2>/dev/null
pangeahills-theme --set "PangeaHills Light"; pangeahills-theme --list --json | head -c 200; echo; shot 4-light 3
