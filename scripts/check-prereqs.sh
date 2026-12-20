#!/usr/bin/env bash
# Check the Linux libLLVM lookup in bootstrap.sh's prereqs() against a
# stubbed loader cache.
#
#   scripts/check-prereqs.sh
#
# OpenVAF-reloaded needs libLLVM 18, which prereqs() looks for in
# `ldconfig -p`. The cache is read in full and matched in the shell: a
# reader that stops at the first match (grep -q) leaves ldconfig writing
# into a closed pipe, and under pipefail the SIGPIPE (exit 141) then
# reports an installed library as missing, at random, on a host whose
# cache runs on past the match (#176). A stub ldconfig prints one named
# entry and then 100,000 unrelated ones, the shape that triggers it, and
# this check
#   - runs the early-reader pipeline on that stub and requires exit 141,
#     so the stub is shown to be long enough to expose the defect,
#   - runs prereqs() with each supported soname and requires nothing to
#     be reported missing, and
#   - runs it with an unsupported LLVM soname and requires the
#     missing-library diagnostic.
# Every other command prereqs() looks for is stubbed too, so the result
# does not depend on the host, and it runs with PREREQS=0, which is what
# --no-prereqs sets: neither the package installer nor a build starts.
# Exit status 0 when every check passes, 1 otherwise.

set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

work=$(mktemp -d "${TMPDIR:-/tmp}/check-prereqs.XXXXXX")
trap 'rm -rf "$work"' EXIT
bin="$work/bin"
mkdir "$bin"
for c in curl git make tar python3 bison flex cc; do printf '#!/bin/sh\nexit 0\n' > "$bin/$c"; done
cat > "$bin/ldconfig" <<'STUB'
#!/usr/bin/env bash
# The entry LDCACHE names, then 100,000 unrelated ones.
printf '\t%s (libc6,x86-64) => /lib/x86_64-linux-gnu/%s\n' "$LDCACHE" "$LDCACHE"
awk 'BEGIN { for (i = 0; i < 100000; i++) printf "\tlibstub%d.so.1 (libc6,x86-64) => /lib/x86_64-linux-gnu/libstub%d.so.1\n", i, i }'
STUB
chmod +x "$bin"/*
export PATH="$bin:$PATH" LDCACHE=libLLVM.so.18.1

# shellcheck source=bootstrap.sh
. "$REPO/bootstrap.sh"
OS=Linux NEED_OPENVAF=1 PREREQS=0

pass=0 fail=0
ok() { printf 'ok    %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL  %s\n' "$*"; fail=$((fail + 1)); }
show() { printf '%s\n' "$out" | sed 's/^/        /'; }

# early_reader: the lookup as it was, a grep -q that stops at the first
# match while ldconfig is still writing. Prints nothing; its status is the
# pipeline's under pipefail.
early_reader() {
  ( set -o pipefail; ldconfig -p 2>/dev/null | grep -q 'libLLVM.so.18.1\|libLLVM-18.so' )
}

# run_prereqs SONAME: prereqs() against a cache that holds SONAME. Sets rc and out.
run_prereqs() {
  LDCACHE=$1
  rc=0
  out=$(prereqs 2>&1) || rc=$?
}

for lib in libLLVM.so.18.1 libLLVM-18.so; do
  LDCACHE=$lib
  rc=0; early_reader || rc=$?
  if [ "$rc" = 141 ]; then
    ok "$lib, then 100,000 entries: the early-reader pipeline exits 141 (SIGPIPE), so the stub exposes the defect"
  else
    bad "$lib, then 100,000 entries: the early-reader pipeline exits $rc, not 141; the stub is too short to expose the defect"
  fi

  run_prereqs "$lib"
  if [ "$rc" = 0 ] && ! printf '%s\n' "$out" | grep -q missing; then
    ok "prereqs() with $lib in the cache: nothing missing"
  else
    bad "prereqs() with $lib in the cache: exit $rc, expected 0 with nothing missing"
    show
  fi
done

run_prereqs libLLVM.so.19.1
if [ "$rc" = 1 ] && printf '%s\n' "$out" | grep -q '^bootstrap: missing: libLLVM-18\. On Debian/Ubuntu:'; then
  ok "prereqs() with no supported soname in the cache: stops with the missing-library diagnostic"
else
  bad "prereqs() with libLLVM.so.19.1 in the cache: exit $rc, expected 1 and 'missing: libLLVM-18'"
  show
fi

printf '\n%d/%d checks passed\n' "$pass" "$((pass + fail))"
[ "$fail" = 0 ] || exit 1
