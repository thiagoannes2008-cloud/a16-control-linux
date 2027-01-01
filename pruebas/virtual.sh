#!/bin/bash
# Ejecuta una orden dentro de un escritorio GNOME virtual (no aparece en tu pantalla)
W=a16-prueba-$$; dbus-run-session -- gnome-shell --headless --no-x11 --wayland-display=$W --virtual-monitor 1400x920 >/dev/null 2>&1 & S=$!
trap 'pkill -9 -f "wayland-display=$W "; kill $S 2>/dev/null; wait $S 2>/dev/null' EXIT
for i in $(seq 50); do [ -S "$XDG_RUNTIME_DIR/$W" ] && break; sleep .1; done; sleep 1
WAYLAND_DISPLAY=$W GDK_BACKEND=wayland "$@"
