#!/usr/bin/env python3
"""Compare two installs of one PDK pin, sweep by sweep, as re-pin evidence.

    sanity/pdkdiff.py [--pdk KIT] [--corners] --baseline PREFIX --candidate PREFIX --ngspice BIN

A re-pin PR shows that the sanity checks still pass inside their windows,
and a real model change can stay inside them. This command answers the
stricter question: do the devices give the same numbers at two pins? It runs
the Id-Vg sweeps vg_lin and vg_sat of a kit's compared FETs on both installs,
at the typical corner and, with --corners, at the slow and fast corners too,
with the bias conditions the kit's own sanity checks use, and one ngspice
binary for every run. Each sweep is exported with numdgt = 17, which writes
every digit of the double, and compared sample by sample with no tolerance.

    --pdk gf180mcu (the default)  nfet_03v3 and pfet_03v3 at W/L = 10/0.28 um,
        25 C, Vgs 0 to 3.3 V in 5 mV steps, vg_lin at Vds = 0.05 V
        (sanity/gf180mcu/reference.py); corners typical, ss, ff.
    --pdk sky130  nfet_01v8 and pfet_01v8 at 7/0.15 um, 27 C, 1.8 V, 5 mV
        steps, current i(vs), under the install's spiceinit
        (sanity/sky130/reference.py, checks.py); corners tt, ss, ff.
    --pdk ihp-sg13g2, ihp-sg13cmos5l  sg13_lv_nmos and sg13_lv_pmos at 10/0.13
        um (1.2 V, vg_lin at Vds = 0.05 V) and sg13_hv_nmos at 10/0.45 and
        sg13_hv_pmos at 10/0.40 um (3.3 V, Vds = 0.1 V), 27 C, 2 mV steps,
        under the install's spiceinit, whose OSDI loads are pointed at that
        install's own compiled models (sanity/ihp_spec.py); corners mos_tt,
        mos_ss, mos_ff.
    --pdk asap7  the 8 FETs of sanity/asap7/reference.py at l = 20 nm, nfin = 1,
        25 C, 0.7 V, 5 mV steps, current i(vs); 7nm_TT.pm, and with --corners
        7nm_SS.pm and 7nm_FF.pm.
    --pdk asap5  the 8 FETs of sanity/asap5/reference.py at nfin = 2 and the
        cards' length, 25 C, 0.7 V, 5 mV steps; asap5.lib section tt, and with
        --corners ss and ff (the mixed sf and fs are not compared).
    --pdk gt2n  all 20 FETs (two widths, five flavours, both polarities) at the
        cards' l = 14 nm and nfin = 3, 25 C, 0.7 V, 5 mV steps; gt2n.lib
        section tt only, so --corners is refused.
    --pdk tr1um  NMOS and PMOS at W/L = 30/1 um, 25 C, 5 V, 10 mV steps; typical
        only (ip62_models), so --corners is refused.

vg_lin is at |Vds| = 0.05 V except where a kit says otherwise above, vg_sat at
VDD; biases are negative for a pFET.

The ASAP and GT2N models are read from <prefix>/<kit>/ngspice/models, and each
side loads its own <prefix>/tools/bsimcmg107 (ASAP) or bsimcmg111 (GT2N) .osdi.
The installed asap5.lib and gt2n.lib name their cards by absolute path; each
.include of the compared section is read from the card of that name in the
side's own models directory, so a copied prefix does not read the original.
An ASAP, GT2N or TR-1um input that links out of its side's prefix is refused.
For TR-1um, the comparison resolves includes starting at ip62_models and
supplies the same model files to the report and the simulation.

Exit status, as diff's: 0 when every sweep is identical, 1 when one moved
(the report is still complete and gives the size of the move), 2 when a
comparison could not be made -- a missing model file or OSDI, a failed
simulation, a missing, incomplete, malformed or non-finite trace, or an
invalid or different bias grid -- and nothing is then called equal.

The report records each install's path, its bootstrap stamp (the
gf180mcu_fd_pr or IHP-Open-PDK commit, the OpenVAF-reloaded version; the
SKY130 stamp holds the tarball SHA-256s, and the open_pdks and sky130_fd_pr
commits are read from the prefix's sky130A/.config/nodeinfo.json), the SHA-256
of the model files the decks read (selectors and included files too; the ASAP,
GT2N and TR-1um stamps hold the upstream commit and setup digest) and, for the
IHP, ASAP and GT2N kits, of each compiled .osdi, since the compiler can change
the result. A differing .osdi hash is shown and does not by itself give exit
1; the sweeps decide. The GF180MCU models were named *.ngspice upstream before
the library renamed them *.spice, and both layouts are read. The decks and
traces go to a scratch directory. A result holds for the host it ran on.

Python 3.8+, stdlib only.
"""

import argparse
import codecs
import hashlib
import importlib.util
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import include_path, mos_deck, ngspice  # noqa: E402

SWEEPS = ("vg_lin", "vg_sat")
VSTEP = 0.005
NUMDGT = 17
FILE_ARGUMENT = r"""(?:"([^"\n]+)"|'([^'\n]+)'|([^\s"']+))"""

# A compared FET in device terms (positive = on for either polarity; pol = -1
# for a pFET): the deck's instance line, supply, linear-region and Ioff drain
# biases, temperature, gate step and gate start of its sanity checks, the
# current the deck reads, and for the IHP kits the corner library it is
# simulated under (section).
Device = namedtuple("Device", "name pol w l vdd vlin voff temp vstep imeas instance vgstart section")


class Invalid(Exception):
    """A comparison that cannot produce an equality result."""


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(name, *parts):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, *parts))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_text(path, side, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeError) as e:
        raise Invalid("%s: cannot read %s %s (%s)" % (side, what, path, e)) from None


def stamp(prefix, side, pdk, count, what):
    """The bootstrap stamp of <prefix>/<pdk> as a field list. A stamp that
    does not start with the pdk name, or has fewer than `count` fields (the
    ones the report reads; `what` names them), is Invalid."""
    path = os.path.join(prefix, pdk, ".bootstrap-stamp")
    found = read_text(path, side, "bootstrap stamp").split()
    if len(found) < count or found[0] != pdk:
        raise Invalid("%s: %s does not record %s (bootstrap.sh writes it when the install completes)" % (side, path, what))
    return found


def hashed(files, side, pdk):
    """[(label, SHA-256)] of a kit's model files, every one of which must exist."""
    missing = [path for _, path in files if not os.path.isfile(path)]
    if missing:
        raise Invalid("%s: no %s model file(s) %s (install with bootstrap.sh --pdk %s --prefix ...)"
                      % (side, pdk, ", ".join(missing), pdk))
    return [(label, file_sha256(path)) for label, path in files]


def simple_conditions(devices, typical, current=""):
    """The report's condition lines for a kit whose devices share one geometry,
    supply and drain bias."""
    d = devices[0]
    return ["Conditions: %s corner, %d C; source and bulk at 0 V; Vgs swept from %g to %g V in %g mV steps"
            % (typical, d.temp, d.vgstart, d.vdd, d.vstep * 1e3),
            "  vg_lin at Vds = %g V, vg_sat at Vds = %g V; %s at W/L = %g/%g um, biases negative for the pFET%s"
            % (d.vlin, d.vdd, " and ".join(d.name for d in devices), d.w, d.l, current)]


# --- GF180MCU -------------------------------------------------------------------

GF_DEVICES = ("nfet_03v3", "pfet_03v3")
GF_MODEL_FILES = ("design", "sm141064")
GF_LAYOUTS = (".spice", ".ngspice")


def gf180mcu():
    ref = load("gf180mcu_reference", "gf180mcu", "reference.py")
    devices = []
    for dev in GF_DEVICES:
        p = ref.DEVICES[dev]
        devices.append(Device(dev, -1 if dev.startswith("p") else 1, p["w"], p["l"], p["vdd"], p["vlin"], p["voff"],
                              ref.TEMP, VSTEP, "i(vd)", "M1 d g s 0 %s w=%gu l=%gu" % (dev, p["w"], p["l"]),
                              -0.5 if p["vth0"] < 0 else 0.0, None))

    def library(prefix, side, corners):
        """The GF180MCU models of one bootstrap prefix: the gf180mcu_fd_pr commit
        its bootstrap stamp records, the layout (file extension) and the two files
        the decks load, with their SHA-256. A prefix without exactly one layout,
        or without a complete stamp, is Invalid."""
        root = os.path.join(prefix, "gf180mcu")
        models = os.path.join(root, "gf180mcu_fd_pr", "models", "ngspice")
        found = [ext for ext in GF_LAYOUTS if all(os.path.isfile(os.path.join(models, n + ext)) for n in GF_MODEL_FILES)]
        if not found:
            raise Invalid("%s: no GF180MCU models under %s (expected design and sm141064 as .spice or .ngspice; "
                          "install with bootstrap.sh --pdk gf180mcu --prefix ...)" % (side, models))
        if len(found) > 1:
            raise Invalid("%s: both the .spice and the .ngspice models are under %s; refusing to choose" % (side, models))
        fields = stamp(prefix, side, "gf180mcu", 3, "the gf180mcu_fd_pr commit")
        files = hashed([(n + found[0], os.path.join(models, n + found[0])) for n in GF_MODEL_FILES], side, "gf180mcu")
        design, cards = (include_path(os.path.join(models, n + found[0])) for n in GF_MODEL_FILES)
        return dict(prefix=prefix, files=files, osdi=[], spiceinit=None,
                    revision=["gf180mcu_fd_pr %s, models/ngspice/*%s" % (fields[1], found[0])],
                    header=lambda dev, corner: ".include %s\n.lib %s %s" % (design, cards, corner))

    return dict(title="GF180MCU", typical="typical", corners=("ss", "ff"), devices=devices, library=library,
                conditions=lambda devices: simple_conditions(devices, "typical"))


# --- SPICE library inputs -------------------------------------------------------

# Model bytes use the filesystem encoding for paths. Selectors are UTF-8 text.
SPICE_FILE_BOM = re.escape(os.fsdecode(codecs.BOM_UTF8))

# ngspice expands .inc* on the physical line, before joining continuations.
# A .lib section can put its second operand on a later + line.
SPICE_DIRECTIVE = re.compile(
    rf"^[ \t]*(?:\ufeff|{SPICE_FILE_BOM})?\.(?:"
    r"(?P<include>inc[^ \t\r\n]*)(?P<line>[^\r\n]*)|"
    r"(?P<section>lib|endl)(?=[ \t\r\n]|$)(?P<body>[^\r\n]*"
    r"(?:\r?\n(?:[ \t]*(?:[*#][^\r\n]*)?\r?\n)*[ \t]*\+[^\r\n]*)*))",
    re.I | re.M)
SPICE_CONTINUATION = re.compile(r"^[ \t]*\+([^\r\n]*)", re.M)
SPICE_COMMENT = re.compile(r'''("[^"\n]*"|'[^'\n]*')|(?:;|//|(?<=[ \t])\$).*''')
SPICE_ARGUMENT = re.compile(r"[ \t]*" + FILE_ARGUMENT)


def include_parts(match, side, path):
    """Read an ordinary include's filename and keep the rest of its line verbatim."""
    command = (match["include"] or match["section"]).lower()
    if command not in ("include", "inc"):
        raise Invalid("%s: cannot follow .%s directive in %s" % (side, command, path))
    line = match["line"]
    token = SPICE_ARGUMENT.match(SPICE_COMMENT.sub(lambda m: m[1] or "", line))
    if not token:
        raise Invalid("%s: missing or invalid filename for .%s in %s" % (side, command, path))
    return next(value for value in token.groups() if value is not None), line[token.end():]


def section_directive(match):
    """Read .lib file and section operands, keeping quoted paths intact."""
    command = match["section"].lower()
    if command == "endl":
        return command, ()
    body = match["body"]
    lines = [body.partition("\n")[0]] + SPICE_CONTINUATION.findall(body)
    rest = " ".join(SPICE_COMMENT.sub(lambda m: m[1] or "", line) for line in lines).lstrip()
    args = []
    for _ in range(2):
        if not rest:
            break
        token = SPICE_ARGUMENT.match(rest)
        if token is None:
            return command, []
        args.append(next(value for value in token.groups() if value is not None))
        rest = rest[token.end():].lstrip()
    return command, args


def spice_directives(text, side, path):
    for match in SPICE_DIRECTIVE.finditer(text):
        if match["include"]:
            filename, _ = include_parts(match, side, path)
            yield "include", (filename,)
        else:
            yield section_directive(match)


def resolve_include(filename, parent, source_dirs):
    """Look in previously opened directories in first-opened order, then
    beside the including file."""
    filename = os.path.expanduser(filename)
    if os.path.isabs(filename):
        return filename
    for root in source_dirs:
        path = os.path.join(root, filename)
        if os.path.exists(path):
            return path
    return os.path.join(os.path.dirname(parent), filename)


def corner_model_hashes(libraries, corners, side, pdk, model_label):
    """Hash the inputs to each selected library section, including nested .lib calls."""
    files = {}
    parsed = {}

    def read(path):
        key = os.path.realpath(path)
        if key not in parsed:
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError as e:
                raise Invalid("%s: cannot read %s model file %s (%s)" % (side, pdk, key, e)) from None
            # Include operands are filesystem paths. Comments need not be UTF-8.
            parsed[key] = hashlib.sha256(data).hexdigest(), list(spice_directives(os.fsdecode(data), side, path))
        return parsed[key]

    def record(paths):
        for path in paths:
            name = model_label(path)
            if name is not None:
                files[name, read(path)[0]] = None

    def expand_includes(path, source_dirs, parents=()):
        normalized = os.path.normpath(path)
        if any(normalized == os.path.normpath(parent) for parent in parents):
            raise Invalid("%s: circular .include of %s" % (side, path))
        parents = parents + (path,)
        yield "file", (), parents
        if os.path.isfile(path):
            # ngspice adds directories to sourcepath as it opens files. It
            # inlines .include before selecting and expanding .lib sections.
            source_dirs[os.path.dirname(path)] = None
            for command, args in read(path)[1]:
                if command == "include":
                    included = resolve_include(args[0], path, source_dirs)
                    yield from expand_includes(included, source_dirs, parents)
                else:
                    yield command, args, parents

    def visit(path, section, source_dirs, loaded, selecting=()):
        # Unlike .include, .lib uses the symlink target's directory as its local fallback.
        path = os.path.realpath(path)
        key = (path, section)
        if key in selecting:
            raise Invalid("%s: circular .lib reference to %s section %s" % (side, path, section))
        record((path,))
        if path not in loaded:
            loaded[path] = list(expand_includes(path, source_dirs))
        active = False
        for command, args, inputs in loaded[path]:
            if active:
                if command == "endl":
                    return
                record(inputs)
                if command == "lib":
                    if len(args) < 2:
                        raise Invalid("%s: cannot resolve .lib directive inside %s section of %s" % (side, section, path))
                    filename, subsection = args[:2]
                    visit(resolve_include(filename, path, source_dirs), subsection.lower(), source_dirs, loaded, selecting + (key,))
            elif command == "lib" and len(args) == 1 and args[0].lower() == section:
                record(inputs)
                active = True
        raise Invalid("%s: %s has no complete %s section" % (side, path, section))

    for lib in dict.fromkeys(libraries):
        for corner in corners:
            visit(lib, corner, {}, {})
    return list(files)


# --- SKY130 ---------------------------------------------------------------------

SKY_NGSPICE = os.path.join("sky130", "sky130A", "libs.tech", "ngspice")
SKY_CARDS = os.path.join("sky130", "sky130A", "libs.ref", "sky130_fd_pr", "spice")


def sky130_model_hashes(prefix, lib, side, corners, devices):
    models = os.path.realpath(os.path.dirname(lib))
    cards = os.path.realpath(os.path.join(prefix, SKY_CARDS))
    device_prefixes = tuple("sky130_fd_pr__%s__" % d.name for d in devices)

    def model_label(path):
        # Selectors mix shared settings (e.g. all.spice sets the geometry
        # scale) with device-specific cards for the entire process.
        path = os.path.normpath(path)
        name = os.path.basename(path)
        if name.startswith("sky130_fd_pr__") and not name.startswith(device_prefixes):
            return None
        root = cards if path.startswith(cards + os.sep) else models
        return os.path.relpath(path, root)

    return corner_model_hashes([lib], corners, side, "sky130", model_label)


def sky130():
    ref = load("sky130_reference", "sky130", "reference.py")
    # The 7/0.15 um rows of the binned TT table (IDSNS15, IDSPS15S): the
    # geometry the corner table sweeps too, at the checks' 0.05 V and 5 mV.
    devices = [Device(r[1], -1 if r[1].startswith("p") else 1, r[2], r[3], ref.VDD, 0.05, ref.VDD, ref.TEMP, 0.005, "i(vs)",
                      "X1 d g s 0 sky130_fd_pr__%s w=%g l=%g" % (r[1], r[2], r[3]), 0.0, None)
               for r in ref.ROWS if r[0] in ("IDSNS15", "IDSPS15S")]

    def library(prefix, side, corners):
        """The SKY130 models of one bootstrap prefix: the tarball SHA-256s its
        stamp records, the open_pdks and sky130_fd_pr commits of the build
        (sky130A/.config/nodeinfo.json; the stamp holds no commit), the
        binned library, its compared corner selectors, shared settings and
        the two devices' model files, with their SHA-256, and the install's
        spiceinit. A missing file or stamp without the tarball SHA-256s is
        Invalid."""
        fields = stamp(prefix, side, "sky130", 3, "the common.tar.zst and sky130_fd_pr.tar.zst SHA-256s")
        # nodeinfo.json: the build's open_pdks commit under "commit" and the
        # primitive library's under "reference" (also "primitive").
        info = {}
        try:
            with open(os.path.join(prefix, "sky130", "sky130A", ".config", "nodeinfo.json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, UnicodeError, ValueError):
            pass
        if not isinstance(info, dict):
            info = {}
        commits = [info[k] for k in ("commit", "reference") if isinstance(info.get(k), dict)]
        open_pdks = next((c["open_pdks"] for c in commits if isinstance(c.get("open_pdks"), str)), "not recorded")
        fd_pr = next((c["sky130_fd_pr"] for c in commits if isinstance(c.get("sky130_fd_pr"), str)), "not recorded")
        lib = os.path.join(prefix, SKY_NGSPICE, "sky130.lib.spice")
        return dict(prefix=prefix, files=sky130_model_hashes(prefix, lib, side, corners, devices), osdi=[],
                    spiceinit=read_text(os.path.join(prefix, "sky130", "ngspice", "spiceinit"), side,
                                        "sky130 ngspice/spiceinit"),
                    revision=["open_pdks %s, sky130_fd_pr %s (sky130A/.config/nodeinfo.json)" % (open_pdks, fd_pr),
                              "stamp: common.tar.zst %s, sky130_fd_pr.tar.zst %s" % (fields[1], fields[2])],
                    header=lambda dev, corner: '.lib "%s" %s' % (lib, corner))

    return dict(title="SKY130", typical="tt", corners=("ss", "ff"), devices=devices, library=library,
                conditions=lambda devices: simple_conditions(devices, "tt", "; current read as i(vs)"))


# --- IHP SG13G2 and SG13CMOS5L --------------------------------------------------

# sanity/ihp_spec.py: the Idsat rows whose 10 um test structure the corners are checked at too.
IHP_ROWS = (("lv", "IDSN013"), ("lv", "IDSP013"), ("hv", "IDSNHV045"), ("hv", "IDSPHV04"))

# Match the command even if its argument is missing or malformed so that
# such a directive cannot survive unchanged in a copied spiceinit.
OSDI_COMMAND = re.compile(r"^([ \t]*)osdi\b([^\n]*)", re.I | re.M)
OSDI_ARGUMENT = re.compile(r"[ \t]+" + FILE_ARGUMENT + r"[ \t]*")


def local_osdi_spiceinit(path, prefix, osdi_dir, side, pdk):
    """Point each bootstrap OSDI directive at a library in this install."""
    real_prefix = os.path.realpath(prefix)

    def redirect(command):
        argument = OSDI_ARGUMENT.fullmatch(command[2])
        if argument is None:
            raise Invalid("%s: %s: cannot parse OSDI directive %s" % (side, path, command[0].strip()))
        name = os.path.basename(next(value for value in argument.groups() if value is not None))
        library = os.path.join(osdi_dir, name)
        if (not name.endswith(".osdi") or not os.path.isfile(library)
                or os.path.commonpath((real_prefix, os.path.realpath(library))) != real_prefix):
            raise Invalid("%s: %s loads OSDI %s, which is not under %s (a copied install keeps the original's paths; "
                          "bootstrap.sh --pdk %s writes the set it compiled)" % (side, path, name, osdi_dir, pdk))
        if any(char in library for char in "'\r\n"):
            raise Invalid("%s: %s: cannot quote OSDI path %s" % (side, path, library))
        return "%sosdi '%s'" % (command[1], library)

    return OSDI_COMMAND.sub(redirect, read_text(path, side, pdk + " ngspice/spiceinit"))


def ihp(pdk):
    spec = load("ihp_spec", "ihp_spec.py")
    devices = []
    for cls, row in IHP_ROWS:
        r = next(r for r in (spec.MOS_ROWS if cls == "lv" else spec.HV_ROWS) if r[0] == row)
        c = spec.CLASSES[cls]
        dev = c["n"] if r[1] > 0 else c["p"]
        devices.append(Device(dev, r[1], r[2], r[3], c["vdd"], c["vt_vds"], c["vdd"], spec.TEMP, 0.002, "i(vd)",
                              "X1 d g s 0 %s w=%gu l=%gu ng=1" % (dev, r[2], r[3]), 0.0, c["lib"]))

    def library(prefix, side, corners):
        """The IHP-Open-PDK models of one bootstrap prefix: the commit and the
        OpenVAF-reloaded version its stamp records, the MOS model files and
        every compiled .osdi of the install with their SHA-256, and the
        install's spiceinit with each OSDI load pointed at that install's own
        ngspice/osdi (a copied prefix keeps the original's absolute paths in
        its text). A missing model file, a spiceinit that loads an OSDI the
        install does not hold, or a stamp without the commit and compiler
        version, is Invalid."""
        fields = stamp(prefix, side, pdk, 5, "the IHP-Open-PDK commit and the OpenVAF-reloaded version")
        # The original SG13CMOS5L checkout was nested in a separately pinned IHP-Open-PDK.
        revisions = ""
        if pdk == "ihp-sg13cmos5l" and len(fields) == 6 and fields[3] == "openvaf-r":
            revisions = "ihp-sg13cmos5l %s, " % fields.pop(1)
        revisions += "IHP-Open-PDK %s" % fields[1]
        legacy = len(fields) == 5 and fields[4] != "target"
        has_target = len(fields) == 7 and fields[4] == "target"
        if fields[2] != "openvaf-r" or not (legacy or has_target):
            raise Invalid("%s: %s does not record the IHP-Open-PDK commit and the OpenVAF-reloaded version"
                          % (side, os.path.join(prefix, pdk, ".bootstrap-stamp")))
        target = "%s target" % fields[5] if has_target else "target not recorded"
        tree = os.path.join(prefix, pdk, "IHP-Open-PDK")
        models = os.path.join(tree, pdk, "libs.tech", "ngspice", "models")
        libraries = (os.path.join(models, dev.section) for dev in devices)
        ng = os.path.join(prefix, pdk, "ngspice")
        osdi_dir = os.path.join(ng, "osdi")
        osdi = sorted((n, os.path.join(osdi_dir, n)) for n in os.listdir(osdi_dir) if n.endswith(".osdi")) \
            if os.path.isdir(osdi_dir) else []
        init = local_osdi_spiceinit(os.path.join(ng, "spiceinit"), prefix, osdi_dir, side, pdk)
        real_tree = os.path.realpath(tree)
        files = corner_model_hashes(libraries, corners, side, pdk,
                                    lambda path: os.path.relpath(os.path.realpath(path), real_tree))
        return dict(prefix=prefix, files=files, osdi=hashed(osdi, side, pdk), spiceinit=init,
                    revision=["%s, OpenVAF-reloaded %s (%s), libs.tech/ngspice/models"
                              % (revisions, fields[3], target)],
                    header=lambda dev, corner: '.lib "%s/%s" %s' % (models, dev.section, corner))

    def conditions(devices):
        groups = []
        for d in devices:
            if not groups or (groups[-1][0].vdd, groups[-1][0].vlin) != (d.vdd, d.vlin):
                groups.append((d, []))
            groups[-1][1].append(d)
        d = devices[0]
        lines = ["Conditions: mos_tt corner, %d C; source and bulk at 0 V; Vgs swept from %g V in %g mV steps"
                 % (d.temp, d.vgstart, d.vstep * 1e3)]
        for first, ds in groups:
            names = " and ".join("%s at W/L = %g/%g um" % (x.name, x.w, x.l) for x in ds)
            lines.append("  %s: Vgs to %g V, vg_lin at Vds = %g V, vg_sat at Vds = %g V"
                         % (names, first.vdd, first.vlin, first.vdd))
        lines[-1] += "; biases negative for the pFETs"
        return lines

    return dict(title="IHP-Open-PDK " + pdk, typical="mos_tt", corners=("mos_ss", "mos_ff"), devices=devices,
                library=library, conditions=conditions)


# --- ASAP7, ASAP5, GT2N and TR-1um ----------------------------------------------


def require_own(path, prefix, side, via=""):
    """A model input of one side must resolve to a file under that side's own
    prefix: a link out of it, such as into the other install, is refused."""
    root, real = os.path.realpath(prefix), os.path.realpath(path)
    if os.path.commonpath((root, real)) != root:
        raise Invalid("%s: %s%s resolves to %s, which is not under this install's prefix %s"
                      % (side, via, path, real, prefix))


def commit_stamp(prefix, side, pdk):
    """The upstream commit and setup digest of a <pdk>/setup.sh stamp."""
    require_own(os.path.join(prefix, pdk, ".bootstrap-stamp"), prefix, side)
    fields = stamp(prefix, side, pdk, 3, "the upstream commit and setup digest")
    if len(fields) != 3 or not re.fullmatch("[0-9a-f]{40}", fields[1]) or not re.fullmatch("[0-9a-f]{64}", fields[2]):
        raise Invalid("%s: %s does not record the upstream commit and setup digest (bootstrap.sh writes it when the "
                      "install completes)" % (side, os.path.join(prefix, pdk, ".bootstrap-stamp")))
    return fields[1], fields[2]


def local_section(path, section, models, side, pdk):
    """The body of one section of an installed corner selector, to be placed in
    a deck, with every .include pointed at the card of that name in this
    install's own `models` directory (a copied prefix keeps the original's
    absolute paths in its text). Returns (body, card paths)."""
    text = read_text(path, side, pdk + " corner selector")
    start = None
    for m in SPICE_DIRECTIVE.finditer(text):
        if not m["section"]:
            continue
        command, args = section_directive(m)
        if start is None:
            if command == "lib" and len(args) == 1 and args[0].lower() == section:
                start = m.end()
        elif command == "endl":
            body = text[start:m.start()]
            break
    else:
        raise Invalid("%s: %s has no complete %s section" % (side, path, section))
    cards = []

    def redirect(m):
        filename, tail = include_parts(m, side, path)
        directory, name = os.path.split(filename)
        # bootstrap.sh writes <prefix>/<pdk>/ngspice/models/<card>.
        installed = os.path.join(os.sep + pdk, "ngspice", "models")
        if not name or directory and not (
                os.path.isabs(directory) and os.path.normpath(directory).endswith(installed)):
            raise Invalid("%s: cannot point directive %s of %s at this install's own models"
                          % (side, m[0].strip(), path))
        cards.append(os.path.join(models, name))
        return ".include " + include_path(cards[-1]) + tail

    body = SPICE_DIRECTIVE.sub(redirect, body).strip()
    return body, cards


def require_leaf_cards(cards, side, pdk):
    """The ASAP and GT2N cards include nothing. A card that does could read a
    file outside this install that the report would not list, so it is refused."""
    for path in cards:
        try:
            with open(path, "rb") as f:
                text = os.fsdecode(f.read())
        except OSError as e:
            raise Invalid("%s: cannot read %s model file %s (%s)" % (side, pdk, path, e)) from None
        match = SPICE_DIRECTIVE.search(text)
        if match:
            raise Invalid("%s: %s holds a .%s directive, which this comparison does not follow"
                          % (side, path, match["include"] or match["section"]))


def compiled_kit(pdk, title, devices, osdi_name, selector, corners, conditions):
    """A kit whose cards are OSDI models under <prefix>/<pdk>/ngspice/models,
    read through the corner selector `selector`, or for None (ASAP7, as its
    sanity checks do) as the one file 7nm_<CORNER>.pm per corner."""
    def library(prefix, side, compared):
        commit, digest = commit_stamp(prefix, side, pdk)
        models = os.path.join(prefix, pdk, "ngspice", "models")
        osdi = os.path.join(prefix, "tools", osdi_name, osdi_name + ".osdi")
        if not os.path.isfile(osdi):
            raise Invalid("%s: no compiled OSDI model %s (install with bootstrap.sh --pdk %s --prefix ...)"
                          % (side, osdi, pdk))
        if any(char in osdi for char in "'\r\n"):
            raise Invalid("%s: cannot quote OSDI path %s" % (side, osdi))
        require_own(osdi, prefix, side)
        headers, cards = {}, []
        for corner in compared:
            if selector is None:
                found = [os.path.join(models, "7nm_%s.pm" % corner.upper())]
                headers[corner] = ".include %s" % include_path(found[0])
            else:
                require_own(os.path.join(models, selector), prefix, side)
                headers[corner], found = local_section(os.path.join(models, selector), corner, models, side, pdk)
            cards += found
        cards = list(dict.fromkeys(cards))
        for card in cards:
            require_own(card, prefix, side)
        require_leaf_cards(cards, side, pdk)
        files = ([os.path.join(models, selector)] if selector else []) + cards
        return dict(prefix=prefix, files=hashed([(os.path.basename(f), f) for f in files], side, pdk),
                    osdi=hashed([(osdi_name + ".osdi", osdi)], side, pdk), spiceinit=None,
                    pre="pre_osdi '%s'\n" % osdi,
                    revision=["%s %s, setup %s, ngspice/models" % (pdk, commit, digest)],
                    header=lambda dev, corner: headers[corner])

    return dict(title=title, typical="tt", corners=corners, devices=devices, library=library,
                conditions=lambda devices: conditions)


def asap(pdk, ref, temp, imeas, size, selector, sized):
    devices = [Device(name, -1 if name.startswith("p") else 1, None, None, ref.VDD, 0.05, ref.VDD, temp, VSTEP, imeas,
                      "N1 d g s 0 %s %s" % (name, size), 0.0, None) for name in ref.DEVICES]
    conditions = ["Conditions: tt corner, %d C; source and bulk at 0 V; Vgs swept from 0 to %g V in %g mV steps"
                  % (temp, ref.VDD, VSTEP * 1e3),
                  "  vg_lin at Vds = 0.05 V, vg_sat at Vds = %g V; %s, biases negative for the pFETs; current read as %s"
                  % (ref.VDD, sized, imeas)]
    return compiled_kit(pdk, pdk.upper(), devices, "bsimcmg107", selector, ("ss", "ff"), conditions)


def asap7():
    ref = load("asap7_reference", "asap7", "reference.py")
    return asap("asap7", ref, 25, "i(vs)", "l=20n nfin=1", None, "l = 20 nm, nfin = 1")


def asap5():
    ref = load("asap5_reference", "asap5", "reference.py")
    return asap("asap5", ref, ref.TEMP, "i(vd)", "nfin=2", "asap5.lib", "nfin = 2 at the cards' l")


def gt2n():
    ref = load("gt2n_reference", "gt2n", "reference.py")
    devices = [Device(name, ref.POLARITY[name.rsplit("_", 1)[1]], None, ref.CARD_L, ref.VDD, 0.05, ref.VDD, ref.TEMP,
                      VSTEP, "i(vd)", "N1 d g s 0 0 %s" % name, 0.0, None) for name in ref.DEVICES]
    conditions = ["Conditions: tt corner, %d C; source, substrate and thermal node at 0 V; Vgs swept from 0 to %g V "
                  "in %g mV steps" % (ref.TEMP, ref.VDD, VSTEP * 1e3),
                  "  vg_lin at Vds = 0.05 V, vg_sat at Vds = %g V; %d devices at the cards' l = %g nm and nfin = %d, "
                  "biases negative for the pFETs" % (ref.VDD, len(devices), ref.CARD_L * 1e9, ref.CARD_NFIN)]
    return compiled_kit("gt2n", "GT2N", devices, "bsimcmg111", "gt2n.lib", (), conditions)


def included_models(entry, models, prefix, side):
    """Snapshot the TR-1um include tree for the report and the simulator.

    Hash the original bytes and rewrite each include to its selected copy in
    the run directory. Unique filenames keep ngspice's own path search from
    changing the selection when the prefix contains spaces.
    """
    root = os.path.realpath(models)
    files = {}
    staged = {}
    source_dirs = {}

    def visit(path, parents):
        via = "%s includes " % parents[-1][0] if parents else ""
        require_own(path, prefix, side, via)
        real = os.path.realpath(path)
        if os.path.commonpath((root, real)) != root:
            raise Invalid("%s: %s%s is not under %s" % (side, via, path, models))
        if real in (r for _, r in parents):
            raise Invalid("%s: circular .include of %s" % (side, path))
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            raise Invalid("%s: cannot read tr1um model file %s (%s)" % (side, path, e)) from None
        files[os.path.relpath(path, models)] = hashlib.sha256(data).hexdigest()
        source_dirs[os.path.dirname(path)] = None

        def redirect(match):
            filename, tail = include_parts(match, side, path)
            child = resolve_include(filename, path, source_dirs)
            return visit(child, parents + ((path, real),)) + tail

        # Round-trip paths and comments even when their bytes aren't UTF-8.
        text = SPICE_DIRECTIVE.sub(redirect, os.fsdecode(data))
        name = "tr1um-%s-%d.lib" % (side, len(staged))
        staged[name] = os.fsencode(text)
        return ".include " + name

    header = visit(entry, ())
    return header, list(files.items()), staged


def tr1um():
    ref = load("tr1um_reference", "tr1um", "reference.py")
    devices = [Device(name, pol, 30, 1, 5.0, 0.05, 5.0, ref.TEMP, 0.01, "i(vd)",
                      "X1 d g s 0 %s w=30u l=1u" % name, 0.0, None) for name, pol in (("NMOS", 1), ("PMOS", -1))]

    def library(prefix, side, corners):
        commit, digest = commit_stamp(prefix, side, "tr1um")
        models = os.path.join(prefix, "tr1um", "TR-1um", "libs.tech", "spice", "models")
        entry = os.path.join(models, "ip62_models")
        header, files, staged = included_models(entry, models, prefix, side)
        return dict(prefix=prefix, files=files, staged=staged, osdi=[], spiceinit=None,
                    revision=["tr1um %s, setup %s, TR-1um/libs.tech/spice/models" % (commit, digest)],
                    header=lambda dev, corner: header)

    return dict(title="TR-1um", typical="typical", corners=(), devices=devices, library=library,
                conditions=lambda devices: simple_conditions(devices, "typical"))


KITS = {"gf180mcu": gf180mcu, "sky130": sky130, "ihp-sg13g2": lambda: ihp("ihp-sg13g2"),
        "ihp-sg13cmos5l": lambda: ihp("ihp-sg13cmos5l"), "asap7": asap7, "asap5": asap5, "gt2n": gt2n,
        "tr1um": tr1um}


def simulator(path):
    """The ngspice binary as the report records it: its path, its version line
    and the SHA-256 of the file, so a reader sees that one binary ran both
    installs."""
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise Invalid("ngspice not found or not executable: %s" % path)
    try:
        p = subprocess.run([path, "-v"], capture_output=True, text=True)
    except (OSError, UnicodeError) as e:
        raise Invalid("could not read the version of %s (%s)" % (path, e)) from None
    m = re.search(r"^\*\*\s*(ngspice-\S.*?)\s*$", p.stdout + p.stderr, re.M)
    if p.returncode != 0 or not m:
        raise Invalid("could not read the version of %s (ngspice -v exited %d)" % (path, p.returncode))
    return dict(path=os.path.abspath(path), version=m.group(1), sha256=file_sha256(path))


def read_trace(path):
    """One wrdata file as (bias, current) lists, the numbers as exported.
    Every line is two finite numbers; anything else, or no line at all, is
    Invalid."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise Invalid("missing trace %s (%s)" % (path, e.strerror)) from None
    except UnicodeError as e:
        raise Invalid("malformed trace %s (%s)" % (path, e)) from None
    bias, current = [], []
    for n, line in enumerate(text.splitlines(), 1):
        try:
            x, y = (float(v) for v in line.split())
        except ValueError:
            raise Invalid("malformed trace %s: line %d is %r, not two numbers" % (path, n, line)) from None
        if not (math.isfinite(x) and math.isfinite(y)):
            raise Invalid("non-finite value in trace %s: line %d is %r" % (path, n, line))
        bias.append(x)
        current.append(y)
    if not bias:
        raise Invalid("malformed trace %s: no samples" % path)
    return bias, current


def e(x):
    """A number at the exported precision."""
    return "%.17e" % x


def validate_grid(bias, path, config):
    """Require every point of the configured signed gate sweep. ngspice
    accumulates the voltage steps in floating point (e.g. 3.299999999999952
    at the 3.3 V endpoint), so allow roundoff when checking the nominal grid.
    compare() still compares the exported biases and currents exactly."""
    count = round((config["vdd"] - config["vgstart"]) / config["vstep"]) + 1
    if len(bias) != count:
        raise Invalid("invalid bias grid in %s: %d points, expected %d" % (path, len(bias), count))
    for k, x in enumerate(bias):
        expected = config["pol"] * (config["vgstart"] + k * config["vstep"])
        if not math.isclose(x, expected, rel_tol=0.0, abs_tol=1e-12):
            raise Invalid("invalid bias grid in %s at point %d: %s V, expected %s V" % (path, k, e(x), e(expected)))


def compare(base, cand):
    """Compare two traces of one sweep, sample by sample and exactly. The bias
    grids must agree, or the comparison is Invalid. Returns the point count,
    how many currents moved, and for a sweep that moved the bias of the
    largest absolute shift (the first one on a tie) with the baseline
    current, the candidate current and the signed candidate-minus-baseline
    shift there, as exported (V, A)."""
    vb, ib = base
    vc, ic = cand
    if len(vb) != len(vc):
        raise Invalid("bias grids differ: %d points against %d" % (len(vb), len(vc)))
    for k, (x, y) in enumerate(zip(vb, vc)):
        if x != y:
            raise Invalid("bias grids differ at point %d: %s V against %s V" % (k, e(x), e(y)))
    moved = [k for k, (x, y) in enumerate(zip(ib, ic)) if x != y]
    r = dict(points=len(ib), changed=len(moved), identical=not moved, bias=None, base=None, cand=None, shift=None)
    if moved:
        k = max(moved, key=lambda k: abs(ic[k] - ib[k]))
        r.update(bias=vb[k], base=ib[k], cand=ic[k], shift=ic[k] - ib[k])
    return r


def conditions(dev, corner, lib):
    """One device's sweep conditions at one corner as mos_deck takes them: the
    device's own geometry, supplies, temperature and step, through vg_sat
    and without vg_aux, under the install's library corner."""
    return dict(instance=dev.instance, pol=dev.pol, vdd=dev.vdd, vlin=dev.vlin, vaux=None, voff=dev.voff, temp=dev.temp,
                vstep=dev.vstep, vgstart=dev.vgstart, imeas=dev.imeas, pre=lib.get("pre", "") + "set numdgt=%d" % NUMDGT, last=SWEEPS[-1],
                header=lib["header"](dev, corner))


def label(dev, corner, typical):
    """A device at one corner as the report names it: the device alone at the
    typical corner, the device and the corner elsewhere."""
    return dev.name if corner == typical else "%s %s" % (dev.name, corner)


def sweep(ng, work, side, dev, corner, lib, typical):
    """Run one device's sweeps at one corner on one install and return
    {sweep: trace}. The deck is decks/mos_iv.sp as the sanity checks render
    it, through vg_sat and without vg_aux, under the install's spiceinit when
    it has one. A failed run is common.ngspice's SystemExit, which comes
    after it has printed the log; it becomes Invalid here so the exit status
    stays 2."""
    c = conditions(dev, corner, lib)
    deck, out, run = mos_deck(work, "%s_%s_%s" % (side, dev.name, corner), **c)
    try:
        ngspice(ng, deck, cwd=work, spiceinit=lib["spiceinit"])
    except SystemExit as failed:
        raise Invalid("%s %s: %s (the ngspice log is above)" % (side, label(dev, corner, typical), failed)) from None
    except (OSError, UnicodeError) as failed:
        raise Invalid("%s %s: could not run %s with %s (%s)"
                      % (side, label(dev, corner, typical), deck, ng, failed)) from None
    traces = {}
    for s in run:
        path = "%s.%s" % (out, s)
        trace = read_trace(path)
        validate_grid(trace[0], path, c)
        traces[s] = trace
    return traces


def corners_of(kit, corners):
    """The corners compared: the typical one, then with --corners the slow and fast pair."""
    return (kit["typical"],) + (kit["corners"] if corners else ())


def run(kit, baseline, candidate, ng, corners):
    """Compare the two installs. Returns (report, number of sweeps that moved)."""
    sides = (("baseline", kit["library"](baseline, "baseline", corners)),
             ("candidate", kit["library"](candidate, "candidate", corners)))
    sim = simulator(ng)
    results = []
    with tempfile.TemporaryDirectory(prefix="pdkdiff-") as work:
        for _, lib in sides:
            for name, data in lib.get("staged", {}).items():
                with open(os.path.join(work, name), "wb") as f:
                    f.write(data)
        for dev in kit["devices"]:
            for corner in corners:
                base, cand = [sweep(ng, work, side, dev, corner, lib, kit["typical"]) for side, lib in sides]
                results += [(label(dev, corner, kit["typical"]), s, compare(base[s], cand[s])) for s in SWEEPS]
    return report(kit, sides, sim, results, corners), sum(not r["identical"] for _, _, r in results)


def report(kit, sides, sim, results, corners):
    """The report as text: each install's path, stamp and model-file (and, for
    the IHP, ASAP and GT2N kits, .osdi) SHA-256s; the simulator's path, version and SHA-256;
    the conditions; one result per device, corner and sweep; the totals. A
    differing .osdi hash is noted and changes no exit status."""
    lines = ["%s re-pin comparison (sanity/pdkdiff.py), %s, %s"
             % (kit["title"], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), platform.platform())]
    lines += kit["conditions"](kit["devices"])
    if len(corners) > 1:
        lines.append("Corners compared: %s" % ", ".join(corners))
    lines.append("  Deck sanity/decks/mos_iv.sp, wrdata with numdgt = %d; every bias and current sample compared exactly"
                 % NUMDGT)
    lines.append("")
    for side, lib in sides:
        lines.append("%-10s %s" % (side, lib["prefix"]))
        for line in lib["revision"]:
            lines.append("%-10s %s" % ("", line))
        for name, sha in lib["files"]:
            lines.append("%-10s   %-14s sha256 %s" % ("", name, sha))
        for name, sha in lib["osdi"]:
            lines.append("%-10s   osdi %-14s sha256 %s" % ("", name, sha))
    base, cand = (dict(lib["osdi"]) for _, lib in sides)
    differ = sorted(name for name in base.keys() | cand.keys() if base.get(name) != cand.get(name))
    if differ:
        lines.append("%-10s compiled .osdi libraries that differ between the installs: %s "
                     "(the sweeps decide the exit status)" % ("note", ", ".join(differ)))
    lines += ["%-10s %s" % ("ngspice", sim["path"]),
              "%-10s %s" % ("", sim["version"]),
              "%-10s sha256 %s" % ("", sim["sha256"]), ""]
    for dev, s, r in results:
        if r["identical"]:
            lines.append("%-10s %-6s identical (%d points)" % (dev, s, r["points"]))
        else:
            lines.append("%-10s %-6s changed: %d of %d points" % (dev, s, r["changed"], r["points"]))
            lines.append("%-17s largest |shift| at Vgs = %s V: baseline %s A, candidate %s A, candidate - baseline %s A"
                         % ("", e(r["bias"]), e(r["base"]), e(r["cand"]), e(r["shift"])))
    changed = sum(not r["identical"] for _, _, r in results)
    lines += ["", "%d comparisons: %d identical, %d changed" % (len(results), len(results) - changed, changed)]
    return "\n".join(lines) + "\n"


HELP = """\
kits and sweep conditions (vg_lin and vg_sat; vg_sat is at |Vds| = VDD):
  kit             FETs      temp  VDD        step   vg_lin |Vds|  corners (--corners adds the last two)
  gf180mcu        2         25 C  3.3 V      5 mV   0.05 V        typical, ss, ff
  sky130          2         27 C  1.8 V      5 mV   0.05 V        tt, ss, ff
  ihp-sg13g2      4         27 C  1.2/3.3 V  2 mV   0.05/0.1 V    mos_tt, mos_ss, mos_ff
  ihp-sg13cmos5l  4         27 C  1.2/3.3 V  2 mV   0.05/0.1 V    mos_tt, mos_ss, mos_ff
  asap7           8         25 C  0.7 V      5 mV   0.05 V        tt, ss, ff
  asap5           8         25 C  0.7 V      5 mV   0.05 V        tt, ss, ff
  gt2n            20        25 C  0.7 V      5 mV   0.05 V        tt only (--corners refused)
  tr1um           2         25 C  5 V        10 mV  0.05 V        typical only (--corners refused)

prefixes:
  Each side reads its own install, also when it is a copy of the other. The ASAP
  and GT2N cards come from <prefix>/<kit>/ngspice/models (the selectors' absolute
  paths are redirected there) and the compiled library from
  <prefix>/tools/bsimcmg107 (ASAP) or bsimcmg111 (GT2N); TR-1um reads
  <prefix>/tr1um/TR-1um/libs.tech/spice/models. For these four kits a selected
  file that links out of its prefix is refused.

exit status: 0 all sweeps identical, 1 a sweep changed, 2 no comparison made
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], epilog=HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdk", choices=tuple(KITS), default="gf180mcu", help="the PDK of both installs (default: gf180mcu)")
    ap.add_argument("--corners", action="store_true",
                    help="also compare the slow and fast corners (ss and ff; mos_ss and mos_ff for the IHP kits; "
                         "gt2n and tr1um have none and refuse it)")
    ap.add_argument("--baseline", required=True, help="bootstrap.sh --prefix holding the pin compared against")
    ap.add_argument("--candidate", required=True, help="bootstrap.sh --prefix holding the new pin")
    ap.add_argument("--ngspice", required=True,
                    help="the ngspice binary for every run, e.g. <prefix>/tools/ngspice/bin/ngspice")
    a = ap.parse_args(argv)
    kit = KITS[a.pdk]()
    if a.corners and not kit["corners"]:
        sys.stderr.write("pdkdiff: %s has no slow and fast corners (its pin holds %s only); run without --corners\n"
                         % (a.pdk, kit["typical"]))
        return 2
    corners = corners_of(kit, a.corners)
    paths = [os.path.abspath(os.path.expanduser(p)) for p in (a.baseline, a.candidate, a.ngspice)]
    try:
        text, changed = run(kit, *paths, corners)
    except (Invalid, OSError) as invalid:
        sys.stderr.write("pdkdiff: %s\n" % invalid)
        return 2
    sys.stdout.write(text)
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
