"""Turn a kepler-formal SEC result into a naja-schematic diagnosis, and draw the edited area.

Usage: python schematic_diagnosis.py <run-name> <src-dir>
  run-name  a results/kf/<run-name>/ directory written by run_sec.py
  src-dir   the sources of design1 (the design the viewer shows)
Needs naja-scope and naja-schematic (pip). Writes results/schematic/<run-name>/:
  diagnosis.json   diagnosis_response items, each resolved by naja-scope on the viewer's design
  unresolved.txt   checker names that did not resolve to exactly one object (not in the payload)
  req_nc_gate.svg  the gate that computes dcache req_nc, with every pin open
  dcache.svg       the dcache_0 instance box

Open interactively:  naja-schematic --vhdl <files> --top naja_configured --diagnosis diagnosis.json --open
"""
import json
import os
import re
import sys

from naja_scope import api

HERE = os.path.dirname(os.path.abspath(__file__))
run, src = sys.argv[1], os.path.abspath(sys.argv[2])
res = json.load(open(os.path.join(HERE, "results", "kf", run, "result.json")))
out = os.path.join(HERE, "results", "schematic", run)
os.makedirs(out, exist_ok=True)

files = [os.path.join(src, l.strip()) for l in open(os.path.join(HERE, "core_files.txt")) if l.strip()]
files.append(os.path.join(HERE, "naja_configured.vhdl"))
api.load_vhdl(files, top="naja_configured")
ROOT = "naja_configured"

items, unresolved = [], []


def resolve_top_output(name):
    """A checker output name (`port` or `port[bit]`) -> (port, bit) on the top, or None."""
    m = re.fullmatch(r"(?:naja_configured[./])?([A-Za-z_][\w]*)(?:\[(\d+)\])?", name.strip())
    if not m:
        return None
    port, bit = m.group(1), m.group(2)
    try:
        r = api.resolve([ROOT, port], kind="term")["matches"]
    except Exception:
        return None
    return (port, bit) if len(r) == 1 else None


status = res["status"]
by_port = {}
for name in res.get("unproven_outputs", []):
    hit = resolve_top_output(name)
    if hit is None:
        unresolved.append(f"unproven output: {name}")
    else:
        by_port.setdefault(hit[0], []).append(hit[1])
sev = "error" if status == "different" else "warning"
verdict = {"different": "counterexample found", "partially_proved": "not proved",
           "inconclusive": "inconclusive"}.get(status, status)
for port, bits in sorted(by_port.items()):
    bits_txt = ", ".join(sorted({b for b in bits if b is not None}, key=int)) or "-"
    items.append({"kind": "net", "path": [], "terminal": port, "severity": sev,
                  "message": f"kepler-formal SEC ({run}): {verdict} on {port} (bits: {bits_txt}).",
                  "source": "kepler-formal"})
for name in res.get("skipped_observed_outputs", []):
    hit = resolve_top_output(name)
    if hit is None:
        unresolved.append(f"skipped output: {name}")
    else:
        items.append({"kind": "net", "path": [], "terminal": hit[0], "severity": "warning",
                      "message": f"kepler-formal skipped {name}: not covered, not a proof.",
                      "source": "kepler-formal"})

# Where the edit was made: the named instance that contains the edited gate. The gate itself
# (an anonymous or_2) is only reachable by a numeric id, which the diagnosis format forbids.
edit = res.get("edit")
if edit:
    r = api.resolve([ROOT, "dut", "dcache_0"], kind="instance")["matches"]
    if len(r) == 1:
        msg = (f"Agent edit (najaeda, not checker output): {edit['target']}, "
               f"input {edit['before']} -> {edit['after']}. {edit['intent']}.")
        severity = "info"
        if status not in ("equivalent", "different"):
            # no verdict: a verification limitation, neither a proof nor a counterexample
            severity = "warning"
            msg += f" kepler-formal SEC gave no verdict ({status}: {res.get('note') or res.get('reason') or ''})."
        items.append({"kind": "instance", "path": ["dut", "dcache_0"], "severity": severity,
                      "message": msg, "source": "naja-agent"})
    else:
        unresolved.append("edit instance dut/dcache_0")

doc = {"response": "diagnosis_response", "items": items}
json.dump(doc, open(os.path.join(out, "diagnosis.json"), "w"), indent=2)
open(os.path.join(out, "unresolved.txt"), "w").write("\n".join(unresolved) + ("\n" if unresolved else ""))
print(f"status={status}: {len(items)} diagnosis items, {len(unresolved)} unresolved names")

# Drawings, through naja-scope (it resolves the anonymous gate by its scope path).
gate = api.get_drivers([ROOT, "dut", "dcache_0", "req_nc"])["leaf_drivers"]
gate = [g for g in gate if g["model"] == "or_2"]
if len(gate) == 1:
    print("req_nc gate:", gate[0]["path"], gate[0].get("src"))
    print(api.export_schematic(os.path.join(out, "req_nc_gate.svg"), instances=[gate[0]["path"]]))
print(api.export_schematic(os.path.join(out, "dcache.svg"), instances=[[ROOT, "dut", "dcache_0"]]))
