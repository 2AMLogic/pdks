#!/usr/bin/env bash
# Check the platform refusals of bootstrap.sh and check-bsimcmg111.sh.
#
#   scripts/check-platform.sh
#
# On Linux arm64 the host's own uname is used; elsewhere a stub reports
# Linux/aarch64. There, a selection that needs OpenVAF-reloaded (one PDK, a
# mix, or all) and check-bsimcmg111.sh must exit nonzero, say why, and create
# nothing under the prefix. A stubbed unknown platform must be refused too.
# Every expected refusal happens before any fetch or build, so this is quick.
# Exit status 0 when every check passes, 1 otherwise.

set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

work=$(mktemp -d "${TMPDIR:-/tmp}/check-platform.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/bin" "$work/prefix"

# stub_uname OS ARCH: put a uname on PATH that reports them.
stub_uname() {
  printf '#!/bin/sh\ncase $1 in -s) echo %s ;; -m) echo %s ;; esac\n' "$1" "$2" > "$work/bin/uname"
  chmod +x "$work/bin/uname"
  export PATH="$work/bin:$PATH"
}

pass=0 fail=0
ok() { printf 'ok    %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL  %s\n' "$*"; fail=$((fail + 1)); }

# refused NAME MESSAGE CMD...: CMD --prefix DIR exits nonzero, prints MESSAGE
# and creates nothing, for a DIR that exists (empty) and one that does not.
refused() {
  local name=$1 msg=$2 dir rc out; shift 2
  for dir in "$work/prefix" "$work/absent"; do
    rc=0; out=$("$@" --prefix "$dir" --no-prereqs 2>&1) || rc=$?
    if [ "$rc" != 0 ] && [[ $out == *"$msg"* ]] && [ -z "$(ls -A "$work/prefix")" ] && [ ! -e "$work/absent" ]; then
      ok "$name (${dir##*/} prefix): exit $rc: $out"
    else
      bad "$name (${dir##*/} prefix): exit $rc, expected nonzero, nothing created, and: $msg"
      printf '%s\n' "$out"
    fi
  done
}

if [ "$(uname -s)/$(uname -m)" != Linux/aarch64 ]; then stub_uname Linux aarch64; fi

native="PDKs that run on Linux arm64: sky130, gf180mcu, tr1um."
refused "--pdk asap7" "Cannot run here: asap7. $native" "$REPO/bootstrap.sh" --pdk asap7
refused "--pdk sky130,ihp-sg13g2" "Cannot run here: ihp-sg13g2. $native" "$REPO/bootstrap.sh" --pdk sky130,ihp-sg13g2
refused "--pdk all" "Cannot run here: gt2n, asap7, asap5, ihp-sg13g2, ihp-sg13cmos5l. $native" "$REPO/bootstrap.sh" --pdk all
refused "check-bsimcmg111.sh" "OpenVAF-reloaded has no Linux arm64 build" "$REPO/scripts/check-bsimcmg111.sh"

stub_uname Linux riscv64
refused "unknown platform" "unsupported platform Linux/riscv64" "$REPO/bootstrap.sh" --pdk sky130

printf '\n%d/%d checks passed\n' "$pass" "$((pass + fail))"
[ "$fail" = 0 ] || exit 1
