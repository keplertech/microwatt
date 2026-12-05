"""SEC of the Microwatt core: design1 against design2 with kepler-formal (Python API).

Both designs are elaborated by najaeda into one process (libraries D1 and D2)
through naja_configured.vhdl, then compared with kepler_formal.verify_designs.

Usage: python run_sec.py <run-name> <design1-src-dir> <design2-src-dir> [--max-k N]
       python run_sec.py <run-name> <design1-src-dir> --candidate <script.py> [...]
With --candidate, design2 is design1 elaborated again and then edited in memory by
<script.py>'s edit(top) function (see inject_bug.py).
Writes results/kf/<run-name>/{result.json,kf.log,diagnostics_*.log,boundary_terms.txt,skipped_*_pos.txt}. Run one at a time.
"""
import argparse
import importlib.util
import json
import os
import resource
import sys
import time

import kepler_formal as kf
from najaeda import netlist

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("design1")
ap.add_argument("design2", nargs="?")
ap.add_argument("--candidate", help="edit script applied to a second copy of design1")
ap.add_argument("--max-k", type=int, default=None)
args = ap.parse_args()
args.design1 = os.path.abspath(args.design1)   # before the chdir below
args.design2 = args.design2 and os.path.abspath(args.design2)
if bool(args.design2) == bool(args.candidate):
    ap.error("give design2 or --candidate, not both")

out = os.path.join(HERE, "results", "kf", args.name)
os.makedirs(out, exist_ok=True)


def files(src):
    fs = [os.path.join(src, l.strip()) for l in open(os.path.join(HERE, "core_files.txt")) if l.strip()]
    return fs + [os.path.join(HERE, "naja_configured.vhdl")]


def load(src, lib):
    t0 = time.time()
    top = netlist.load_vhdl(files(os.path.abspath(src)), top="naja_configured", library=lib,
                            diagnostics_report_path=os.path.join(out, f"diagnostics_{lib}.log"))
    print(f"{lib}: {src} loaded in {time.time() - t0:.1f}s", flush=True)
    return kf.from_najaeda(top), top


d1, _ = load(args.design1, "D1")
edit_log = None
if args.candidate:
    d2, top2 = load(args.design1, "D2")
    spec = importlib.util.spec_from_file_location("candidate", args.candidate)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    edit_log = mod.edit(top2)
    print("edit:", json.dumps(edit_log), flush=True)
else:
    d2, _ = load(args.design2, "D2")

opts = kf.VerificationOptions(mode="sec", max_k=args.max_k, report_skipped_outputs=True,
                              log_file=os.path.join(out, "kf.log"), log_level="info")
os.chdir(out)   # kepler-formal writes boundary_terms.txt and skipped_*_pos.txt to the cwd
t0 = time.time()
r = kf.verify_designs(d1, d2, options=opts)
sec_s = time.time() - t0
res = {
    "kepler_formal": f"{kf.__version__} ({kf.git_hash()})",
    "najaeda": netlist.naja.getVersion() if hasattr(netlist.naja, "getVersion") else None,
    "design1": os.path.relpath(os.path.abspath(args.design1), HERE),
    "design2": os.path.relpath(os.path.abspath(args.design2), HERE) if args.design2 else f"design1 + {os.path.basename(args.candidate)}",
    "edit": edit_log,
    "options": {"mode": "sec", "max_k": args.max_k, "engine": "pdr (default)", "encoding": "dual_rail_steady (default)"},
    "status": r.status.value,
    "exit_code": r.exit_code,
    "reason": r.reason,
    "bound": r.bound,
    "outputs": {"total": r.total_outputs, "covered": r.covered_outputs, "proven": r.proven_outputs},
    "unproven_outputs": list(r.unproven_outputs),
    "skipped_observed_outputs": list(r.skipped_observed_outputs),
    "sec_seconds": round(sec_s, 1),
    "max_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1 << 20),
}
with open(os.path.join(out, "result.json"), "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps({k: v for k, v in res.items() if k not in ("unproven_outputs", "skipped_observed_outputs")}, indent=2))
print("unproven:", res["unproven_outputs"][:20], "skipped:", len(res["skipped_observed_outputs"]))
