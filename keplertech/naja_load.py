"""Elaborate the Microwatt `core` entity with najaeda and dump a summary.

The core is elaborated in hardware mode (SIM=false) with the generics passed by
core_tb/soc, reusing the constants and the configuration wrapper of naja's
regress/vhdl/microwatt_core_smoke.py.

Run with najaeda and naja's regress/vhdl on PYTHONPATH:
  python3 naja_load.py <upstream|patched> [run-name]
Writes results/elab/<run-name>/.
"""
import collections
import json
import os
import sys
import time

from najaeda import netlist, __version__, git_hash
import microwatt_cosim as bridge
from microwatt_core_smoke import CORE, PORTS, VALUES

HERE = os.path.dirname(os.path.abspath(__file__))
VARIANT = sys.argv[1] if len(sys.argv) > 1 else "patched"
RUN = sys.argv[2] if len(sys.argv) > 2 else VARIANT
SRC = os.path.join(HERE, "build", "src", VARIANT)
OUT = os.path.join(HERE, "results", "elab", RUN)
os.makedirs(OUT, exist_ok=True)

# Same configuration wrapper as the smoke test: entity naja_configured with the
# core ports, instantiating core with the SoC generics and SIM=false.
with open(os.path.join(SRC, "core.vhdl")) as f:
    original = f.read()
configured = os.path.join(OUT, "configured.vhdl")
with open(configured, "w") as f:
    f.write(bridge.configured_dut("core", PORTS, original, {**VALUES, "SIM": "false"}))
files = [os.path.join(SRC, n + ".vhdl") for n in CORE] + [configured]
with open(os.path.join(OUT, "files.txt"), "w") as f:
    f.write("\n".join(os.path.relpath(p, HERE) for p in files) + "\n")

print(f"najaeda {__version__} ({git_hash()}) variant={VARIANT}")
t0 = time.time()
top = netlist.load_vhdl(files, top="naja_configured",
                        diagnostics_report_path=os.path.join(OUT, "diagnostics.log"))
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
    "variant": VARIANT,
    "generics": {**VALUES, "SIM": "false"},
    "load_seconds": round(load_s, 2),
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
print(json.dumps({k: v for k, v in summary.items() if k != "generics"}, indent=2))

t0 = time.time()
top.dump_verilog(os.path.join(OUT, "core.naja.v"))
netlist.dump_naja_if(os.path.join(OUT, "core.naja_if"))
print(f"Dumped Verilog and naja_if in {time.time() - t0:.2f}s to {OUT}")
