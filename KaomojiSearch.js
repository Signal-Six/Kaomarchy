// Kaomoji dataset parsing + search filtering.
//
// Dataset entry shape: {"k": "<kaomoji>", "s": "<kaomoji> <keywords…>"}
// (same convention as the first-party emoji plugin: first field is the
// character text, the rest is the search index).
//
// This file is imported by Kaomoji.qml as a QML JS module and is also
// Node-testable (see build/test_search.js).

function parseKaomoji(raw) {
  try {
    var data = JSON.parse(String(raw || ""))
    return Array.isArray(data) ? data : []
  } catch (e) {
    return []
  }
}

function normalizedQuery(query) {
  return String(query || "").trim().toLowerCase()
}

function keywordText(item) {
  return String((item && item.s) || "").toLowerCase()
}

// Returns entries whose kaomoji text or any keyword contains the query.
// Empty query returns the full list (capped at `limit`).
function filterKaomoji(values, query, limit) {
  var list = Array.isArray(values) ? values : []
  var needle = normalizedQuery(query)
  var max = limit === undefined || limit === null ? 1000 : Number(limit)
  if (isNaN(max)) max = 1000
  max = Math.max(0, max)
  if (max === 0) return []

  var out = []
  for (var i = 0; i < list.length; i++) {
    var item = list[i]
    if (!item || !item.k) continue
    var hay = keywordText(item)
    if (!hay && item.k) hay = String(item.k).toLowerCase()
    if (!needle || hay.indexOf(needle) >= 0) {
      out.push(item)
      if (out.length >= max) break
    }
  }
  return out
}

if (typeof module !== "undefined") {
  module.exports = {
    parseKaomoji: parseKaomoji,
    normalizedQuery: normalizedQuery,
    keywordText: keywordText,
    filterKaomoji: filterKaomoji
  }
}
