"""Elaborate the Microwatt `core` entity with najaeda and dump a summary.

The core is elaborated through naja_configured.vhdl: `core` in hardware mode
(SIM=false) with the generics passed by core_tb/soc. Only najaeda (pip) is needed.

Usage: python naja_load.py [src-dir] [run-name]
  src-dir   default build/src/<short HEAD hash> (see prepare_sources.sh)
  run-name  default: last component of src-dir
Writes results/elab/<run-name>/.
"""
import collections
import json
import subprocess
import os
import resource
import sys
import time

from najaeda import netlist, __version__, git_hash

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build/src", subprocess.check_output(["git", "-C", HERE, "rev-parse", "--short=7", "HEAD"], text=True).strip()))
RUN = sys.argv[2] if len(sys.argv) > 2 else os.path.basename(SRC)
OUT = os.path.join(HERE, "results", "elab", RUN)
os.makedirs(OUT, exist_ok=True)

files = [os.path.join(SRC, l.strip()) for l in open(os.path.join(HERE, "core_files.txt")) if l.strip()]
files.append(os.path.join(HERE, "naja_configured.vhdl"))

print(f"najaeda {__version__} ({git_hash()}) src={SRC}")
t0 = time.time()
try:
    top = netlist.load_vhdl(files, top="naja_configured",
                            diagnostics_report_path=os.path.join(OUT, "diagnostics.log"))
except Exception as e:  # report a rejected design as a result, not a crash
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump({"najaeda_version": __version__, "src": SRC, "error": str(e)}, f, indent=2)
    print(f"REJECTED after {time.time() - t0:.2f}s: {e}")
    sys.exit(1)
load_s = time.time() - t0
print(f"Loaded '{top.get_name()}' in {load_s:.2f}s")

leaf_count = collections.Counter()
hier = []
depth_max = 0


def walk(inst, depth):
    global depth_max
    depth_max = max(depth_max, depth)
    for child in inst.get_child_instances():
        if child.is_leaf():
            leaf_count[child.get_model_name()] += 1
        else:
            hier.append(("  " * depth) + f"{child.get_name()} : {child.get_model_name()}")
            walk(child, depth + 1)


walk(top, 1)
terms = [(t.get_name(), str(t.get_direction()), t.get_width()) for t in top.get_terms()]
summary = {
    "najaeda_version": __version__,
    "najaeda_git_hash": git_hash(),
    "src": os.path.relpath(SRC, HERE),
    "load_seconds": round(load_s, 2),
    "max_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1 << 20),
    "hierarchy_depth": depth_max,
    "num_top_terms": len(terms),
    "num_top_term_bits": sum(w for _, _, w in terms),
    "num_hier_instances": len(hier),
    "num_leaf_instances": sum(leaf_count.values()),
    "leaf_primitives": dict(leaf_count.most_common()),
}
with open(os.path.join(OUT, "summary.json"), "w") as f:
    json.dump(summary, f, indent=2)
with open(os.path.join(OUT, "hierarchy.txt"), "w") as f:
    f.write("\n".join(hier) + "\n")
print(json.dumps({k: v for k, v in summary.items() if k != "leaf_primitives"}, indent=2))

t0 = time.time()
top.dump_verilog(os.path.join(OUT, "core.naja.v"))
netlist.dump_naja_if(os.path.join(OUT, "core.naja_if"))
print(f"Dumped Verilog and naja_if in {time.time() - t0:.2f}s to {OUT}")
