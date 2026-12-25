#!/usr/bin/env bash
# Build the BSIM-CMG 111 OSDI on its own and load it in the pinned ngspice.
#
#   scripts/check-bsimcmg111.sh --prefix DIR [--jobs N] [--no-prereqs]
#
# The standalone check for build_bsimcmg111 (pdks/bsimcmg.sh): it builds the
# model without going through a PDK, so CI runs it on its own. bootstrap.sh
# is sourced for the toolchain, the pins, the checksum and stamp helpers and
# compile_va, so what this builds is what bootstrap.sh builds for a PDK that
# needs the model, in the same layout: ngspice 47, OpenVAF-reloaded, then
# the 107 and the 111 .osdi side by side under DIR/tools/. It then
#   - loads the 111 .osdi in its own ngspice process with a synthetic n-type
#     card (ngspice/bsimcmg111/smoke.sp.in) and checks the RESULT lines, and
#   - calls build_bsimcmg111 a second time and requires the finished artifact
#     to be reused, the 107 one untouched.
# Every check is derived: no value is published for the model's default card,
# so each assertion follows from what an instance parameter means, and the
# sources are checked against the pins. Exit status 0 when every check
# passes, 1 otherwise.

set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

prefix="" jobs="" install_prereqs=1

while [ $# -gt 0 ]; do
  case $1 in
    --prefix) prefix=${2:?--prefix needs a value}; shift 2 ;;
    --prefix=*) prefix=${1#*=}; shift ;;
    --jobs) jobs=${2:?--jobs needs a value}; shift 2 ;;
    --jobs=*) jobs=${1#*=}; shift ;;
    --no-prereqs) install_prereqs=0; shift ;;
    -h|--help) sed -n '2,/^$/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) printf 'check-bsimcmg111: unknown option: %s (see --help)\n' "$1" >&2; exit 1 ;;
  esac
done
[ -n "$prefix" ] || { printf 'check-bsimcmg111: --prefix is required\n' >&2; exit 1; }

# shellcheck source=bootstrap.sh
. "$REPO/bootstrap.sh"
# shellcheck source=pdks/bsimcmg.sh
. "$REPO/pdks/bsimcmg.sh"
die() { printf 'check-bsimcmg111: %s\n' "$*" >&2; exit 1; }

prefix_paths "$prefix"
openvaf_available || die "OpenVAF-reloaded has no Linux arm64 build, so the BSIM-CMG 111 OSDI cannot be built here"
[ -z "$jobs" ] || JOBS=$jobs
PREREQS=$install_prereqs
NEED_OPENVAF=1

pass=0 fail=0
ok() { printf 'ok    %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL  %s\n' "$*"; fail=$((fail + 1)); }

# within NAME GOT EXPECTED [RELATIVE TOLERANCE]: GOT equals EXPECTED. The deck
# prints 6 significant digits, so the default tolerance is 1e-5.
within() {
  local name=$1 got=$2 want=$3 tol=${4:-1e-5}
  if awk -v a="$got" -v b="$want" -v t="$tol" \
       'BEGIN { if (a == "" || b == "") exit 1; d = a - b; if (d < 0) d = -d; exit !(d <= t * (b < 0 ? -b : b)) }'; then
    ok "$name = $got (expected $want)"
  else
    bad "$name = $got (expected $want)"
  fi
}

# below NAME SMALL BIG: |SMALL| is below |BIG|.
below() {
  if awk -v a="$2" -v b="$3" 'BEGIN { if (a == "" || b == "") exit 1; exit !((a < 0 ? -a : a) < (b < 0 ? -b : b)) }'; then
    ok "$1: |$2| < |$3|"
  else
    bad "$1: |$2| is not below |$3|"
  fi
}

# positive NAME VALUE: VALUE is above zero.
positive() {
  if awk -v a="$2" 'BEGIN { if (a == "") exit 1; exit !(a > 0) }'; then
    ok "$1: $2 > 0"
  else
    bad "$1: $2 is not above 0"
  fi
}

# value NAME: the value of "RESULT NAME value" in the deck log, or nothing
# when the line is missing.
value() {
  printf '%s\n' "$deck_log" | awk -v n="$1" '$1 == "RESULT" && $2 == n { print $3; exit }'
}

mkdir -p "$PREFIX" "$TOOLS" "$CACHE"
prereqs
build_ngspice
install_openvaf
build_bsimcmg
dir107="$TOOLS/bsimcmg107"
stamp107=$(cat "$dir107/.bootstrap-stamp")
hash107=$(sha256 "$BSIMCMG_OSDI")
build_bsimcmg111
dir="$TOOLS/bsimcmg111"
sums="$REPO/tools/bsimcmg111.sha256"
pinned=$(grep -c . "$sums")

# --- the artifact and its inputs ---------------------------------------------------
printf '\nBSIM-CMG %s OSDI: %s\n' "$BSIMCMG111_VERSION" "$BSIMCMG111_OSDI"
if [ -s "$BSIMCMG111_OSDI" ]; then ok ".osdi is in place"; else bad ".osdi is missing or empty"; fi
stamp=$(cat "$dir/.bootstrap-stamp")
compiler_stamp=$(cat "$TOOLS/openvaf-r-$OPENVAF_VERSION/.bootstrap-stamp")
case $stamp in
  incomplete) bad "stamp is still the placeholder: the build did not complete" ;;
  bsimcmg111\ *" $compiler_stamp "*) ok "model stamp includes the installed OpenVAF version and archive checksum" ;;
  *) bad "unexpected stamp: $stamp" ;;
esac
taken=0 identified=0
for f in "$dir"/src/*; do
  [ -e "$f" ] || continue
  taken=$((taken + 1))
  # Line 2 of every file of a BSIM-CMG release names the release.
  if sed -n 2p "$f" | grep -qF "BSIM-CMG $BSIMCMG111_VERSION released on"; then
    identified=$((identified + 1))
  fi
done
if [ "$taken" = "$pinned" ]; then
  ok "the $pinned pinned files, and no others, were taken from the release archive"
else
  bad "$taken files under src/, $pinned pinned"
fi
if [ "$identified" = "$pinned" ]; then
  ok "every source identifies itself as BSIM-CMG $BSIMCMG111_VERSION"
else
  bad "$identified of $pinned sources identify themselves as BSIM-CMG $BSIMCMG111_VERSION"
fi
if check_sums "$dir/src" "$sums"; then
  ok "sources are the released ones, byte for byte (tools/bsimcmg111.sha256)"
else
  bad "sources differ from tools/bsimcmg111.sha256"
fi

# --- load and operate --------------------------------------------------------------
work=$(mktemp -d "${TMPDIR:-/tmp}/check-bsimcmg111.XXXXXX")
trap 'rm -rf "$work"' EXIT
render "$REPO/ngspice/bsimcmg111/smoke.sp.in" "$work/smoke.sp" \
  "OSDI=$BSIMCMG111_OSDI" "NGSPICE=$NGSPICE"
printf '\nngspice %s, %s\n' "$NGSPICE_VERSION" "$work/smoke.sp"
if deck_log=$("$NGSPICE" -b -n "$work/smoke.sp" 2>&1); then
  ok "ngspice loads the .osdi, initialises the model and solves both operating points"
else
  printf '%s\n' "$deck_log"
  bad "ngspice exited with an error"
fi
if printf '%s\n' "$deck_log" | grep -qE '^[[:space:]]*(Error|Warning)'; then
  bad "error or warning in the ngspice log:"
  printf '%s\n' "$deck_log" | grep -E '^[[:space:]]*(Error|Warning)' | sed 's/^/        /'
else
  ok "no error or warning in the ngspice log"
fi
printf '%s\n' "$deck_log" | grep '^RESULT' | sed 's/^/      /'

# L and NFIN are instance parameters: three devices share one .model line and
# each keeps the value it was given.
l_ref=$(value l_ref_m); within "Nref l" "$l_ref" 20e-9
nfin_ref=$(value nfin_ref); within "Nref nfin" "$nfin_ref" 1
l_fin=$(value l_fin_m); within "Nfin l" "$l_fin" 20e-9
nfin_fin=$(value nfin_fin); within "Nfin nfin" "$nfin_fin" 2
l_len=$(value l_len_m); within "Nlen l" "$l_len" 40e-9
nfin_len=$(value nfin_len); within "Nlen nfin" "$nfin_len" 1

# Operating point at Vgs = Vds = 0.7 V. A positive drain current is the
# n-type card. The card sets no NFIN-dependence parameter, so the current is
# proportional to the fin count. A longer gate has less short-channel
# roll-off: a higher threshold and less current.
ids_ref=$(value ids_ref_A); ids_fin=$(value ids_fin_A); ids_len=$(value ids_len_A)
vth_ref=$(value vth_ref_V); vth_len=$(value vth_len_V); gm_ref=$(value gm_ref_S)
positive "Nref conducts, n-type under positive bias (A)" "$ids_ref"
positive "Nref transconductance (S)" "$gm_ref"
ratio=$(awk -v a="$ids_fin" -v b="$ids_ref" 'BEGIN { if (a == "" || b == "") print ""; else print a / b }')
within "Id(Nfin) / Id(Nref)" "$ratio" 2
below "l takes effect, Id (A)" "$ids_len" "$ids_ref"
below "l takes effect, Vth (V), 20 nm then 40 nm" "$vth_ref" "$vth_len"

# Gate at 0 V: the same three devices are off.
ids_ref_off=$(value ids_ref_off_A); ids_fin_off=$(value ids_fin_off_A); ids_len_off=$(value ids_len_off_A)
below "gate off, Id(Nref) (A)" "$ids_ref_off" "$ids_ref"
below "gate off, Id(Nfin) (A)" "$ids_fin_off" "$ids_fin"
below "gate off, Id(Nlen) (A)" "$ids_len_off" "$ids_len"

# --- a second build reuses the artifact; 107 stays alongside ------------------------
hash111=$(sha256 "$BSIMCMG111_OSDI")
printf '\n'
second=$(build_bsimcmg111)
printf '%s\n' "$second"
case $second in
  *"already built"*) ok "a second build_bsimcmg111 reuses the completed artifact" ;;
  *) bad "a second build_bsimcmg111 compiled again instead of reusing the artifact" ;;
esac
if [ "$(sha256 "$BSIMCMG111_OSDI")" = "$hash111" ]; then
  ok "the 111 .osdi is unchanged by the second call"
else
  bad "the 111 .osdi changed"
fi
if [ -s "$BSIMCMG_OSDI" ] && [ "$(sha256 "$BSIMCMG_OSDI")" = "$hash107" ] \
   && [ "$(cat "$dir107/.bootstrap-stamp")" = "$stamp107" ]; then
  ok "the 107 .osdi is still beside it, with its stamp and bytes unchanged"
else
  bad "the 107 .osdi or its stamp changed"
fi

printf '\n%d/%d checks passed\n' "$pass" "$((pass + fail))"
[ "$fail" = 0 ] || exit 1
