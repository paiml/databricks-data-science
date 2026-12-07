#!/usr/bin/env bash
# contracts_check.sh [pv]: the pv ontology check over contracts/.
# Passes only when contracts/ holds at least one contract, the sigma and shapes
# (SHACL) gates pass, and contracts/contracts.nt + contracts/shapes.ttl equal
# what `pv extract contracts` derives (files canonical, graph derived).
# Exit 0 pass, 1 fail, 2 pv missing or too old (NOT RUN is never a pass).
set -euo pipefail

pv_bin="${1:-pv}"
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(dirname -- "$here")
cd -- "$root" || exit 2

if ! "$pv_bin" lint --help 2>/dev/null | grep -q -- '--gate'; then
  echo "contracts: NOT RUN -- $pv_bin has no 'lint --gate' (needs pv >= 0.68.2)" >&2
  exit 2
fi

shopt -s nullglob
yamls=(contracts/*.yaml)
if [[ ${#yamls[@]} -eq 0 ]]; then
  echo "contracts: FAIL -- no contracts/*.yaml" >&2
  exit 1
fi

rc=0
for g in sigma shapes; do
  if "$pv_bin" lint contracts --gate "$g" >/dev/null 2>&1; then
    echo "contracts: $g PASS"
  else
    echo "contracts: $g FAIL (run: $pv_bin lint contracts --gate $g)" >&2
    rc=1
  fi
done
if "$pv_bin" extract contracts --check >/dev/null 2>&1; then
  echo "contracts: extract fresh"
else
  echo "contracts: FAIL -- contracts.nt/shapes.ttl are stale: run $pv_bin extract contracts and commit" >&2
  rc=1
fi
exit "$rc"
