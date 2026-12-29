"""SKY130 16 V, 20 V and ESD transistor checks: threshold voltage, drain
currents and on-resistance against SkyWater's tables. Sources, biases and
definitions: power_esd_reference.py. Called by checks.py
(sanity/run.py --pdk sky130).
"""

import os
from concurrent.futures import ThreadPoolExecutor

import power_esd_reference as ref
from common import ngspice, vt_max_gm
from reference import CORNER_TOL

# quantity: (gate on?, drain bias; None is the device's VSAT)
CURRENTS = {"idl": (True, ref.VDS_LIN), "id5": (True, ref.VDS_MID), "ids": (True, None),
            "idl0": (False, ref.VDS_LIN), "id50": (False, ref.VDS_MID), "ids0": (False, None)}
UNITS = {"vt": "V", "ron": "ohm"}


def bias(device, qty):
    """(|Vg|, |Vd|) at which a current or Ron row of `device` is read."""
    _, _, _, von, vsat = ref.DEVICES[device]
    on, vds = CURRENTS["id5" if qty == "ron" else qty]
    return (von if on else 0.0), (vsat if vds is None else vds)


def simulate(ng, work, lib, corner, spiceinit):
    """Every row's quantity under one library corner, all in ONE deck (the
    library load dominates). Devices sharing an on voltage follow one gate
    source through a polarity gain, with a separate sweep for each rail.
    Returns {(device, quantity): value in the table's unit}."""
    devices = list(ref.DEVICES)
    deck = ["* SKY130 16 V, 20 V and ESD transistors (sanity/sky130/power_esd.py)",
            '.lib "%s" %s' % (lib, corner), ".temp %g" % ref.TEMP]
    gates = {von: "vg%d" % i for i, von in enumerate(ref.VG_STOP)}
    for gate in gates.values():
        deck.append("%s x%s 0 0" % (gate, gate))
    for i, dev in enumerate(devices):
        model, params, pol, von, _ = ref.DEVICES[dev]
        deck += ["X{0} d{0} g{0} 0 0{1} sky130_fd_pr__{2} {3}".format(
                     i, " 0" if model in ref.FIVE_PIN else "", model, params),
                 "vd%d d%d 0 0" % (i, i), "eg%d g%d 0 x%s 0 %d" % (i, i, gates[von], pol)]
    currents = " ".join("i(vd%d)" % i for i in range(len(devices)))
    # Each on-state uses the device's own rail, so only the drain voltage
    # and the on/off state distinguish operating points.
    points = [bias(dev, qty) for _, dev, qty, *_ in ref.ROWS if qty != "vt"]
    biases = sorted({(vg != 0, vds) for vg, vds in points})
    control = ["set wr_singlescale"]

    def drains(vds):
        """Set every drain to `vds`, never above its VSAT."""
        for i, dev in enumerate(devices):
            _, _, pol, _, vsat = ref.DEVICES[dev]
            control.append("alter vd%d dc = %g" % (i, pol * min(vsat, vds)))

    for k, (on, vds) in enumerate(biases):
        drains(vds)
        for von, gate in gates.items():
            control.append("alter %s dc = %g" % (gate, von if on else 0))
        control += ["op", "wrdata pe_%s.op%d %s" % (corner, k, currents)]
    drains(ref.VDS_VT)
    for gate in gates.values():
        control.append("alter %s dc = 0" % gate)
    for von, gate in gates.items():
        control += ["dc %s 0 %g %g" % (gate, ref.VG_STOP[von], ref.VSTEP),
                    "wrdata pe_%s.%s %s" % (corner, gate, currents)]
    path = os.path.join(work, "pe_%s.sp" % corner)
    with open(path, "w") as f:
        f.write("\n".join(deck + [".control"] + control + [".endc", ".end", ""]))
    ngspice(ng, path, cwd=work, spiceinit=spiceinit)

    def table(name):
        """wrdata rows: the scale, then one current per device."""
        with open(os.path.join(work, "pe_%s.%s" % (corner, name))) as f:
            return [[float(x) for x in line.split()] for line in f if line.strip()]

    ops = {b: table("op%d" % k)[0][1:] for k, b in enumerate(biases)}
    sweeps = {von: table(gate) for von, gate in gates.items()}
    out = {}
    for _, dev, qty, *_ in ref.ROWS:
        i = devices.index(dev)
        _, _, pol, von, _ = ref.DEVICES[dev]
        # i(vd) flows into the voltage source, opposite to the device's Id.
        if qty == "vt":
            sweep = sweeps[von]
            v = vt_max_gm([row[0] for row in sweep], [-pol * row[i + 1] for row in sweep], ref.VDS_VT)
        else:
            vg, vds = bias(dev, qty)
            amps = -pol * ops[vg != 0, vds][i]
            v = (vds / amps if amps else float("inf")) if qty == "ron" else amps * 1e3
        out[dev, qty] = v
    return out


def window(device, qty, lo, hi):
    """The EDR window as an interval, in device terms: pFET values are
    magnitudes."""
    if ref.DEVICES[device][2] < 0:
        lo, hi = abs(lo), abs(hi)
    return min(lo, hi), max(lo, hi)


def corner_target(device, qty, model, corner):
    """(want, lo, hi) of a corner row from the table's model columns: a shift
    from TT for Vt, a ratio to TT for the rest."""
    sign = ref.DEVICES[device][2]
    if qty == "vt":
        want = sign * (model[corner] - model["tt"])
        return want, want - CORNER_TOL["vt"], want + CORNER_TOL["vt"]
    want = model[corner] / model["tt"]
    return want, want * (1 - CORNER_TOL["idsat"]), want * (1 + CORNER_TOL["idsat"])


def judge(rep, key, label, value, lo, hi, unit, note):
    if key in ref.KNOWN_DEVIATIONS:
        rep.known(label, value, lo, hi, unit, 1, ref.KNOWN_DEVIATIONS[key])
    else:
        rep.check(label, "published", value, lo, hi, unit, 1, note)


def explained(rep, sims, row, dev, qty, model, corner):
    """The counted check behind a known deviation: the miss is the one its
    reason describes (reference: SWAPPED_*, AT_EDR_LIMIT, AT_COLUMN)."""
    key, sim, tt = (row, corner), sims[corner][dev, qty], sims["tt"][dev, qty]
    if key in ref.AT_EDR_LIMIT:
        value, want, unit = sim, ref.AT_EDR_LIMIT[key], "V"
        lo, hi, what = want - CORNER_TOL["vt"], want + CORNER_TOL["vt"], "at the EDR limit"
    elif key in ref.AT_COLUMN:
        value, want, unit = sim, model[corner], UNITS.get(qty, "mA")
        lo, hi, what = want * (1 - CORNER_TOL["idsat"]), want * (1 + CORNER_TOL["idsat"]), "at the model column"
    else:
        other = {"fs": "sf", "sf": "fs"}[corner]
        _, lo, hi = corner_target(dev, qty, model, other)
        value = sim - tt if qty == "vt" else sim / tt
        unit, what = "V vs TT" if qty == "vt" else "x TT", "vs the %s column" % other.upper()
    rep.check("%s %s %s %s %s" % (row, dev, qty, corner, what), "derived", value, lo, hi, unit, 1)


def run(rep, data, lib, ng, work, spiceinit):
    print("\n16 V, 20 V and ESD transistors, %g C (sanity/sky130/power_esd_reference.py)\n" % ref.TEMP)

    def simulate_corner(corner):
        # ngspice reads .spiceinit from its working directory.
        directory = os.path.join(work, "pe_" + corner)
        os.mkdir(directory)
        return simulate(ng, directory, lib, corner, spiceinit)

    corners = ("tt",) + ref.CORNERS
    with ThreadPoolExecutor(max_workers=2) as pool:
        sims = dict(zip(corners, pool.map(simulate_corner, corners)))
    for row, dev, qty, edr, model in ref.ROWS:
        tt = sims["tt"][dev, qty]
        label = "%s %s %s" % (row, dev, qty)
        unit = UNITS.get(qty, "mA")
        data[label] = tt
        judge(rep, (row, "tt"), label, tt, *window(dev, qty, *edr), unit,
              "(TT column %.4g %s)" % (abs(model["tt"]) if ref.DEVICES[dev][2] < 0 else model["tt"], unit))
        if (row, "tt") in ref.KNOWN_DEVIATIONS:
            explained(rep, sims, row, dev, qty, model, "tt")
    for row, dev, qty, _, model in ref.ROWS:
        tt = sims["tt"][dev, qty]
        for corner in ref.CORNERS:
            label = "%s %s %s %s %s" % (row, dev, qty, corner, "Vt-TT" if qty == "vt" else "/TT")
            want, lo, hi = corner_target(dev, qty, model, corner)
            sim = sims[corner][dev, qty]
            v = sim - tt if qty == "vt" else sim / tt
            data[label] = v
            judge(rep, (row, corner), label, v, lo, hi, "V vs TT" if qty == "vt" else "x TT",
                  "(table %+.3f)" % want)
            if (row, corner) in ref.KNOWN_DEVIATIONS:
                explained(rep, sims, row, dev, qty, model, corner)

    print("\nTable rows not compared:")
    for line in ref.LEFT_OUT:
        print("  - " + line)
