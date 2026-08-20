#!/usr/bin/env python3
"""Build kaomoji.json for the Kaomarchy plugin from kaomojikan/kaomoji-data.

Sources (MIT license, see LICENSE-UPSTREAM):
  https://raw.githubusercontent.com/kaomojikan/kaomoji-data/main/kaomoji.json
  https://raw.githubusercontent.com/kaomojikan/kaomoji-data/main/categories.json

Rules:
  - Drop multi-line / tabbed faces (they are multi-line ASCII art and break
    fixed-height single-line cells).
  - De-duplicate identical kaomoji text, merging category/tag/reading data.
  - Emit {"k": "<kaomoji text>", "s": " <search keywords> "} entries, matching
    the shape the first-party emoji plugin uses ({e, k}) — `k` doubles as the
    search index, `s` is the kaomoji itself.

Usage:
  python3 build/build_kaomoji_dataset.py [--src-dir DIR] [--out FILE]
"""

import argparse
import json
import sys
import urllib.request

UPSTREAM = {
    "kaomoji": "https://raw.githubusercontent.com/kaomojikan/kaomoji-data/main/kaomoji.json",
    "categories": "https://raw.githubusercontent.com/kaomojikan/kaomoji-data/main/categories.json",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Kaomarchy-dataset-build"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_sources(src_dir):
    import os

    if src_dir:
        kaomoji = json.load(open(os.path.join(src_dir, "kaomoji.json"), encoding="utf-8"))
        cats = json.load(open(os.path.join(src_dir, "categories.json"), encoding="utf-8"))
    else:
        kaomoji = fetch(UPSTREAM["kaomoji"])
        cats = fetch(UPSTREAM["categories"])
    return kaomoji, cats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src-dir", help="dir containing kaomoji.json + categories.json (default: fetch)")
    parser.add_argument("--out", default="kaomoji.json", help="output path (default: ./kaomoji.json)")
    args = parser.parse_args()

    entries, categories = load_sources(args.src_dir)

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
    print(
        f"built {args.out}: {len(out)} kaomoji "
        f"(source {len(entries)}, dropped {multiline} multi-line, merged {dropped_by_dup} duplicates)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
