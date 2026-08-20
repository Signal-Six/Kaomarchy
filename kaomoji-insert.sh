#!/bin/bash
# kaomoji-insert.sh — insert a kaomoji into the focused application.
#
# Mirrors the first-party omarchy-menu-emoji-insert: put the text on the
# Wayland clipboard as *sensitive* content, then synthesize Shift+Insert
# so the focused app pastes it. The copy process is killed shortly after,
# so the sensitive entry doesn't linger in the clipboard daemon.
#
# Requires: wl-copy (wayland-clipboard), wtype (wayland input simulation).

set -u

text="${1:-}"
[[ -n $text ]] || exit 1

# Sensitive clipboard: not readable by other apps' clipboard managers.
printf '%s' "$text" | wl-copy --type text/plain --sensitive --foreground &
copy_pid=$!

# Give wl-copy a beat to claim the clipboard, then synthesize the paste.
sleep 0.15
wtype -M shift -k Insert -m shift 2>/dev/null || true
sleep 0.2

kill "$copy_pid" 2>/dev/null || true
exit 0
