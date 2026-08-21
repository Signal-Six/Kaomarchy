# Changelog

## 1.0.1 — 2026-08-21

Supply-chain hardening for the kaomoji dataset (marketplace audit
`remote-git-execution-unpinned`, HANCORE-linux/omarchy-plugin-marketplace#1061):

- `build/build_kaomoji_dataset.py` no longer fetches a mutable upstream
  branch. The upstream source is bound to a full 40-character commit SHA
  (`UPSTREAM_COMMIT`), fetched **at that commit**, and verified against
  GitHub's tree (git blob object ids) and recorded SHA-256 hashes.
  Fail-closed: wrong commit, branch/tag input, tampered content, or missing
  provenance all abort the build.
- New `build/dataset-source.json` provenance record: upstream repository,
  pinned commit, commit date, and per-file SHA-256 + git blob SHA.
- `kaomoji.json` re-verified byte-identical to the pinned upstream commit
  `60c92ea4e85279ad42ff525e9a40464ebeb1003e` (1,661 entries).
- README: the unpinned `git clone <branch>` refresh block is removed; the
  pinned, SHA-only refresh procedure now lives in `CONTRIBUTING.md` (plain
  text blocks) with a provenance section.
- No change to runtime behavior: the plugin still ships and loads the
  committed `kaomoji.json` offline.

## 1.0.0 — 2026-08-20

Initial release: searchable kaomoji overlay, type-into-field insertion with
clipboard fallback, deterministic Hyprland active-workspace routing.
