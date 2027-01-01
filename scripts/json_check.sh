#!/bin/sh
# JSON check: every tracked *.json file is UTF-8 and holds exactly one JSON document, as RFC 8259 defines it. An empty
# file, two documents in one file, a comma too many, NaN, Infinity, +1 and 01 all fail. Needs node for JSON.parse: jq
# is too lenient for this. A key given twice is allowed.
set -eu
command -v node > /dev/null || { echo "json: node is not installed, so nothing was checked" >&2; exit 1; }
list=$(mktemp)
trap 'rm -f "$list"' EXIT
git ls-files -z -- ':(icase)*.json' > "$list"
[ -s "$list" ] || { echo "json: no tracked JSON file found, so nothing was checked" >&2; exit 1; }
# node reads the names from stdin, each ending in a NUL, so no name can be taken for an option.
node -e '
  const fs = require("fs");
  const utf8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  for (const name of utf8.decode(fs.readFileSync(0)).split("\0").slice(0, -1)) {
    try {
      JSON.parse(utf8.decode(fs.readFileSync("./" + name)));
      console.log("json OK: " + name);
    } catch (e) {
      console.error("json: " + name + ": " + e.message);
      process.exitCode = 1;
    }
  }' < "$list"
