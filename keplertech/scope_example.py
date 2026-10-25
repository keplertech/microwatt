"""naja-scope on the Microwatt core: what drives dcache's req_nc, and from which RTL line.

Usage (from the naja-scope src/ directory, najaeda importable):
    python scope_example.py <keplertech dir> [upstream|patched]
"""
import json
import sys
from pathlib import Path

from naja_scope import api

here = Path(sys.argv[1]).resolve()
variant = sys.argv[2] if len(sys.argv) > 2 else "patched"
files = [str(here / "build/src" / variant / l.strip()) for l in open(here / "core_files.txt")]
files.append(str(here / "naja_configured.vhdl"))
api.load_vhdl(files, top="naja_configured")

net = "naja_configured.dut.dcache_0.req_nc"
d = api.get_drivers(net)
print("drivers of", net)
for x in d.get("leaf_drivers", []):
    print(" ", x["path"], x["model"], "src:", x.get("src", "-"))
    print("  get_source:", json.dumps(api.get_source(x["path"])))
c = api.trace_cone(net, "fanin")
print("fanin cone:", json.dumps(c.get("counts_by_kind")))
flops = c["frontier"]["flops"]
print("fanin flops:", len(flops))
for f in flops:
    print(" ", f["path"], f["label"])
