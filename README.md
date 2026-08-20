# Kaomarchy

Input cute Japanese Emoticons (just like a real JK) with a simple menu or hotkey.

Kaomarchy is an [Omarchy Quattro](https://omarchy.org) shell plugin: a
searchable, keyboard-driven kaomoji (顔文字) picker that inserts the chosen
emoticon directly into the focused application — the same type-into-field
behavior as the built-in Emoji menu.

- 1,600+ single-line kaomoji, bundled offline ([kaomoji-data](https://github.com/kaomojikan/kaomoji-data), MIT)
- Search by the kaomoji itself, category, Japanese tag, or romaji reading — try `cat`, `cute`, `ねこ`, `love`
- Full keyboard navigation: type to filter, arrows / PgUp / PgDn to move, Enter to insert, Esc to clear/close
- Mouse support: hover to select, click to insert
- No network access at runtime; no dependencies beyond `wl-clipboard` and `wtype` (already required by the built-in emoji menu)

## Install

```sh
omarchy plugin add https://github.com/Signal-Six/Kaomarchy.git
```

This clones the plugin, validates the manifest, and enables it (the shell
rescans `~/.config/omarchy/plugins/` automatically).

### Menu entry (Super+Space)

The menu row lives in your user menu extension so the plugin stays a pure
overlay. Add one line to `~/.config/omarchy/extensions/omarchy-menu.jsonc`
inside the `{ … }` object, next to the existing `trigger.emoji` row:

```jsonc
"trigger.kaomoji": {
  "icon": "",
  "label": "Kaomoji",
  "aliases": ["kaomoji", "emoticon", "emoticons", "japanese emoticons", "顔文字"],
  "description": "Japanese emoticon picker",
  "action": "omarchy-shell shell toggle signal-six.kaomarchy"
},
```

The menu is watched — it appears in Super+Space immediately, searchable as
`kaomoji` or `emoticon`. `omarchy menu summon kaomoji` works too.

### Optional: global hotkey

Pick any key combo you like in Hyprland (`~/.config/hypr/bindings.lua`):

```ini
bind = SUPER, BRACKETR, exec, omarchy-shell shell toggle signal-six.kaomarchy
```

(SUPER+`]` is suggested because it's unassigned in the stock config, but
anything free works — the plugin deliberately doesn't presume a key.)

## Update / remove

```sh
omarchy plugin update            # fast-forward pull of installed plugins
omarchy plugin remove signal-six.kaomarchy
```

## Refreshing the dataset

The dataset is committed, so the plugin works offline forever. To refresh
from upstream:

```sh
git clone --depth 1 https://github.com/kaomojikan/kaomoji-data /tmp/kaomoji-data
python3 build/build_kaomoji_dataset.py --src-dir /tmp/kaomoji-data --out kaomoji.json
node build/test_search.js   # sanity-check the filter logic
```

The builder drops multi-line ASCII-art faces (they don't fit fixed-height
cells) and merges duplicate texts, keeping the richest keyword set.

## How insertion works

On selection, Kaomarchy runs `kaomoji-insert.sh`:

1. If a visible, input-accepting window is focused: it puts the kaomoji on
   the Wayland clipboard as *sensitive* content, synthesizes `Shift+Insert`
   with `wtype` so the focused app pastes it, then kills the clipboard
   process so the sensitive entry is reaped.
2. If there is no focused window to paste into: it leaves the kaomoji on the
   regular clipboard so you can grab it manually (nothing is dropped).

Same type-into-field mechanism as the first-party emoji menu, with a
clipboard fallback for the no-window case.

## Files

| File | Purpose |
|---|---|
| `manifest.json` | Omarchy plugin manifest (`signal-six.kaomarchy`, overlay, keepLoaded) |
| `Kaomoji.qml` | Searchable overlay UI |
| `KaomojiSearch.js` | Parse + filter logic (QML-importable, Node-testable) |
| `kaomoji.json` | Bundled dataset: `{"k": "<kaomoji>", "s": "<search text>"}` |
| `kaomoji-insert.sh` | Clipboard + synthesized-paste inserter |
| `build/build_kaomoji_dataset.py` | Dataset builder from kaomoji-data |
| `build/test_search.js` | Node smoke tests for the filter logic |

## License

MIT — see [LICENSE](LICENSE). Dataset credits and license in
[LICENSE-UPSTREAM](LICENSE-UPSTREAM).
