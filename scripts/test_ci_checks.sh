#!/bin/sh
# The CI-only checks can fail: json-check, contracts and comply each run on a copy of the repo, first as it is,
# then with a fault planted. The command is the one the workflow runs. Needs node, pv and pmat. Run from the repo root.
set -u
fail=0
bad() { fail=$((fail + 1)); echo "FAIL: $1"; }
for t in node pv pmat; do command -v "$t" > /dev/null || { echo "FAIL: $t is not installed"; exit 1; }; done
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "${tmp:?}"' EXIT
trap 'exit 1' INT TERM
tree=$tmp/tree
# A clone with its own index, the files as they are here, and the two things the checks read from the git setup.
# The blank line added to a JSON file stands for an edit that is not committed: the copy is then not HEAD, and must still pass.
git clone -q . "$tree" && git ls-files -z | tar --null -T - -cf - | tar -xf - -C "$tree" \
  && git -C "$tree" update-ref refs/remotes/origin/main "$(git rev-parse origin/main)" \
  && git -C "$tree" remote set-url origin "$(git remote get-url origin)" \
  && echo >> "$tree/scripts/review_template.json" \
  && git -C "$tree" add -A || { echo "FAIL: could not copy the repo"; exit 1; }
start=$(git -C "$tree" write-tree)
# No sign-in to GitHub here, so the name of the required check is given. The real comply step reads it from GitHub.
run() { (cd "$tree" && PMAT_REQUIRED_STATUS_CHECKS=gate make "$1") > "$tmp/out" 2>&1; }
# workflow DIR: one line per way in which a new check could be missing, skipped or ignored.
# LIMIT: this stops mistakes and the plain ways round the checks, not a change written to deceive. It does not read what
# the actions, tools and scripts of a job do. Whoever reviews a change of ci.yml, Makefile or this file has to.
workflow() {
  w=$1/.github/workflows/ci.yml
  for t in json-check contracts comply; do
    [ "$(job contracts "$w" | grep -cxF "        run: make $t")" -eq 1 ] || echo "the job contracts has no step that runs make $t"
  done
  job contracts "$w" | grep -qxF "        run: sh scripts/test_ci_checks.sh" || echo "the job contracts does not run this test"
  for c in "make gate-rust" "make browser-rust"; do
    [ "$(job rust "$w" | grep -cxF "        run: $c")" -eq 1 ] || echo "the job rust has no step that runs $c"
  done
  for t in gate-rust browser-rust; do
    recipe "$t" "$1/Makefile" | cmp -s - "$tmp/$t" || echo "make $t runs more or less than it must"
    # What make would run here, in CI and with nothing in the environment. The commands are the lines of the rule above.
    tail -n +2 "$tmp/$t" | sed -e "s/^$(printf "\t")//" -e 's/\$(PYTHON)/python3/' -e "s#\$(CURDIR)#$(cd "$1" && pwd -P)#" -e 's/\$\$/$/g' > "$tmp/wanted"
    (cd "$1" && env -u MAKEFLAGS -u MAKELEVEL -u PYTHON CI=true make -n "$t") 2>&1 | cmp -s - "$tmp/wanted" \
      && (cd "$1" && env -i PATH="$PATH" make -n "$t") 2>&1 | cmp -s - "$tmp/wanted" || echo "make would run something else for $t"
  done
  [ -z "$(find "$1" -maxdepth 1 -name GNUmakefile -o -maxdepth 1 -name makefile)" ] || echo "there is a second makefile"
  grep -vE "^(#|\.PHONY)|$(printf "\t")" "$1/Makefile" | grep -qE "^[^:=]*[^:=a-z-](gate|browser)-rust|^(gate|browser)-rust([^:]|:.)" && echo "the Makefile has another rule for a Rust target"
  grep -v "^#" "$1/Makefile" | grep -qE "\.IGNORE|\.ONESHELL|SHELL|MAKEFLAGS" && echo "the Makefile changes how make runs commands"
  recipe gate "$1/Makefile" | grep -qF "the Rust part was NOT checked" || echo "make gate does not say that it leaves the Rust part out"
  grep -qE "continue-on-error|\|\|" "$w" && echo "ci.yml lets a step fail without failing the job"
  grep -qE "MAKEFLAGS|PYTHON[\"']? *:" "$w" && echo "ci.yml tells make how to run with MAKEFLAGS or PYTHON, so a target could do nothing"
  grep -qE "PYTEST_ADDOPTS|GITHUB_ENV" "$w" && echo "ci.yml changes the environment of later steps or of pytest"
  grep -qE "(^|[^A-Za-z0-9_-])(ref|repository)[\"']? *:" "$w" && echo "ci.yml checks out another commit than the one it reports on"
  # Only the job gate has a condition: it must run, and fail, when a job before it was skipped or cancelled.
  always='    if: ${{ always() }}'
  [ "$(grep -E "(^|[^A-Za-z0-9_-])(if|shell|defaults)[\"']? *:" "$w")" = "$always" ] && job gate "$w" | grep -qxF "$always" \
    || echo "ci.yml has a condition or another shell, so a job or step could be skipped"
  job gate "$w" | grep -qxF '    needs: [lint, test, contracts, rust]' || echo "gate does not need every job"
  # The script of gate, run with the results GitHub could put in it.
  job gate "$w" | sed -n '/^        run: |$/,$p' | tail -n +2 > "$tmp/gate.sh"
  results success success success success || echo "gate fails when every job succeeded"
  for r in failure cancelled skipped; do
    results "$r" success success success && echo "gate passes when lint is $r"
    results success "$r" success success && echo "gate passes when test is $r"
    results success success "$r" success && echo "gate passes when contracts is $r"
    results success success success "$r" && echo "gate passes when rust is $r"
  done
  # With "|| true" in the recipe comply could not fail the step, nor report that. The command is not spelled out here:
  # CB-2100 would take this script, which the gate runs too, for the step that runs comply.
  sed -n "/^comply:/,/^$/p" "$1/Makefile" | tail -n +2 | tr -d "\n" | grep -qxE "$(printf "\t")pmat comply [c]heck" || echo "the comply recipe is not the bare command"
  (cd "$1" && grep -rlE "comply ([c]heck|[s]tatus)" --include='*.sh' .) && echo "a script names the comply command, so CB-2100 could pass without the step"
}
# recipe TARGET MAKEFILE: the rule of one target, and the whole of it if it is there twice.
recipe() { sed -n "/^$1:/,/^$/p" "$2" | sed "/^$/d"; }
# job NAME FILE: the lines of one job.
job() { awk -v j="  $1:" '/^  [a-z]/ { on = ($0 == j) } on' "$2"; }
# results LINT TEST CONTRACTS RUST: run the script of gate as GitHub does, with these results in it.
results() {
  sed -e "s/\${{ needs.lint.result }}/$1/" -e "s/\${{ needs.test.result }}/$2/" -e "s/\${{ needs.contracts.result }}/$3/" \
    -e "s/\${{ needs.rust.result }}/$4/" "$tmp/gate.sh" > "$tmp/gate-now.sh"
  bash -e "$tmp/gate-now.sh" > /dev/null 2>&1
}
# settings DIR: what .pmat.yaml says, comments left out, must be this and nothing else. A spelling that pmat reads and a
# search would miss is then refused too.
# supply DIR: the rules of cargo deny, comments left out, must be these, and no other file may come before them.
supply() {
  grep -vE "^ *(#|$)" "$1/deny.toml" | cmp -s - "$tmp/deny" || echo "deny.toml says more or less than it must"
  [ "$(cd "$1" && find . -name target -prune -o -name "*deny.toml" -print)" = ./deny.toml ] || echo "there is a second deny.toml"
}
settings() {
  grep -vE "^ *(#|$)" "$1/.pmat.yaml" | cmp -s - "$tmp/settings" || echo ".pmat.yaml says more or less than: CB-1700 and CB-1701 off, CB-1308 at L3"
}
cat > "$tmp/deny" <<'TOML'
[advisories]
version = 2
yanked = "deny"
[licenses]
version = 2
allow = ["Apache-2.0", "MIT", "Unicode-3.0"]
unused-allowed-license = "allow"
[bans]
multiple-versions = "deny"
wildcards = "deny"
[sources]
unknown-registry = "deny"
unknown-git = "deny"
allow-registry = ["https://github.com/rust-lang/crates.io-index"]
TOML
cat > "$tmp/settings" <<'YAML'
comply:
  checks:
    cb-1700:
      enabled: false
    cb-1701:
      enabled: false
  thresholds:
    min_verification_level: "L3"
YAML
cat > "$tmp/gate-rust" <<'MAKE'
gate-rust:
	cargo fmt --manifest-path crates/valencia-big-o/Cargo.toml --check
	cargo clippy --locked --manifest-path crates/valencia-big-o/Cargo.toml --all-targets -- -D warnings
	cargo clippy --locked --manifest-path crates/valencia-big-o/Cargo.toml --lib --target wasm32-unknown-unknown -- -D warnings
	cargo deny --manifest-path crates/valencia-big-o/Cargo.toml check
	CARGO_INCREMENTAL=1 cargo llvm-cov --locked --manifest-path crates/valencia-big-o/Cargo.toml --fail-under-lines 100 --ignore-filename-regex '(src/bin/capture|src/browser|build)\.rs$$'
	$(PYTHON) -m pytest -q -m rust
MAKE
cat > "$tmp/browser-rust" <<'MAKE'
browser-rust:
	cargo build --locked --release --lib --target wasm32-unknown-unknown --target-dir crates/valencia-big-o/target --manifest-path crates/valencia-big-o/Cargo.toml
	wasm-bindgen --target web --no-typescript --out-dir crates/valencia-big-o/target/page crates/valencia-big-o/target/wasm32-unknown-unknown/release/valencia_big_o.wasm
	cp crates/valencia-big-o/web/index.html crates/valencia-big-o/target/page/
	PAGE_DIR=$(CURDIR)/crates/valencia-big-o/target/page cargo test --locked --manifest-path crates/valencia-big-o/Cargo.toml --test browser -- --ignored --test-threads 2
MAKE

# passes TARGET, and planted TARGET TEXT NAME FILE SED: with FILE edited, TARGET must fail and print TEXT.
passes() { run "$1" || bad "$1 fails on the repo as it is: $(tail -n 3 "$tmp/out")"; }
planted() {
  cp "$tree/$4" "$tmp/save"
  sed -i "$5" "$tree/$4"
  cmp -s "$tree/$4" "$tmp/save" && bad "$3: the fault was not planted"
  if run "$1"; then bad "$1 passes with a fault: $3"
  elif ! grep -qF "$2" "$tmp/out"; then bad "$1 fails for another reason than: $3"
  else echo "$1 refuses: $3"; fi
  cp "$tmp/save" "$tree/$4"
}

# refused FUNCTION TEXT NAME FILE SED: with FILE edited, FUNCTION must print TEXT.
refused() {
  cp "$tree/$4" "$tmp/save"
  sed -i "$5" "$tree/$4"
  cmp -s "$tree/$4" "$tmp/save" && bad "$3: the fault was not planted"
  if "$1" "$tree" | grep -qF "$2"; then echo "$1 refuses: $3"; else bad "$1 misses: $3"; fi
  cp "$tmp/save" "$tree/$4"
}
for f in workflow settings supply; do out=$("$f" .); [ -z "$out" ] || bad "$out"; done
yml=.github/workflows/ci.yml
refused workflow "could be skipped" "if: false on a step" "$yml" "s/^\( *\)run: make json-check$/\1if: false\n&/"
refused workflow "could be skipped" "if: false on the job contracts" "$yml" "s/^    name: contracts$/    if: false\n&/"
refused workflow "could be skipped" "a quoted \"if\" : false on a step" "$yml" "s/^\( *\)run: make comply$/\1\"if\" : false\n&/"
refused workflow "could be skipped" "gate without always()" "$yml" "/^    if: .*always()/d"
refused workflow "without failing the job" "continue-on-error on a step" "$yml" "s/^\( *\)run: make comply$/\1continue-on-error: true\n&/"
refused workflow "tells make" "MAKEFLAGS: -n, with which make runs nothing" "$yml" "s/^permissions:/env:\n  MAKEFLAGS: -n\n&/"
refused workflow "does not need every job" "gate does not wait for contracts" "$yml" "s/, contracts, /, /"
refused workflow "when contracts is skipped" "gate does not read the result of contracts" "$yml" "/needs.contracts.result/d"
refused workflow "when contracts is skipped" "gate accepts a skipped job" "$yml" "s/\(.*needs.contracts.result }}\"\) = success/\1 != failure/"
refused workflow "does not need every job" "gate does not wait for rust" "$yml" "s/, rust\]/]/"
refused workflow "when rust is skipped" "gate does not read the result of rust" "$yml" "/needs.rust.result/d"
refused workflow "when rust is skipped" "gate accepts a skipped job rust" "$yml" "s/\(.*needs.rust.result }}\"\) = success/\1 != failure/"
refused workflow "when rust is cancelled" "gate accepts a cancelled job rust" "$yml" "s/test \(\"\${{ needs.rust.result }}\"\) = success/case \1 in success|cancelled) ;; *) exit 1 ;; esac/"
refused workflow "could be skipped" "if: false on the job rust" "$yml" "s/^    name: rust$/    if: false\n&/"
refused workflow "no step that runs make gate-rust" "the whole job rust is gone" "$yml" "/^  rust:/,/^$/d"
refused workflow "no step that runs make gate-rust" "the job rust without make gate-rust" "$yml" "/run: make gate-rust$/d"
refused workflow "no step that runs make gate-rust" "make gate-rust that only prints" "$yml" "s/run: make gate-rust$/run: make -n gate-rust/"
refused workflow "no step that runs make browser-rust" "the job rust without the browser" "$yml" "/run: make browser-rust$/d"
refused workflow "without failing the job" "continue-on-error on make gate-rust" "$yml" "s/^\( *\)run: make gate-rust$/\1continue-on-error: true\n&/"
refused workflow "tells make" "PYTHON: true, with which no test runs" "$yml" "s/^permissions:/env:\n  PYTHON: true\n&/"
for l in fmt "clippy.*targets" "clippy.*wasm32" deny llvm-cov; do
  refused workflow "more or less than it must" "make gate-rust without cargo $l" Makefile "/^\t\(CARGO_INCREMENTAL=1 \)\?cargo $l/d"
done
refused workflow "more or less than it must" "make gate-rust without the demo" Makefile "/pytest -q -m rust/d"
refused workflow "more or less than it must" "line coverage that leaves incremental builds to the environment" Makefile "s/CARGO_INCREMENTAL=1 cargo/cargo/"
refused workflow "more or less than it must" "90% of the lines are enough" Makefile "s/fail-under-lines 100/fail-under-lines 90/"
refused workflow "more or less than it must" "a command of make gate-rust may fail" Makefile "s/^\tcargo deny/\t-cargo deny/"
refused workflow "browser-rust runs more or less" "the browser test without its tests" Makefile "s/ --ignored --test-threads 2//"
refused workflow "another rule" "a second rule for gate-rust" Makefile "\$a gate-rust coverage2:\n\t@true"
refused workflow "another rule" "gate-rust in a rule with another target" Makefile "\$a nothing gate-rust:\n\t@true"
refused workflow "how make runs commands" ".IGNORE, with which nothing fails" Makefile "\$a .IGNORE:"
refused workflow "leaves the Rust part out" "make gate keeps silent about Rust" Makefile "/Rust part was NOT/d"
# new FUNCTION TEXT NAME FILE BYTES: with a new FILE of these printf BYTES, FUNCTION must print TEXT.
new() {
  printf "$5" > "$tree/$4"
  if "$1" "$tree" | grep -qF "$2"; then echo "$1 refuses: $3"; else bad "$1 misses: $3"; fi
  rm "$tree/$4"
}
refused workflow "make would run something else" "PYTHON ?= true" Makefile "s/^PYTHON ?= python3/PYTHON ?= true/"
refused workflow "make would run something else" "ifndef CI around the recipe" Makefile "s/^gate-rust:/ifndef CI\n\n&/; s/^\(.*pytest -q -m rust\)$/\1\n\nelse\ngate-rust:;@true\nendif/"
refused workflow "make would run something else" "a recipe that is empty without CI" Makefile "s/^gate-rust:/ifdef CI\n\n&/; s/^\(.*pytest -q -m rust\)$/\1\n\nelse\ngate-rust:;@true\nendif/"
new workflow "a second makefile" "a GNUmakefile, which make reads first" GNUmakefile 'gate-rust:\n\t@true\n'
refused workflow "how make runs commands" "another shell for one pattern of targets" Makefile "\$a %-rust: SHELL := /bin/true"
refused workflow "changes the environment" "PYTEST_ADDOPTS in the job rust" "$yml" "s/^          CHROME: google-chrome$/&\n          PYTEST_ADDOPTS: --collect-only/"
refused workflow "changes the environment" "a step of the job rust that writes to GITHUB_ENV" "$yml" "s/^\( *\)run: make gate-rust$/\1run: echo A=b >> \"\$GITHUB_ENV\"\n      - run: make gate-rust\n&/"
refused workflow "another commit" "the job rust checks out another ref" "$yml" "/^  rust:/,/setup-python/s/^\( *\)- uses: actions.checkout.*/&\n\1  with:\n\1    ref: main/"
for l in yanked multiple-versions wildcards unknown-registry unknown-git; do for to in warn allow; do
  refused supply "says more or less" "deny.toml: $l only $to" deny.toml "s/^$l = \"deny\"/$l = \"$to\"/"
done; done
refused supply "says more or less" "deny.toml: one more licence" deny.toml "s/\"MIT\", /&\"GPL-3.0\", /"
new supply "a second deny.toml" "a deny.toml in the crate, which cargo deny reads first" crates/valencia-big-o/deny.toml '[bans]\n'
refused settings "more or less" "a third check with \"enabled\": false" .pmat.yaml "s/^  thresholds:/    cb-400:\n      \"enabled\": false\n&/"
refused settings "more or less" "a third check with enabled : false" .pmat.yaml "s/^  thresholds:/    cb-400:\n      enabled : false\n&/"
refused settings "more or less" "a third check with {enabled: no}" .pmat.yaml "s/^  thresholds:/    cb-400: {enabled: no}\n&/"
refused settings "more or less" "CB-1308 at L1" .pmat.yaml "s/L3/L1/"

# json NAME FILE BYTES: with a tracked FILE of these printf BYTES, json-check must fail and name the file.
json() {
  printf "$3" > "$tree/$2"; git -C "$tree" add -A
  if run json-check; then bad "json-check passes with a fault: $1"
  elif ! grep -qF "json: $2: " "$tmp/out"; then bad "json-check fails for another reason than: $1"
  else echo "json-check refuses: $1"; fi
  rm -f "$tree/$2"; git -C "$tree" add -A
}
passes json-check
json "a comma after the last value" x.json '{"a": 1,}'
json "an empty file" x.json ''
json "two documents in one file" x.json '{} {}'
for n in NaN Infinity -Infinity inf +1 01 .5 1.; do json "$n for a number" x.json "{\"a\": $n}"; done
json "a byte that is not UTF-8" x.json '{"a": "\377"}'
json "a byte order mark" x.json '\357\273\277{}'
json "a fault in a file named -h.json" -h.json '{'
json "a fault in a file named -V.json" -V.json '{'
json "a fault in a file with a space in its name" 'a b.json' '{'
echo "{" > "$tree/broken.txt"
for to in nowhere broken.txt; do
  ln -s "$to" "$tree/link.json"; git -C "$tree" add -A
  if run json-check; then bad "json-check passes with a link to $to"; else echo "json-check refuses: a link to $to"; fi
  rm "$tree/link.json"
done
rm "$tree/broken.txt"
# Good files with hard names pass, and each is read.
printf '{}' > "$tree/-h.json"; printf '[1.5e3, "é"]' > "$tree/a b.json"; printf 0 > "$tree/$(printf 'a\nb').json"; git -C "$tree" add -A
passes json-check
[ "$(grep -c 'json OK: ' "$tmp/out")" -eq "$(($(git ls-files '*.json' | wc -l) + 3))" ] || bad "json-check does not read every file with a hard name"
# Nothing to check, or nothing to check it with, is not a pass.
git -C "$tree" rm -q --cached -- ':(icase)*.json'
if run json-check || ! grep -q 'no tracked JSON' "$tmp/out"; then bad "json-check passes with no tracked JSON file"; else echo "json-check refuses: no tracked JSON file"; fi
git -C "$tree" clean -fdq && git -C "$tree" read-tree --reset -u "$start"
git -C "$tree" diff --quiet HEAD -- scripts/review_template.json && bad "putting the JSON files back lost an edit that is not committed"
mkdir "$tmp/bin"; for t in sh git mktemp rm; do ln -s "$(command -v "$t")" "$tmp/bin/$t"; done
if (cd "$tree" && PATH="$tmp/bin" sh scripts/json_check.sh) > "$tmp/out" 2>&1 || ! grep -q 'node is not installed' "$tmp/out"
then bad "json-check does not say that node is missing"; else echo "json-check refuses: a machine without node"; fi

passes contracts
planted contracts 'sigma FAIL' "an entity type the vocabulary does not have" contracts/course1-demos-v1.yaml 's/^entity: {type: json/&x/'
planted contracts 'shapes FAIL' "a contract kind the shape does not allow" contracts/elo-parity-v1.yaml 's/^  kind: pattern/  kind: other/'
planted contracts 'contracts.nt/shapes.ttl are stale' "contracts.nt edited by hand" contracts/contracts.nt '$a # edited'

passes comply
planted comply '✗ CB-1308: ' "a contract with no falsification test" contracts/elo-parity-v1.yaml '/^falsification_tests:/,$d'
planted comply '✗ CB-1204: ' "a build script that does not read the contract" crates/valencia-big-o/build.rs 's/cargo:rustc-env=//'
planted comply '✗ CB-2100: ' "a gate without the comply step" "$yml" '/- name: pmat [c]omply/,/run: make/d'

if [ "$fail" -ne 0 ]; then echo "ci checks: $fail failure(s)"; exit 1; fi
echo "ci checks: every planted fault is refused"
