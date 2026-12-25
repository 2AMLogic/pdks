#!/usr/bin/env bash
# Set up open PDKs for ngspice simulation on macOS or Linux.
#
#   ./bootstrap.sh --pdk NAME[,NAME...] [--prefix ~/pdks] [options]
#
# PDKs: gt2n, asap7, asap5, sky130, gf180mcu, ihp-sg13g2, ihp-sg13cmos5l,
# tr1um, or "all".
#
# Fetches every pinned source (tools/versions.lock, pdks/<pdk>/upstream.lock),
# verifies it by SHA-256 or git commit, builds ngspice and any Verilog-A
# models the PDK needs, applies the recorded adaptations
# (ngspice/ADAPTATIONS.md) and runs the sanity checks (sanity/<pdk>/).
# Safe to re-run: finished steps are skipped.
#
# Options:
#   --pdk LIST          PDKs to set up, comma-separated or repeated. Required.
#   --prefix DIR        Install root (default: ~/pdks).
#   --jobs N            Parallel build jobs (default: CPU count).
#   --no-prereqs        Don't try to install system packages.
#   --skip-sanity       Don't run the sanity checks at the end.
#   -h, --help          Show this help.
#
# On Linux arm64 only the PDKs that need no OpenVAF-reloaded run (there is no
# build of it for that platform); selecting any other stops the run before
# anything is fetched or created.
#
# Layout under the prefix:
#   tools/ngspice-<ver>/        ngspice, built with OSDI (tools/ngspice -> it)
#   tools/openvaf-r-<ver>/      OpenVAF-reloaded (only if a PDK needs OSDI)
#   <pdk>/                      pinned upstream files for that PDK
#   <pdk>/ngspice/              spiceinit, example.sp, and any adapted models
#   env.sh                      source this to put ngspice on PATH
#
# Every directory this script creates carries a .bootstrap-stamp file. It
# refuses to write into an existing directory without one, so it never
# overwrites an install made some other way.

set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ALL_PDKS="gt2n asap7 asap5 sky130 gf180mcu ihp-sg13g2 ihp-sg13cmos5l tr1um"
PDKS=""
PREFIX="$HOME/pdks"
JOBS=""
PREREQS=1
SANITY=1

usage() { sed -n '2,/^$/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; }
log() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf 'bootstrap: %s\n' "$*" >&2; exit 1; }

# Sourced rather than run (scripts/check-bsimcmg111.sh takes the helpers to
# build one tool): the arguments and the main block at the end are the
# one-command setup, so they are skipped and only what comes between them,
# the pins and the helpers, takes effect. Such a caller then selects its own
# prefix with prefix_paths.
sourced() { [ "${BASH_SOURCE[0]}" != "$0" ]; }

if ! sourced; then
  while [ $# -gt 0 ]; do
    case $1 in
      --pdk) PDKS="$PDKS ${2:?--pdk needs a value}"; shift 2 ;;
      --pdk=*) PDKS="$PDKS ${1#*=}"; shift ;;
      --prefix) PREFIX=${2:?--prefix needs a value}; shift 2 ;;
      --prefix=*) PREFIX=${1#*=}; shift ;;
      --jobs) JOBS=${2:?--jobs needs a value}; shift 2 ;;
      --no-prereqs) PREREQS=0; shift ;;
      --skip-sanity) SANITY=0; shift ;;
      -h|--help) usage; exit 0 ;;
      *) die "unknown option: $1 (see --help)" ;;
    esac
  done

  PDKS=$(echo "$PDKS" | tr ',' ' ')
  [ -n "${PDKS// /}" ] || die "--pdk is required (one or more of: $ALL_PDKS, or all)"
  case " $PDKS " in *" all "*) PDKS=$ALL_PDKS ;; esac
  for p in $PDKS; do
    case " $ALL_PDKS " in *" $p "*) ;; *) die "unsupported PDK: $p (supported: $ALL_PDKS)" ;; esac
  done
fi

# prefix_paths DIR: the install root as an absolute path, and the tool and
# download-cache directories under it.
prefix_paths() {
  case $1 in /*) PREFIX=$1 ;; *) PREFIX="$PWD/$1" ;; esac
  TOOLS="$PREFIX/tools"
  CACHE="$PREFIX/.cache"
}
prefix_paths "$PREFIX"

# shellcheck source=tools/versions.lock
. "$REPO/tools/versions.lock"

# --- platform -----------------------------------------------------------------

OS=$(uname -s)
ARCH=$(uname -m)
case "$OS/$ARCH" in
  Darwin/arm64) PLAT=macos_aarch64 ;;
  Darwin/x86_64) PLAT=macos_x86_64 ;;
  Linux/x86_64) PLAT=linux_x86_64 ;;
  Linux/aarch64) PLAT=linux_aarch64 ;;
  *) die "unsupported platform $OS/$ARCH (supported: macOS, Linux x86_64, and Linux arm64 for the PDKs that need no OpenVAF-reloaded)" ;;
esac
# OpenVAF-reloaded publishes no Linux arm64 build, so tools/versions.lock has
# no checksum for one.
openvaf_available() { [ "$PLAT" != linux_aarch64 ]; }
if [ -z "$JOBS" ]; then
  JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 2)
fi

# --- helpers used by pdks/<pdk>/setup.sh ----------------------------------------

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# check_sums DIR FILE: verify a "sha256  path" list relative to DIR
check_sums() {
  if command -v sha256sum >/dev/null 2>&1; then (cd "$1" && sha256sum -c --quiet "$2")
  else (cd "$1" && shasum -a 256 -c --quiet "$2"); fi
}

# A directory is ours if it has a stamp; its content is current if the stamp
# matches. Refuse to touch a directory that exists without a stamp.
stamp_ok() { [ -f "$1/.bootstrap-stamp" ] && [ "$(cat "$1/.bootstrap-stamp")" = "$2" ]; }
claim_dir() {
  if [ -e "$1" ] && [ ! -f "$1/.bootstrap-stamp" ]; then
    die "$1 exists and was not created by bootstrap.sh; move it aside or choose another --prefix"
  fi
  rm -rf "$1"
  mkdir -p "$1"
  # Mark it ours at once, so a run that fails part-way can be resumed; the
  # real stamp replaces this only when the step completes.
  printf 'incomplete' > "$1/.bootstrap-stamp"
}
stamp() { printf '%s' "$2" > "$1/.bootstrap-stamp"; }

# A stamp id that changes when any of the given repo files change
files_id() { cat "$@" | sha256 /dev/stdin; }

fetch() { # url sha256 dest
  if [ -f "$3" ] && [ "$(sha256 "$3")" = "$2" ]; then return; fi
  mkdir -p "$(dirname "$3")"
  curl -fsSL --retry 5 --retry-delay 2 --retry-all-errors -o "$3.part" "$1"
  local got; got=$(sha256 "$3.part")
  [ "$got" = "$2" ] || { rm -f "$3.part"; die "checksum mismatch for $1: got $got, expected $2"; }
  mv "$3.part" "$3"
}

# git_pinned URL COMMIT DIR [SPARSE_PATH...]: shallow-fetch exactly COMMIT
# into DIR, optionally checking out only the given paths, and verify HEAD.
git_pinned() {
  local url=$1 commit=$2 dir=$3; shift 3
  git init -q "$dir"
  git -C "$dir" remote add origin "$url"
  if [ $# -gt 0 ]; then
    git -C "$dir" sparse-checkout set --no-cone "$@"
    git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$commit"
  else
    git -C "$dir" fetch -q --depth 1 origin "$commit"
  fi
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
  [ "$(git -C "$dir" rev-parse HEAD)" = "$commit" ] || die "$dir is not at $commit"
}

# render SRC DST KEY=VALUE...: copy a template, replacing @KEY@ with VALUE.
# Every @KEY@ a template carries must be supplied by its call site. An
# unfilled one is a call-site bug, so it fails the run here instead of being
# copied into the installed deck literally and surfacing only at ngspice
# parse time -- the same contract sanity/common.py's render() enforces for
# the checks' own copies. Keys the template does not use are ignored, and an
# empty value (L_INST=) is a fill, not a miss.
render() {
  local src=$1 dst=$2; shift 2
  local args=() kv left
  for kv in "$@"; do args+=(-e "s|@${kv%%=*}@|${kv#*=}|g"); done
  sed "${args[@]}" "$src" > "$dst"
  # The || true is load-bearing: grep exits 1 when it matches nothing, and
  # under set -euo pipefail that status would propagate and kill the run on
  # the success path, silently, for every PDK.
  left=$(grep -oE '@[A-Z_0-9]+@' "$dst" | sort -u | tr '\n' ' ') || true
  [ -z "$left" ] || die "$dst: unfilled placeholders from $src: ${left% }"
}

# interconnect_inc PDK [norsheet]: install pdks/PDK/interconnect.csv and the
# shared ngspice/wire.inc into <prefix>/PDK/ngspice/, and generate
# interconnect.inc from the table. Geometry is .param <pdk>_<layer>_<w|s|t|p|h>
# in metres (the unit suffix comes from the CSV unit column: nm or um) and the
# sheet resistance <pdk>_<layer>_rsh in ohm/sq, with the pdk name's dashes as
# underscores. "norsheet" leaves the rsheet rows out. Gaps (no published
# value) are left out, so using one is an unknown-parameter error.
interconnect_inc() {
  local pdk=$1 ng="$PREFIX/$1/ngspice" rsh=1
  [ "${2:-}" = norsheet ] && rsh=0
  mkdir -p "$ng"
  cp "$REPO/pdks/$pdk/interconnect.csv" "$REPO/ngspice/wire.inc" "$ng/"
  awk -F, -v p="${pdk//-/_}" -v rsh="$rsh" 'NR > 1 && $5 != "gap" && ($2 in k) {
    if ($2 == "rsheet") { if (rsh) printf ".param %s_%s_rsh=%s\n", p, tolower($1), $3; next }
    if (!($4 in u)) { print "interconnect.csv: unknown unit " $4 " on " $1 " " $2 > "/dev/stderr"; exit 1 }
    printf ".param %s_%s_%s=%s%s\n", p, tolower($1), k[$2], $3, u[$4]
  }
  BEGIN { k["width_min"] = "w"; k["spacing_min"] = "s"; k["thickness"] = "t"; k["pitch"] = "p"; k["height"] = "h"; k["rsheet"] = "r"
    u["nm"] = "n"; u["um"] = "u"
    print "* Generated by bootstrap.sh from interconnect.csv (published / derived values only)." }' \
    "$ng/interconnect.csv" > "$ng/interconnect.inc"
}

# --- per-PDK modules ------------------------------------------------------------

# Each pdks/<pdk>/setup.sh defines setup_<pdk with - as _> and may set:
#   NEED_OPENVAF=1   the PDK compiles Verilog-A to OSDI
#   NEED_ZSTD=1      the PDK's pinned release is a .tar.zst
# and append to GUARD_DIRS the directories it will create.
NEED_OPENVAF=0
NEED_ZSTD=0
GUARD_DIRS=("$TOOLS/ngspice-$NGSPICE_VERSION")
for p in $PDKS; do
  # shellcheck source=/dev/null
  . "$REPO/pdks/$p/setup.sh"
done
[ "$NEED_OPENVAF" = 1 ] && GUARD_DIRS+=("$TOOLS/openvaf-r-$OPENVAF_VERSION")

# pdks_by_openvaf 0|1 PDK...: those of the PDKs whose setup.sh needs (1) or
# does not need (0) OpenVAF-reloaded, comma-separated. Each setup.sh is read in
# a subshell, so nothing it sets leaks into the run.
pdks_by_openvaf() {
  local want=$1 p out=""; shift
  for p in "$@"; do
    # shellcheck source=/dev/null
    if (NEED_OPENVAF=0; . "$REPO/pdks/$p/setup.sh"; [ "$NEED_OPENVAF" = "$want" ]); then out="$out, $p"; fi
  done
  printf '%s' "${out#, }"
}

# --- prerequisites ------------------------------------------------------------

prereqs() {
  log "Checking prerequisites"
  local missing=() c ldcache
  for c in curl git make tar python3 bison flex; do command -v "$c" >/dev/null 2>&1 || missing+=("$c"); done
  command -v cc >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1 || missing+=("cc")
  if [ "$NEED_ZSTD" = 1 ] && ! command -v zstd >/dev/null 2>&1; then missing+=("zstd"); fi
  if [ "$NEED_OPENVAF" = 1 ] && [ "$OS" = Linux ]; then
    # The cache is read whole and matched here, not piped to grep -q: grep -q
    # exits at the first match, and an ldconfig still writing then dies of
    # SIGPIPE, which pipefail reports as a failed pipeline, so an installed
    # library reads as missing, at random, on a host whose cache runs on past
    # the match (#176). The || true is for a host without ldconfig: an empty
    # cache is a miss, and under set -e the failed command would end the run.
    ldcache=$(ldconfig -p 2>/dev/null || true)
    case "$ldcache" in *libLLVM.so.18.1*|*libLLVM-18.so*) ;; *) missing+=("libLLVM-18") ;; esac
  fi
  [ ${#missing[@]} -eq 0 ] && return

  if [ "$OS" = Darwin ]; then
    if [ "${missing[*]}" = zstd ] && [ "$PREREQS" = 1 ] && command -v brew >/dev/null 2>&1; then
      log "Installing zstd with Homebrew"
      brew install zstd
      return
    fi
    die "missing: ${missing[*]}. Install the Xcode Command Line Tools (xcode-select --install; bison and flex ship with them), and zstd (brew install zstd) for sky130"
  fi
  local pkgs="build-essential bison flex curl git python3 zstd"
  [ "$NEED_OPENVAF" = 1 ] && pkgs="$pkgs libllvm18"
  if [ "$PREREQS" = 1 ] && command -v apt-get >/dev/null 2>&1; then
    local sudo=""
    [ "$(id -u)" = 0 ] || sudo="sudo"
    log "Installing system packages with apt-get (missing: ${missing[*]})"
    $sudo apt-get update -qq
    # shellcheck disable=SC2086
    $sudo apt-get install -y -qq $pkgs
    return
  fi
  die "missing: ${missing[*]}. On Debian/Ubuntu: apt-get install $pkgs"
}

# --- ngspice --------------------------------------------------------------------

build_ngspice() {
  local dir="$TOOLS/ngspice-$NGSPICE_VERSION" id="ngspice $NGSPICE_VERSION $NGSPICE_SHA256"
  if stamp_ok "$dir" "$id" && [ -x "$dir/bin/ngspice" ]; then
    log "ngspice $NGSPICE_VERSION: already built"
  else
    log "ngspice $NGSPICE_VERSION: fetching and building (a few minutes)"
    local tgz="$CACHE/ngspice-$NGSPICE_VERSION.tar.gz" build="$CACHE/build/ngspice-$NGSPICE_VERSION"
    fetch "$NGSPICE_URL" "$NGSPICE_SHA256" "$tgz"
    claim_dir "$dir"
    rm -rf "$build"; mkdir -p "$build"
    tar -xzf "$tgz" -C "$build" --strip-components 1
    # OSDI on, no X11/readline/OpenMP: a batch simulator with the fewest
    # host dependencies. OpenMP is off because Apple clang has no omp.h.
    (cd "$build" && ./configure --prefix="$dir" --enable-osdi --with-x=no \
        --with-readline=no --disable-openmp --disable-debug >"$build/configure.log" 2>&1 \
      || { tail -30 "$build/configure.log"; exit 1; })
    (cd "$build" && make -j"$JOBS" >"$build/make.log" 2>&1 || { tail -30 "$build/make.log"; exit 1; })
    (cd "$build" && make install >"$build/install.log" 2>&1)
    stamp "$dir" "$id"
    rm -rf "$build"
  fi
  ln -sfn "ngspice-$NGSPICE_VERSION" "$TOOLS/ngspice"
  NGSPICE="$TOOLS/ngspice/bin/ngspice"
}

# --- OpenVAF-reloaded -------------------------------------------------------------

install_openvaf() {
  local name="openvaf-r-$OPENVAF_VERSION-${PLAT/_/-}"
  local var="OPENVAF_SHA256_$PLAT"; local want=${!var}
  local dir="$TOOLS/openvaf-r-$OPENVAF_VERSION" id="openvaf-r $OPENVAF_VERSION $want"
  OPENVAF="$dir/bin/openvaf-r"
  if stamp_ok "$dir" "$id" && [ -x "$OPENVAF" ]; then
    log "OpenVAF-reloaded $OPENVAF_VERSION: already installed"
    return
  fi
  log "OpenVAF-reloaded $OPENVAF_VERSION: fetching ($PLAT)"
  local tgz="$CACHE/$name.tar.gz"
  fetch "$OPENVAF_URL_BASE/$name.tar.gz" "$want" "$tgz"
  claim_dir "$dir"
  tar -xzf "$tgz" -C "$dir" --strip-components 1
  if [ "$OS" = Darwin ]; then
    # The release binaries carry linker-only signatures that macOS kills on
    # launch (exit 137). An ad-hoc re-sign changes no code.
    codesign --force --sign - "$dir"/lib/*.dylib "$OPENVAF" >/dev/null 2>&1
  fi
  "$OPENVAF" --version >/dev/null || die "openvaf-r does not run on this host (on Linux it needs libLLVM 18)"
  stamp "$dir" "$id"
}

# CPU target for every .osdi. openvaf-r defaults to 'native', which bakes the
# build host's instructions (e.g. AVX-512) into the model; a cached or copied
# .osdi then dies with SIGILL ("illegal instruction" in ngspice) on an older
# CPU (#24, #27). 'generic' is the portable value openvaf-r documents for
# distributable output (--target_cpu, checked against v24.0.2mob). It is part
# of every OSDI stamp id so a native-built .osdi is rebuilt once.
OSDI_TARGET=generic

# compile_va VA OSDI [OPENVAF_ARGS...]: one Verilog-A file to one .osdi
compile_va() {
  local va=$1 out=$2; shift 2
  (cd "$(dirname "$va")" && "$OPENVAF" --target_cpu "$OSDI_TARGET" "$@" -o "$out" "$(basename "$va")" >"$out.log" 2>&1) \
    || { tail -30 "$out.log"; die "OpenVAF failed to compile $va"; }
  rm -f "$out.log"
}

write_env() {
  {
    echo "# Generated by bootstrap.sh. Source it:  . \"$PREFIX/env.sh\""
    echo "export PATH=\"$TOOLS/ngspice/bin:\$PATH\""
    echo "export PDK_ROOT=\"$PREFIX\""
    local p
    for p in "$PREFIX"/*/ngspice; do
      [ -d "$p" ] || continue
      p=${p%/ngspice}; p=${p##*/}
      echo "export $(echo "$p" | tr 'a-z-' 'A-Z_')_NGSPICE=\"$PREFIX/$p/ngspice\""
    done
  } > "$PREFIX/env.sh"
}

# --- main ----------------------------------------------------------------------------

if ! sourced; then
  # Refuse before anything is created or fetched. No subset is installed.
  if [ "$NEED_OPENVAF" = 1 ] && ! openvaf_available; then
    # shellcheck disable=SC2086
    die "OpenVAF-reloaded has no Linux arm64 build. Cannot run here: $(pdks_by_openvaf 1 $PDKS). PDKs that run on Linux arm64: $(pdks_by_openvaf 0 $ALL_PDKS)."
  fi
  for d in "${GUARD_DIRS[@]}"; do
    if [ -e "$d" ] && [ ! -f "$d/.bootstrap-stamp" ]; then
      die "$d exists and was not created by bootstrap.sh; move it aside or choose another --prefix"
    fi
  done
  mkdir -p "$PREFIX" "$TOOLS" "$CACHE"
  prereqs
  build_ngspice
  [ "$NEED_OPENVAF" = 1 ] && install_openvaf
  for p in $PDKS; do
    "setup_${p//-/_}"
  done
  write_env

  status=0
  for p in $PDKS; do
    log "$p: smoke test ($PREFIX/$p/ngspice/example.sp)"
    # A PDK that needs ngspice settings ships them as ngspice/.spiceinit,
    # which ngspice reads from the run directory in place of ~/.spiceinit.
    # Without one, -n keeps the user's ~/.spiceinit out of the test.
    nflag=-n; [ -f "$PREFIX/$p/ngspice/.spiceinit" ] && nflag=""
    # shellcheck disable=SC2086
    # Keep the full output: on failure it is the only diagnostic there is.
    out=$(cd "$PREFIX/$p/ngspice" && "$NGSPICE" -b $nflag example.sp 2>&1) || true
    if ! printf '%s\n' "$out" | grep '^RESULT'; then
      printf '%s\n' "$out" >&2
      die "$p: example deck failed"
    fi
    if [ "$SANITY" = 1 ]; then
      log "$p: sanity checks (sanity/$p/)"
      python3 "$REPO/sanity/run.py" --pdk "$p" --prefix "$PREFIX" \
        --json "$PREFIX/$p/sanity-results.json" || status=1
    fi
  done

  [ "$status" = 0 ] || die "sanity checks failed (see above)"
  log "Done. Source $PREFIX/env.sh, then see $PREFIX/<pdk>/ngspice/example.sp"
fi
