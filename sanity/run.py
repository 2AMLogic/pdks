#!/usr/bin/env python3
"""Run a PDK's sanity checks against its cited reference values.

    sanity/run.py --pdk asap7 --prefix ~/pdks [--json results.json]

Each PDK's decks, reference values (with sources) and checks live in
sanity/<pdk>/. Exit status 0 when every check passes, 1 otherwise.
In JSON, a null limit is unbounded and a null measurement is unavailable.
"""

import argparse
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def load(pdk):
    path = os.path.join(HERE, pdk, "checks.py")
    if not os.path.exists(path):
        raise SystemExit("no sanity checks for %s (expected %s)" % (pdk, path))
    spec = importlib.util.spec_from_file_location("checks_" + pdk.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    # Every PDK names its module `reference`: give each load its own, and leave
    # the process as it was for whatever else imports one (the unit tests).
    saved = sys.modules.pop("reference", None)
    sys.path.insert(0, os.path.dirname(path))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(os.path.dirname(path))
        sys.modules.pop("reference", None)
        if saved is not None:
            sys.modules["reference"] = saved
    return mod


def json_numbers(value):
    """Represent unbounded limits and unavailable numeric results as JSON null."""
    if isinstance(value, dict):
        return {k: json_numbers(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_numbers(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdk", required=True)
    ap.add_argument("--prefix", required=True, help="bootstrap.sh --prefix")
    ap.add_argument("--json", help="also write results here")
    a = ap.parse_args()
    prefix = os.path.abspath(os.path.expanduser(a.prefix))
    ngspice = os.path.join(prefix, "tools", "ngspice", "bin", "ngspice")
    if not os.path.exists(ngspice):
        raise SystemExit("not found: %s (run bootstrap.sh first)" % ngspice)
    status, data, rows = load(a.pdk).run(prefix, ngspice)
    if a.json:
        with open(a.json, "w") as f:
            payload = dict(pdk=a.pdk, results=data, checks=rows)
            json.dump(json_numbers(payload), f, indent=1, allow_nan=False)
    return status


if __name__ == "__main__":
    sys.exit(main())
