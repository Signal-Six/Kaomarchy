#!/bin/bash
# kaomoji-insert.sh — insert a kaomoji into the focused application.
#
# Routing (deterministic — no race against the overlay hiding):
#   1. Read the active workspace id (hyprctl activeworkspace -j).
#   2. List real xdg toplevels (hyprctl clients -j). The kaomoji overlay is a
#      layer-shell surface and never appears in that list, so it cannot
#      pollute the detection.
#   3. If a visible, mapped, input-accepting toplevel is on the active
#      workspace, paste into it: put the text on the Wayland clipboard as
#      *sensitive* content, synthesize Shift+Insert so the focused app pastes
#      it, then kill the clipboard process so the sensitive entry doesn't
#      linger in the clipboard daemon.
#   4. Otherwise (blank workspace — nothing to paste into): keep the kaomoji
#      on the regular clipboard so the user can paste it wherever they go.
#      The first-party emoji menu does nothing in this case; we deliberately
#      keep the clip as a fallback.
#
# Why not `hyprctl activewindow`? That command returns the last-focused
# window even after it has been moved to another workspace, and its
# `acceptsInput` flag stays true while hidden — so it misroutes a pick made
# on a blank workspace into the paste path, where the sensitive clip is
# killed and nothing ends up on the clipboard. Filtering clients by the
# active workspace id is exact.
#
# Note: Wayland cannot introspect whether a focused app has a text field, so
# the heuristic is window-granular (same as the first-party emoji menu).
#
# Requires: wl-copy (wl-clipboard), wtype, hyprctl + jq (for routing;
# without hyprctl/jq the legacy activewindow heuristic is used).

set -u

text="${1:-}"
[[ -n $text ]] || exit 1

has_window=0
if command -v hyprctl >/dev/null 2>&1 && command -v jq >/dev/null 2>&1; then
  ws_id=$(hyprctl activeworkspace -j 2>/dev/null | jq -r '.id // empty' 2>/dev/null)
  if [[ -n $ws_id && $ws_id != "null" ]]; then
    target=$(hyprctl clients -j 2>/dev/null \
      | jq -r --arg ws "$ws_id" '
          map(select(.workspace.id == ($ws | tonumber)
                     and .mapped == true
                     and .visible == true
                     and .hidden == false
                     and .acceptsInput == true))
          | .[0].address // empty' 2>/dev/null)
    [[ -n $target ]] && has_window=1
  fi
else
  # Legacy fallback (no hyprctl/jq): treat a "live" activewindow as a target.
  if command -v hyprctl >/dev/null 2>&1 \
     && hyprctl activewindow -j 2>/dev/null \
        | grep -qE '"(mapped|visible|acceptsInput)"[[:space:]]*:[[:space:]]*true'; then
    has_window=1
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
