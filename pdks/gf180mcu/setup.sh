# GF180MCU setup, sourced by bootstrap.sh (which provides the helpers).
# shellcheck shell=bash

# shellcheck source=pdks/gf180mcu/upstream.lock
. "$REPO/pdks/gf180mcu/upstream.lock"
GUARD_DIRS+=("$PREFIX/gf180mcu")

setup_gf180mcu() {
  local root="$PREFIX/gf180mcu" ng="$PREFIX/gf180mcu/ngspice"
  local id; id="gf180mcu $GF180_FDPR_COMMIT $(files_id "$REPO/pdks/gf180mcu/setup.sh" "$REPO/pdks/gf180mcu/files.sha256" "$REPO/ngspice/wire.inc" "$REPO/pdks/gf180mcu/interconnect.csv" "$REPO"/ngspice/gf180mcu/*.in)"
  if stamp_ok "$root" "$id"; then
    log "GF180MCU: already set up"
    return
  fi
  log "GF180MCU: fetching device models at $GF180_FDPR_COMMIT"
  claim_dir "$root"
  local f sum
  while read -r sum f; do
    fetch "$GF180_FDPR_RAW/$f" "$sum" "$root/gf180mcu_fd_pr/$f"
  done < "$REPO/pdks/gf180mcu/files.sha256"
  # No adaptations: the cards are ngspice-native BSIM4.
  mkdir -p "$ng"
  render "$REPO/ngspice/gf180mcu/example.sp.in" "$ng/example.sp" \
    "MODELS_DIR=$root/gf180mcu_fd_pr/models/ngspice" "NGSPICE=$NGSPICE"
  log "GF180MCU: installing interconnect table and wire include"
  interconnect_inc gf180mcu
  # The mismatch deck is parameterised by device, supply, polarity and
  # effective-area offsets (POL=+1 for NMOS, -1 for PMOS, Model Reference
  # Guide 9.4.1). The installed example is the 3.3 V nFET one; the sanity
  # checks render the same template for all six fets_mm devices.
  render "$REPO/ngspice/gf180mcu/mismatch.sp.in" "$ng/mismatch.sp" \
    "MODELS_DIR=$root/gf180mcu_fd_pr/models/ngspice" "NGSPICE=$NGSPICE" \
    DEV=nfet_03v3 POL=1 VLIN=0.1 VDD=3.3 VSTEP=0.01 \
    PAR_L=0.15 PAR_W=-0.1 \
    MM=1 W=10 L=1 PAR=1 N=100 SEED=1
  # The noise deck takes the device and polarity too (DEV, POL; its biases
  # are circuit volts, already multiplied by POL). The installed example is
  # the 3.3 V nFET one; the sanity checks render the same template for
  # pfet_03v3.
  render "$REPO/ngspice/gf180mcu/noise.sp.in" "$ng/noise.sp" \
    "MODELS_DIR=$root/gf180mcu_fd_pr/models/ngspice" "NGSPICE=$NGSPICE" \
    DEV=nfet_03v3 POL=1 W=10 L=5 VG=1.8 VD=1.65 VGLO=1.798 VGHI=1.802
  stamp "$root" "$id"
}
