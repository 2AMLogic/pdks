# IHP SG13G2 setup, sourced by bootstrap.sh (which provides the helpers).
# shellcheck shell=bash

# shellcheck source=pdks/ihp-sg13g2/upstream.lock
. "$REPO/pdks/ihp-sg13g2/upstream.lock"
# shellcheck source=pdks/ihp-common.sh
. "$REPO/pdks/ihp-common.sh"
# shellcheck disable=SC2034  # read by bootstrap.sh
NEED_OPENVAF=1
GUARD_DIRS+=("$PREFIX/ihp-sg13g2")

setup_ihp_sg13g2() {
  local root="$PREFIX/ihp-sg13g2" src="$PREFIX/ihp-sg13g2/IHP-Open-PDK"
  local id; id="ihp-sg13g2 $IHP_SG13G2_COMMIT openvaf-r $OPENVAF_VERSION target $OSDI_TARGET $(files_id "$REPO/pdks/ihp-sg13g2/setup.sh" "$REPO/pdks/ihp-common.sh" "$REPO/pdks/ihp-sg13g2/meas.sha256" "$REPO/pdks/ihp-sg13g2/interconnect.csv" "$REPO"/ngspice/ihp/*.in "$REPO/ngspice/wire.inc")"
  if stamp_ok "$root" "$id"; then
    log "IHP SG13G2: already set up"
    return
  fi
  log "IHP SG13G2: fetching IHP-Open-PDK $IHP_SG13G2_COMMIT (ngspice models and Verilog-A only)"
  claim_dir "$root"
  git_pinned "$IHP_SG13G2_URL" "$IHP_SG13G2_COMMIT" "$src" \
    /LICENSE /ihp-sg13g2/libs.tech/ngspice/ /ihp-sg13g2/libs.tech/verilog-a/
  # The OSDI set of the PDK's own .spiceinit and openvaf-compile-va.sh. The
  # first four are in every release; cap_cmomi and cap_cmomf, the MoM
  # capacitors, are in IHP-Open-PDK from v.0.4.0 (cap_typ_mismatch of
  # cornerCAP.lib includes their wrappers) and are built and loaded only when
  # the pinned tree has their Verilog-A.
  local va="$src/ihp-sg13g2/libs.tech/verilog-a" f sum
  set -- psp103 psp103_nqs r3_cmc mosvar
  for f in cap_cmomi cap_cmomf; do
    if [ -f "$va/$f/$f.va" ]; then set -- "$@" "$f"; fi
  done
  log "IHP SG13G2: compiling $* to OSDI"
  ihp_osdi "$va" "$root/ngspice/osdi" "$@"
  ihp_glue ihp-sg13g2 "$src/ihp-sg13g2/libs.tech/ngspice/models" "$root/ngspice/osdi" "$@"
  log "IHP SG13G2: fetching measured MOS data (four temperatures)"
  while read -r sum f; do
    fetch "$IHP_SG13G2_RAW/$f" "$sum" "$src/$f"
  done < "$REPO/pdks/ihp-sg13g2/meas.sha256"
  log "IHP SG13G2: installing interconnect table and wire include"
  interconnect_inc ihp-sg13g2
  stamp "$root" "$id"
}
