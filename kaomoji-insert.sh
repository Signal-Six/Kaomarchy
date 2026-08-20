#!/bin/bash
# kaomoji-insert.sh — insert a kaomoji into the focused application.
#
# Primary path (same mechanism as the first-party emoji menu): put the text on
# the Wayland clipboard as *sensitive* content, synthesize Shift+Insert so the
# focused app pastes it, then kill the clipboard process so the sensitive
# entry doesn't linger in the clipboard daemon.
#
# Fallback: if there is no visible, input-accepting window to paste into
# (no focused text field on screen), keep the kaomoji on the regular
# clipboard instead — the sensitive clip is not left behind.
#
# Requires: wl-copy (wl-clipboard), wtype (wayland input simulation),
# hyprctl (used only to detect the active window).

set -u

text="${1:-}"
[[ -n $text ]] || exit 1

# Is there a real window in front of us to paste into?
has_window=1
if command -v hyprctl >/dev/null 2>&1; then
  if ! hyprctl activewindow -j 2>/dev/null | grep -qE '"(mapped|visible|acceptsInput)"[[:space:]]*:[[:space:]]*true'; then
    has_window=0
  fi
fi

if [[ "$has_window" == "1" ]]; then
  # Sensitive clipboard + synthesized paste; release the clip afterwards.
  printf '%s' "$text" | wl-copy --type text/plain --sensitive --foreground &
  copy_pid=$!
  sleep 0.15
  wtype -M shift -k Insert -m shift 2>/dev/null || true
  sleep 0.2
  kill "$copy_pid" 2>/dev/null || true
else
  # Nothing to paste into: leave it on the normal clipboard so the user can
  # grab it manually.
  printf '%s' "$text" | wl-copy --type text/plain
fi

exit 0
