#!/usr/bin/env bats
# TK-0001: docs/decisions.md records every decision of PRD 2.2 (D-s..D-ak) and the toolchain.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/../../.." && pwd)"
  F="$ROOT/docs/decisions.md"
}

section() { # print the body of section number $1
  awk -v n="$1" '
    /^## [0-9]+\. / { insec = ($2 == n".") ; next }
    insec { print }
  ' "$F"
}

@test "1. docs/decisions.md exists" {
  [ -f "$F" ]
}

@test "2. one row for each decision D-s..D-ak" {
  for id in s t u v w x y z aa ab ac ad ae af ag ah ai aj ak; do
    run grep -c "^| D-$id |" "$F"
    [ "$output" = "1" ] || { echo "D-$id rows: $output"; return 1; }
  done
}

@test "3. no decision row is still Proposed; each is Confirmed or Changed" {
  rows="$(section 1 | grep '^| D-')"
  [ -n "$rows" ]
  ! echo "$rows" | grep -q '| Proposed |'
  [ "$(echo "$rows" | grep -cE '\| (Confirmed|Changed) \|')" = "$(echo "$rows" | wc -l)" ]
}

@test "4. section 2 has exactly one row per tool (22 tools)" {
  tools="cue task python pytest bats yq jq kubectl crossplane actionlint gh oras cosign syft docker kind helm argocd kyverno promtool terraform az"
  for t in $tools; do
    run bash -c "awk '/^## 2\\. /{s=1;next} /^## /{s=0} s' '$F' | grep -c '^| \`$t\` |'"
    [ "$output" = "1" ] || { echo "$t rows: $output"; return 1; }
  done
  n="$(section 2 | grep -c '^| `')"
  [ "$n" = "22" ]
}

@test "5. every tool version is TO-BE-PINNED or a real version" {
  while IFS='|' read -r _ tool ver _; do
    ver="$(echo "$ver" | xargs)"
    [[ "$ver" == "TO-BE-PINNED" || "$ver" =~ ^v?[0-9]+\.[0-9]+ ]] || { echo "bad version for $tool: $ver"; return 1; }
  done < <(section 2 | grep '^| `')
}

@test "6. sections 1 to 6 exist" {
  for n in 1 2 3 4 5 6; do
    grep -q "^## $n\. " "$F" || { echo "missing section $n"; return 1; }
  done
}

@test "7. no company values in product docs" {
  ! grep -qiE 'bhhc|control-plane-pestack|mg-opencp-|grp-opencp-' "$F"
}
