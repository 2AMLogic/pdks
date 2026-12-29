"""SKY130 BJT and capacitor measurements. See bjt_cap_reference for the
published windows, omitted rows and the terminal and bias conventions.
"""

import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bjt_cap_reference as ref
from common import ngspice, results


def mim_coefficients(cap_small, cap_large, offset):
    """Solve C = A*s^2 + P*4*s on two squares. C in fF, effective side s in um."""
    small, large = (side + offset for side in ref.MIM_SIDES)
    area = (cap_large / large - cap_small / small) / (large - small)
    perimeter = (cap_small / small - area * small) / 4
    return area, perimeter


def simulate(ng, work, lib, spice, corner, spiceinit):
    """One library load per corner. Isolated devices share a DC operating point
    and a single-frequency AC analysis. Return values in their reporting units.
    """
    deck = ["SKY130 BJTs and capacitors", f'.lib "{lib}" {corner}', f".temp {ref.TEMP}"]
    op, ac = [], []

    def measure(commands, key, expression):
        commands.extend([f"let measured = {expression}", f"echo RESULT {key} $&measured"])

    def capacitor(key, model, grounded_pins, bias=0, params=""):
        port = f"v_{key}"
        deck.extend([f"{port} {key} 0 dc {bias:g} ac 1",
                     f"x_{key} {key} {grounded_pins} sky130_fd_pr__{model} {params}"])
        # i(V) flows into the voltage source. Express Im(Yin)/omega in fF.
        measure(ac, key, f"-imag(i({port})) * 1e15 / (2 * pi * {ref.FREQ_HZ:g})")

    if corner in ref.ACTIVE_CORNERS:
        for i, (suffix, model, ie, _, _) in enumerate(ref.BJT):
            npn = model.startswith("npn")
            pol = 1 if npn else -1
            pins = f"c{i} b{i} e{i}" + (" 0" if npn else "")
            deck.extend([f"xq{i} {pins} sky130_fd_pr__{model}", f"ie{i} e{i} 0 {pol * ie:g}u",
                         f"vc{i} c{i} 0 0", f"vb{i} b{i} 0 0"])
            measure(op, "BF" + suffix, f"i(vc{i}) / i(vb{i})")
            measure(op, "VBE" + suffix, f"{-pol} * v(e{i})")
        for model in ref.VARACTORS:
            for state, bias in ref.VAR_BIASES:
                capacitor(f"{model}_{state}", model, "0 0", bias, "w=5 l=5 vm=1")

    if corner in ref.PASSIVE_CORNERS:
        for model, metal, _, _ in ref.MIM:
            # Use the same effective geometry as this layer's subcircuit.
            deck.append(f".csparam dw{metal} = {{(m{metal}_dw + tol_m{metal}) * 1e6}}")
            measure(ac, f"dw{metal}", f"const.dw{metal}")
            for side in ref.MIM_SIDES:
                capacitor(f"{model}_{side}", model, "0", params=f"w={side} l={side}")
        for row, suffix, shield, _ in ref.VPP:
            model = "cap_vpp_" + suffix
            if row in ref.VPP_INCLUDE:
                model_file = Path(spice) / f"sky130_fd_pr__{model}.model.spice"
                deck.append(f'.include "{model_file}"')
            capacitor(row, model, "0 0 0" if shield else "0 0", ref.VPP_BIAS.get(row, 0))

    control = [".control"]
    if op:
        control += ["op", *op]
    control += [f"ac lin 1 {ref.FREQ_HZ:g} {ref.FREQ_HZ:g}", *ac, "quit", ".endc", ".end"]
    path = Path(work) / f"bjt_cap_{corner}.sp"
    path.write_text("\n".join(deck + control) + "\n")
    values = results(ngspice(ng, str(path), cwd=work, spiceinit=spiceinit))
    if corner in ref.PASSIVE_CORNERS:
        for model, metal, area, perim in ref.MIM:
            small, large = (values[f"{model}_{side}"] for side in ref.MIM_SIDES)
            values[area], values[perim] = mim_coefficients(small, large, values[f"dw{metal}"])
    return values


def run(rep, data, lib, spice, ng, work, spiceinit):
    print(f"\nVertical BJTs and capacitors at {ref.TEMP} C, VCB = 0, C at {ref.FREQ_HZ:g} Hz"
          " (bjt_cap_reference.py)\n")

    def simulate_corner(corner):
        # ngspice reads .spiceinit from its working directory.
        directory = Path(work) / ("bjt_cap_" + corner)
        directory.mkdir(exist_ok=True)
        return simulate(ng, directory, lib, spice, corner, spiceinit)

    corners = ("tt", "ff", "ss", "ll", "hh")
    with ThreadPoolExecutor(max_workers=len(corners)) as pool:
        sims = dict(zip(corners, pool.map(simulate_corner, corners)))

    def row(name, model, unit, order, window=None, **conditions):
        low, _, high = order
        values = {corner: sims[corner][name] for corner in order}
        tt = values["tt"]
        record = dict(model="sky130_fd_pr__" + model, temperature_C=ref.TEMP, unit=unit, values=values, **conditions)
        data[name] = record
        if window is not None:
            nom, lsl, usl = window
            record.update(nominal=nom, lsl=lsl, usl=usl)
            deviation = None
            if name in ref.VPP_TT_CARD_COMPONENTS:
                finger, shield, body = ref.VPP_TT_CARD_COMPONENTS[name]
                card = finger + shield + body
                card_lo, card_hi = card - ref.VPP_TT_CARD_TOL_FF, card + ref.VPP_TT_CARD_TOL_FF
                rep.check(f"{name} at its TT card capacitance", "derived", tt, card_lo, card_hi, unit, 1,
                          f"(pinned card sum {card:g})")
                if usl < tt and card_lo <= tt <= card_hi:
                    deviation = (f"Pinned TT input C is {card:.2f} fF: the {finger:g} fF finger network also "
                                 f"drives {shield:g} fF to the shield and {body:.2f} fF to the body.")
            if deviation:
                rep.known(name, tt, lsl, usl, unit, 1, deviation)
            else:
                note = "(NOM TBD)" if nom is None else f"(NOM {nom:g})"
                rep.check(name, "published", tt, lsl, usl, unit, 1, note)
        ordered = 0 < values[low] < tt < values[high] < math.inf
        rep.check(f"{name} {low} < tt < {high}", "derived", float(ordered), 1, 1, "", 1,
                  f"({values[low]:.5g}, {tt:.5g}, {values[high]:.5g} {unit})")

    # npn_05v5__{s,t,f}.corner.spice and the PNP terms in corners/*/nonfet.spice
    # vary IS and BF. At fixed IE, fast gives higher gain and lower forward VBE.
    active = ref.ACTIVE_CORNERS
    passive = ref.PASSIVE_CORNERS
    for suffix, model, ie, bf, vbe in ref.BJT:
        row("BF" + suffix, model, "A/A", active, bf, ie_uA=ie, vcb_V=0)
        row("VBE" + suffix, model, "V", active[::-1], vbe, ie_uA=ie, vcb_V=0)

    for model, _, area, perim in ref.MIM:
        for name, unit, window in ((area, "fF/um^2", ref.MIM_AREA), (perim, "fF/um", ref.MIM_PERIM)):
            row(name, model, unit, passive, window, drawn_sides_um=ref.MIM_SIDES, frequency_Hz=ref.FREQ_HZ)

    for name, suffix, shield, window in ref.VPP:
        row(name, "cap_vpp_" + suffix, "fF/cell", passive, window, frequency_Hz=ref.FREQ_HZ,
            bias_V=ref.VPP_BIAS.get(name, 0), grounded=["c1", "b"] + ([shield] if shield else []))

    for model in ref.VARACTORS:
        for state, bias in ref.VAR_BIASES:
            row(f"{model}_{state}", model, "fF", active, frequency_Hz=ref.FREQ_HZ,
                bias_V=bias, w_um=5, l_um=5, vm=1)
        for corner in active:
            acc, inv = (sims[corner][f"{model}_{state}"] for state in ("acc", "inv"))
            rep.check(f"{model} C(acc) > C(inv) at {corner}", "derived", float(0 < inv < acc < math.inf),
                      1, 1, "", 1, f"({acc:g} vs {inv:g} fF)")

    print("\nE-test rows left out:")
    for reason in ref.LEFT_OUT:
        print("  - " + reason)
