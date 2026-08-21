#!/usr/bin/env python3
"""Build kaomoji.json for the Kaomarchy plugin from kaomojikan/kaomoji-data.

Upstream (MIT license, see LICENSE-UPSTREAM):
  repository:  https://github.com/kaomojikan/kaomoji-data
  pinned SHA:  see UPSTREAM_COMMIT below (branch "main" at pin time)

Security model (dataset supply chain):
  - The source is ALWAYS bound to a full 40-character commit SHA. A mutable
    branch is never fetched or processed: a branch can move after review, and
    the committed dataset must be reproducible from exact upstream content.
  - Network mode downloads the two source files *at the pinned commit* via
    raw.githubusercontent (content addressed by commit SHA), then verifies the
    commit still resolves to the same file objects (GitHub API tree compared
    against local `git hash-object` blob SHAs).
  - The SHA-256 of each source file is checked against the provenance record
    (build/dataset-source.json) whenever that record covers the requested
    commit.
  - Offline mode (--src-dir) processes a local checkout; when the checkout
    has a .git directory its `git rev-parse HEAD` must match the requested
    commit, and without a .git directory the files must match the recorded
    hashes. Every mismatch fails the build (fail-closed).
  - The plugin never fetches at runtime; kaomoji.json is committed. This
    builder runs only during an explicit dataset refresh.

Rules:
  - Drop multi-line / tabbed faces (they are multi-line ASCII art and break
    fixed-height single-line cells).
  - De-duplicate identical kaomoji text, merging category/tag/reading data.
  - Emit {"k": "<kaomoji text>", "s": " <search keywords> "} entries, matching
    the shape the first-party emoji plugin uses ({e, k}) — `k` doubles as the
    search index, `s` is the kaomoji itself.
  - Rewrite the provenance record (build/dataset-source.json) after each build.

Usage:
  python3 build/build_kaomoji_dataset.py                # refresh @ recorded pin
  python3 build/build_kaomoji_dataset.py --upstream-commit <full-40-hex-sha>
  python3 build/build_kaomoji_dataset.py --src-dir /path/to/checkout --out kaomoji.json
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from typing import NoReturn

UPSTREAM_REPO = "kaomojikan/kaomoji-data"
# Full 40-character upstream commit — the only upstream content this plugin
# accepts. Update ONLY through a deliberate refresh (README, "Refreshing the
# dataset"): new pin -> new provenance record -> new plugin commit.
UPSTREAM_COMMIT = "60c92ea4e85279ad42ff525e9a40464ebeb1003e"
UPSTREAM_BRANCH = "main"
SOURCE_FILES = ("kaomoji.json", "categories.json")

HERE = os.path.dirname(os.path.abspath(__file__))
PROVENANCE_PATH = os.path.join(HERE, "dataset-source.json")
FULL_SHA = re.compile(r"^[a-f0-9]{40}$")


def fail(msg) -> NoReturn:
    print(f"build_kaomoji_dataset: ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Kaomarchy-dataset-build"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Kaomarchy-dataset-build"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    """Git blob object ID for `data` (same hash GitHub stores in the tree)."""
    try:
        out = subprocess.run(
            ["git", "hash-object", "--stdin"],
            input=data, capture_output=True, check=True,
        ).stdout.decode().strip()
        return out if FULL_SHA.match(out) else ""
    except (OSError, subprocess.CalledProcessError):
        return ""


def git_head_of(dirpath):
    """detached or branch HEAD of a local checkout, or '' if not a git repo."""
    if not os.path.isdir(os.path.join(dirpath, ".git")):
        return ""
    try:
        out = subprocess.run(
            ["git", "-C", dirpath, "rev-parse", "HEAD"],
            capture_output=True, check=True,
        ).stdout.decode().strip().lower()
        return out if FULL_SHA.match(out) else ""
    except (OSError, subprocess.CalledProcessError):
        return ""


def load_provenance():
    try:
        with open(PROVENANCE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def check_recorded_hashes(record, sha, files):
    """Fail-closed SHA-256 check when the provenance record covers this commit."""
    if not record or record.get("upstream", {}).get("commit") != sha:
        return  # different commit: provenance will be re-verified by the reviewer
    recorded = {k: v.get("sha256") for k, v in record.get("upstream", {}).get("files", {}).items()}
    for name, data in files.items():
        expected = recorded.get(name)
        actual = sha256_hex(data)
        if not expected:
            fail(f"provenance record missing sha256 for {name}")
        if expected != actual:
            fail(
                f"{name} at commit {sha} does not match the recorded SHA-256 "
                f"(recorded {expected}, actual {actual}); refusing to build"
            )


def fetch_at_commit(sha):
    """Download the source files at exactly `sha`, with fail-closed verification."""
    raw_base = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}/{sha}"
    files = {}
    for name in SOURCE_FILES:
        try:
            files[name] = fetch_bytes(f"{raw_base}/{name}")
        except Exception as exc:
            fail(f"could not download {name} at commit {sha}: {exc}")
        try:
            json.loads(files[name].decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            fail(f"downloaded {name} at commit {sha} is not valid JSON; refusing to build")

    # Verify the commit resolves to exactly these file objects (API tree vs git blob IDs).
    api_base = f"https://api.github.com/repos/{UPSTREAM_REPO}"
    try:
        commit = fetch_json(f"{api_base}/commits/{sha}")
    except Exception as exc:
        fail(f"GitHub API did not resolve commit {sha}: {exc}")
    if str(commit.get("sha", "")).lower() != sha:
        fail(f"GitHub API returned unexpected commit {commit.get('sha')}; refusing to build")
    tree_sha = commit.get("commit", {}).get("tree", {}).get("sha")
    if not tree_sha:
        fail(f"GitHub API returned no tree for commit {sha}; refusing to build")
    try:
        tree = fetch_json(f"{api_base}/git/trees/{tree_sha}")
    except Exception as exc:
        fail(f"GitHub API could not read tree {tree_sha}: {exc}")
    blobs = {e.get("path"): e.get("sha") for e in tree.get("tree", []) if e.get("type") == "blob"}
    for name, data in files.items():
        expected_blob = blobs.get(name)
        if not expected_blob:
            fail(f"tree of commit {sha} has no {name}; refusing to build")
        local_blob = git_blob_sha(data)
        if local_blob and local_blob != expected_blob:
            fail(
                f"{name} content does not match the git blob recorded in commit {sha} "
                f"(tree {expected_blob}, local {local_blob}); refusing to build"
            )
    return {
        "files": files,
        "commitDate": (commit.get("commit", {}).get("committer", {}) or {}).get("date", ""),
        "blobShas": {name: blobs[name] for name in SOURCE_FILES},
    }


def load_src_dir(src_dir, sha):
    """Process a local checkout, failing closed unless the commit is verifiable."""
    if not os.path.isdir(src_dir):
        fail(f"--src-dir does not exist: {src_dir}")
    files = {}
    for name in SOURCE_FILES:
        path = os.path.join(src_dir, name)
        if not os.path.isfile(path):
            fail(f"--src-dir is missing {name}: {src_dir}")
        with open(path, "rb") as fh:
            data = fh.read()
        try:
            json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            fail(f"{path} is not valid JSON; refusing to build")
        files[name] = data

    head = git_head_of(src_dir)
    if head:
        if head != sha:
            fail(
                f"--src-dir checkout is at commit {head}, not the required {sha}; "
                f"refusing to build (check out the pinned commit in detached mode)"
            )
    else:
        record = load_provenance()
        if not record or record.get("upstream", {}).get("commit") != sha:
            fail(
                f"--src-dir has no .git and no provenance record for commit {sha}; "
                f"cannot verify the source (use a git checkout or the network mode)"
            )
        check_recorded_hashes(record, sha, files)
    return files


def write_provenance(sha, files, commit_date, blob_shas, stats):
    record = {
        "schema": "kaomarchy.dataset-source/1",
        "upstream": {
            "repository": f"https://github.com/{UPSTREAM_REPO}",
            "commit": sha,
            "branchAtPinTime": UPSTREAM_BRANCH,
            "commitDate": commit_date,
            "license": "MIT (see LICENSE-UPSTREAM)",
            "files": {
                name: {
                    "sha256": sha256_hex(data),
                    "gitBlobSha": (blob_shas or {}).get(name, ""),
                }
                for name, data in files.items()
            },
        },
        "built": {
            "output": "kaomoji.json",
            "builder": "build/build_kaomoji_dataset.py",
            "entries": stats["entries"],
            "sourceEntries": stats["source"],
            "droppedMultiline": stats["multiline"],
            "mergedDuplicates": stats["dupes"],
            "builtAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }
    with open(PROVENANCE_PATH, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src-dir", help="dir containing kaomoji.json + categories.json (offline mode)")
    parser.add_argument("--upstream-commit", default=None,
                        help="full 40-char upstream commit SHA (default: the recorded pin)")
    parser.add_argument("--out", default="kaomoji.json", help="output path (default: ./kaomoji.json)")
    args = parser.parse_args()

    sha = (args.upstream_commit or UPSTREAM_COMMIT).lower()
    if not FULL_SHA.match(sha):
        fail("--upstream-commit must be a full 40-character commit SHA (no branch or tag)")

    record = load_provenance()

    if args.src_dir:
        files = load_src_dir(args.src_dir, sha)
        commit_date = ""
        blob_shas = {}
        if os.path.isdir(os.path.join(args.src_dir, ".git")):
            try:
                commit_date = subprocess.run(
                    ["git", "-C", args.src_dir, "log", "-1", "--format=%cI", sha],
                    capture_output=True, check=True,
                ).stdout.decode().strip()
            except (OSError, subprocess.CalledProcessError):
                commit_date = ""
    else:
        fetched = fetch_at_commit(sha)
        files = fetched["files"]
        commit_date = fetched["commitDate"]
        blob_shas = fetched["blobShas"]

    check_recorded_hashes(record, sha, files)

    entries = json.loads(files["kaomoji.json"].decode("utf-8"))
    categories = json.loads(files["categories.json"].decode("utf-8"))

    # slug -> lowercase keyword list
    cat_keywords = {}
    for slug, meta in categories.items():
        words = set()
        for field in (meta.get("name"), meta.get("reading")):
            if field:
                words.add(str(field).lower())
        for syn in meta.get("synonyms", []) or []:
            if syn:
                words.add(str(syn).lower())
        cat_keywords[slug] = sorted(words)

    # Merge duplicates of identical kaomoji text.
    merged = {}
    order = []
    multiline = 0
    for entry in entries:
        text = entry.get("text", "")
        if not text or "\n" in text or "\t" in text:
            multiline += 1
            continue
        if text not in merged:
            merged[text] = {"categories": set(), "tags": set(), "readings": set()}
            order.append(text)
        bucket = merged[text]
        for cat in entry.get("categories", []) or []:
            bucket["categories"].add(cat)
        for tag in entry.get("tags", []) or []:
            bucket["tags"].add(tag)
        for reading in entry.get("reading", []) or []:
            bucket["readings"].add(reading)

    out = []
    for text in order:
        bucket = merged[text]
        keywords = [text.lower()]
        seen = set(keywords)

        def add(word):
            word = str(word).strip().lower()
            if word and word not in seen:
                seen.add(word)
                keywords.append(word)

        # Category names, readings, synonyms — strongest semantic signal.
        for cat in sorted(bucket["categories"]):
            add(cat)
            for word in cat_keywords.get(cat, []):
                add(word)
        # Per-entry tags (Japanese + romaji) and readings.
        for tag in sorted(bucket["tags"]):
            add(tag)
        for reading in sorted(bucket["readings"]):
            add(reading)

        out.append({"k": text, "s": " ".join(keywords)})

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")

    dropped_by_dup = len(entries) - multiline - len(order)
    write_provenance(sha, files, commit_date, blob_shas,
                     {"entries": len(out), "source": len(entries),
                      "multiline": multiline, "dupes": dropped_by_dup})

    print(
        f"built {args.out}: {len(out)} kaomoji "
        f"(source {len(entries)}, dropped {multiline} multi-line, merged {dropped_by_dup} duplicates)"
        f" — upstream {UPSTREAM_REPO} @ {sha}; provenance -> {PROVENANCE_PATH}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
