# BSIM-CMG 107 Verilog-A -> .osdi, shared by the ASAP7 and ASAP5 setups
# (both PDKs' cards are BSIM-CMG 107). Sourced by them; helpers come from
# bootstrap.sh. Builds once into tools/bsimcmg107. build_bsimcmg111 does the
# same for BSIM-CMG 111, into tools/bsimcmg111.
# shellcheck shell=bash

build_bsimcmg() {
  local dir="$TOOLS/bsimcmg107"
  local id; id="bsimcmg $BSIMCMG_URL_BASE $(sha256 "$REPO/tools/bsimcmg107.sha256") $(sha256 "$REPO/ngspice/bsimcmg107/prepare.sh") openvaf-r $OPENVAF_VERSION target $OSDI_TARGET"
  BSIMCMG_OSDI="$dir/bsimcmg107.osdi"
  if stamp_ok "$dir" "$id" && [ -f "$BSIMCMG_OSDI" ]; then
    log "BSIM-CMG $BSIMCMG_VERSION OSDI: already built"
    return
  fi
  log "BSIM-CMG $BSIMCMG_VERSION: fetching, preparing and compiling to OSDI"
  claim_dir "$dir"
  mkdir -p "$dir/src"
  local f sum
  while read -r sum f; do
    fetch "$BSIMCMG_URL_BASE/$f" "$sum" "$dir/src/$f"
  done < "$REPO/tools/bsimcmg107.sha256"
  "$REPO/ngspice/bsimcmg107/prepare.sh" "$dir/src" "$dir/osdi-src"
  compile_va "$dir/osdi-src/bsimcmg.va" "$BSIMCMG_OSDI"
  stamp "$dir" "$id"
}

# BSIM-CMG 111.2.1 Verilog-A -> .osdi, for the setups whose cards are BSIM-CMG
# 111. Sets BSIMCMG111_OSDI. The release archive also carries the manuals,
# so only the files the model is built from are taken out of it, under
# code/, and each is verified against tools/bsimcmg111.sha256. They are
# compiled as released: this release tags its instance parameters itself, so
# there is no prepare step (ngspice/ADAPTATIONS.md). Sources, stamp and
# output are the 107 build's counterparts, and both can live in one prefix.
build_bsimcmg111() {
  local dir="$TOOLS/bsimcmg111"
  local compiler_pin="OPENVAF_SHA256_$PLAT"
  local id; id="bsimcmg111 $BSIMCMG111_URL $BSIMCMG111_SHA256 $(sha256 "$REPO/tools/bsimcmg111.sha256") openvaf-r $OPENVAF_VERSION ${!compiler_pin} target $OSDI_TARGET"
  BSIMCMG111_OSDI="$dir/bsimcmg111.osdi"
  if stamp_ok "$dir" "$id" && [ -f "$BSIMCMG111_OSDI" ]; then
    log "BSIM-CMG $BSIMCMG111_VERSION OSDI: already built"
    return
  fi
  log "BSIM-CMG $BSIMCMG111_VERSION: fetching and compiling to OSDI"
  claim_dir "$dir"
  mkdir -p "$dir/src"
  local tgz="$CACHE/bsimcmg-$BSIMCMG111_VERSION.tar.gz" members=() sum f
  fetch "$BSIMCMG111_URL" "$BSIMCMG111_SHA256" "$tgz"
  while read -r sum f; do members+=("code/$f"); done < "$REPO/tools/bsimcmg111.sha256"
  tar -xzf "$tgz" -C "$dir/src" --strip-components 1 "${members[@]}"
  check_sums "$dir/src" "$REPO/tools/bsimcmg111.sha256"
  compile_va "$dir/src/bsimcmg.va" "$BSIMCMG111_OSDI"
  stamp "$dir" "$id"
}

