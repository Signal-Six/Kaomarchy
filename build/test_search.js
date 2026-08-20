// Smoke tests for KaomojiSearch.js (runs under Node; the same file is
// imported by Kaomarchy's Kaomoji.qml).
"use strict";

const assert = require("assert");
const path = require("path");
const fs = require("fs");

const Search = require(path.join(__dirname, "..", "KaomojiSearch.js"));
const datasetPath = path.join(__dirname, "..", "kaomoji.json");

let failures = 0;
function check(name, fn) {
  try {
    fn();
    console.log("ok  - " + name);
  } catch (e) {
    failures++;
    console.error("FAIL- " + name + ": " + e.message);
  }
}

check("parseKaomoji: real dataset parses", () => {
  const raw = fs.readFileSync(datasetPath, "utf8");
  const data = Search.parseKaomoji(raw);
  assert(Array.isArray(data));
  assert(data.length > 1000, "expected >1000 entries, got " + data.length);
  for (const item of data.slice(0, 50)) {
    assert(item.k && item.s, "every entry needs k and s");
  }
});

check("parseKaomoji: garbage returns []", () => {
  assert.deepStrictEqual(Search.parseKaomoji("not json"), []);
  assert.deepStrictEqual(Search.parseKaomoji(null), []);
});

check("filter: empty query returns everything (capped)", () => {
  const data = [
    { k: "a", s: "a cat" },
    { k: "b", s: "b dog" },
    { k: "c", s: "c fish" }
  ];
  assert.strictEqual(Search.filterKaomoji(data, "").length, 3);
  assert.strictEqual(Search.filterKaomoji(data, null).length, 3);
  assert.strictEqual(Search.filterKaomoji(data, "", 2).length, 2);
});

check("filter: matches kaomoji text itself", () => {
  const data = [
    { k: "(^_^)", s: "(^_^) smile" },
    { k: "o(*￣▽￣*)ブ", s: "o(*￣▽￣*)ブ cheers" },
    { k: "＞ω＜", s: "＞ω＜ cat cute" }
  ];
  const hits = Search.filterKaomoji(data, "(^_^)");
  assert.strictEqual(hits.length, 1);
  assert.strictEqual(hits[0].k, "(^_^)");
});

check("filter: matches keywords case-insensitively", () => {
  const data = [
    { k: "♡(・∀・)", s: "♡(・∀・) love cute かわいい" },
    { k: "(・_・)", s: "(・_・) blank meh" }
  ];
  assert.strictEqual(Search.filterKaomoji(data, "LOVE").length, 1);
  assert.strictEqual(Search.filterKaomoji(data, "Cute").length, 1);
  assert.strictEqual(Search.filterKaomoji(data, "かわいい").length, 1); // japanese
  assert.strictEqual(Search.filterKaomoji(data, "meh").length, 1);
});

check("filter: partial romaji substring works", () => {
  const data = [
    { k: "(=^･ω･^=)", s: "(=^･ω･^=) nadenade nade pet" },
    { k: "(¬_¬)", s: "(¬_¬) blank" }
  ];
  assert.strictEqual(Search.filterKaomoji(data, "nade").length, 1);
  assert.strictEqual(Search.filterKaomoji(data, "NADENADE").length, 1);
});

check("filter: romaji readings work", () => {
  const data = [
    { k: "(=^･ω･^=)", s: "(=^･ω･^=) なでなで nadenade pet" },
    { k: "(¬_¬)", s: "(¬_¬) 呆れ ureshii" }
  ];
  assert.strictEqual(Search.filterKaomoji(data, "nadenade").length, 1);
  assert.strictEqual(Search.filterKaomoji(data, "pet").length, 1);
  assert.strictEqual(Search.filterKaomoji(data, "呆れ").length, 1);
});

check("filter: limit respected", () => {
  const data = [];
  for (let i = 0; i < 50; i++) data.push({ k: "x" + i, s: "common x" + i });
  assert.strictEqual(Search.filterKaomoji(data, "common", 7).length, 7);
});

check("filter: missing fields skipped", () => {
  const data = [null, { s: "no k" }, { k: "fine", s: "ok" }, {}];
  const out = Search.filterKaomoji(data, "");
  assert.strictEqual(out.length, 1);
  assert.strictEqual(out[0].k, "fine");
});

if (failures) {
  console.error(failures + " test(s) failed");
  process.exit(1);
}
console.log("all search tests passed");
