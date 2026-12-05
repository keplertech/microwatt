"""naja-scope on the Microwatt core: what drives dcache's req_nc, and from which RTL line.

Usage: python scope_example.py [src-dir]      (default build/src/<short HEAD hash>, see prepare_sources.sh)
Needs naja-scope (pip). Prints the result; scope_example.txt in results/ is a saved run.
"""
import json
import subprocess
import os
import sys

from naja_scope import api

HERE = os.path.dirname(os.path.abspath(__file__))
src = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build/src", subprocess.check_output(["git", "-C", HERE, "rev-parse", "--short=7", "HEAD"], text=True).strip()))
files = [os.path.join(src, l.strip()) for l in open(os.path.join(HERE, "core_files.txt")) if l.strip()]
files.append(os.path.join(HERE, "naja_configured.vhdl"))
st = api.load_vhdl(files, top="naja_configured")
print("loaded:", json.dumps({k: st[k] for k in st if k in ("top", "status", "loaded")}))


def short(d, n=600):
    s = json.dumps(d)
    return s if len(s) <= n else s[:n] + "...]"


net = ["dut", "dcache_0", "req_nc"]
print("resolve", "/".join(net), short(api.resolve(net)))
d = api.get_drivers(net)
print("drivers:")
for x in d.get("leaf_drivers", d.get("drivers", [])):
    print(" ", short(x, 300))
src_ = api.get_source(net)
print("get_source(net):", short(src_, 900))
c = api.trace_cone(net, "fanin")
print("fanin counts:", json.dumps(c.get("counts_by_kind")))
flops = c.get("frontier", {}).get("flops", [])
print("fanin flops:", len(flops))
for f in flops:
    print(" ", f.get("path"), f.get("label"))
print("module card dcache:", short(api.get_module_card("dcache"), 900))
