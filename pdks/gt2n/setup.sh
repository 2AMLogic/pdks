# GT2N setup, sourced by bootstrap.sh (which provides the helpers).
# shellcheck shell=bash

# shellcheck source=pdks/gt2n/upstream.lock
. "$REPO/pdks/gt2n/upstream.lock"
# shellcheck disable=SC2034  # read by bootstrap.sh
NEED_OPENVAF=1
GUARD_DIRS+=("$TOOLS/bsimcmg111" "$PREFIX/gt2n")
# shellcheck source=pdks/bsimcmg.sh
. "$REPO/pdks/bsimcmg.sh"

setup_gt2n() {
  build_bsimcmg111
  local root="$PREFIX/gt2n" pdk="$PREFIX/gt2n/GT2N" ng="$PREFIX/gt2n/ngspice"
  local id; id="gt2n $GT2N_COMMIT $(files_id "$REPO/pdks/gt2n/setup.sh" "$REPO/pdks/gt2n/models.sha256" "$REPO/ngspice/gt2n/adapt-models.sh" "$REPO/ngspice/gt2n/adapted.sha256" "$REPO"/ngspice/gt2n/*.in "$REPO/ngspice/wire.inc" "$REPO/pdks/gt2n/interconnect.csv")"
  if stamp_ok "$root" "$id"; then
    log "GT2N: already set up"
    return
  fi
  log "GT2N: fetching $GT2N_COMMIT (TT transistor cards)"
  claim_dir "$root"
  git_pinned "$GT2N_URL" "$GT2N_COMMIT" "$pdk" /LICENSE "/$GT2N_CARDS/"
  check_sums "$pdk" "$REPO/pdks/gt2n/models.sha256"

  log "GT2N: adapting TT transistor cards for ngspice"
  "$REPO/ngspice/gt2n/adapt-models.sh" "$pdk/$GT2N_CARDS" "$ng/models"
  local t
  for t in gt2n.lib spiceinit example.sp; do
    render "$REPO/ngspice/gt2n/$t.in" "$ng/$t" \
      "MODELS_DIR=$ng/models" "OSDI=$BSIMCMG111_OSDI" "NGSPICE=$NGSPICE"
  done
  mv "$ng/gt2n.lib" "$ng/models/gt2n.lib"
  log "GT2N: installing interconnect table and wire include"
  interconnect_inc gt2n
  stamp "$root" "$id"
}
