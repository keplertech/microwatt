"""Turn a kepler-formal SEC result into a naja-schematic diagnosis, and draw the edited area.

Usage: python schematic_diagnosis.py <run-name> <src-dir>
  run-name  a results/kf/<run-name>/ directory written by run_sec.py
  src-dir   the sources of design1 (the design the viewer shows)
Needs naja-scope >= 0.3.1 and naja-schematic >= 0.5.0 (pip): the edited pin is unnamed and is
addressed by term id and bit. Writes results/schematic/<run-name>/:
  diagnosis.json   diagnosis_response items, each resolved by naja-scope on the viewer's design
  unresolved.txt   checker names that did not resolve to exactly one object (not in the payload)
  req_nc_gate.svg  the gate that computes dcache req_nc, with every pin open, and the net on its
                   edited input bit
  dcache.svg       the dcache_0 instance box

Open interactively:  naja-schematic --vhdl <files> --top naja_configured --diagnosis diagnosis.json --open
"""
import json
import os
import re
import sys

from najaeda import naja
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

# Where the edit was made: the or_2 input bit that inject_bug.py reconnects, found the same way
# in the viewer's (unedited) design from the raw model: req_nc <- [assign] <- or_2, input bit on
# bus net perm_attr. The pin is unnamed; the item names it by id_path, term_id and bit.
OUTPUT = naja.SNLTerm.Direction.Output


def leaf_drivers(net):
    found = []
    for it in net.getInstTerms():
        if it.getBitTerm().getDirection() != OUTPUT:
            continue
        inst = it.getInstance()
        if inst.getModel().getName() == "assign":
            for it2 in inst.getInstTerms():
                if it2.getBitTerm().getDirection() != OUTPUT and it2.getNet() is not None:
                    found += leaf_drivers(it2.getNet())
        else:
            found.append(inst)
    return found


def edited_pin():
    """(id_path, term_id, bit, scope pin path) of the edited gate input, or None."""
    top = naja.NLUniverse.get().getTopDesign()
    dut = top.getInstance("dut")
    dcache_0 = dut.getModel().getInstance("dcache_0")
    req_nc = dcache_0.getModel().getNet("req_nc")
    gates = leaf_drivers(req_nc) if req_nc is not None else []
    if len(gates) != 1 or gates[0].getModel().getName() != "or_2":
        return None
    gate = gates[0]
    hits = [it.getBitTerm() for it in gate.getInstTerms()
            if it.getBitTerm().getDirection() != OUTPUT and isinstance(it.getNet(), naja.SNLBusNetBit)
            and it.getNet().getBus().getName() == "perm_attr"]
    if len(hits) != 1 or not isinstance(hits[0], naja.SNLBusTermBit):
        return None
    bus, bit = hits[0].getBus(), hits[0].getBit()
    # Cross-check with naja-scope: the req_nc driver pin_path names this gate.
    out = [g for g in api.get_drivers([ROOT, "dut", "dcache_0", "req_nc"])["leaf_drivers"] if g["model"] == "or_2"]
    if len(out) != 1 or out[0]["path"][:3] != [ROOT, "dut", "dcache_0"]:
        return None
    gate_seg = f"#{gate.getID()}"
    if out[0]["path"] != [ROOT, "dut", "dcache_0", gate_seg] or gate.getModel().getTerm(f"#{bus.getID()}") is not None:
        return None
    path = out[0]["path"] + [f"#{bus.getID()}"]
    r = api.resolve(path, kind="term", bit=bit)["matches"]
    if len(r) != 1 or r[0]["term_id"] != bus.getID() or r[0]["bit"] != bit:
        return None
    return [dut.getID(), dcache_0.getID(), gate.getID()], bus.getID(), bit, path


edit = res.get("edit")
pin = None
if edit:
    msg = (f"Agent edit (najaeda, not checker output): {edit['target']}, "
           f"input {edit['before']} -> {edit['after']}. {edit['intent']}.")
    severity = "info"
    if status not in ("equivalent", "different"):
        # no verdict: a verification limitation, neither a proof nor a counterexample
        severity = "warning"
        msg += f" kepler-formal SEC gave no verdict ({status}: {res.get('note') or res.get('reason') or ''})."
    pin = edited_pin()
    if pin is not None:
        id_path, term_id, bit, _ = pin
        items.append({"kind": "net", "id_path": id_path, "term_id": term_id, "bit": bit,
                      "severity": severity, "message": msg, "source": "naja-agent"})
    else:
        unresolved.append("edited or_2 input pin (req_nc <- or_2, input bit on perm_attr)")
        r = api.resolve([ROOT, "dut", "dcache_0"], kind="instance")["matches"]
        if len(r) == 1:
            items.append({"kind": "instance", "path": ["dut", "dcache_0"], "severity": severity,
                          "message": msg, "source": "naja-agent"})
        else:
            unresolved.append("edit instance dut/dcache_0")

doc = {"response": "diagnosis_response", "items": items}
from naja_schematic.protocol import diagnosis_response
diagnosis_response(doc)  # the viewer's own check of the items; raises on a malformed one
json.dump(doc, open(os.path.join(out, "diagnosis.json"), "w"), indent=2)
open(os.path.join(out, "unresolved.txt"), "w").write("\n".join(unresolved) + ("\n" if unresolved else ""))
print(f"status={status}: {len(items)} diagnosis items, {len(unresolved)} unresolved names")

# Drawings, through naja-scope (it resolves the anonymous gate by its scope path).
gate = api.get_drivers([ROOT, "dut", "dcache_0", "req_nc"])["leaf_drivers"]
gate = [g for g in gate if g["model"] == "or_2"]
if len(gate) == 1:
    print("req_nc gate:", gate[0]["path"], gate[0].get("src"))
    nets = [{"path": pin[3], "bit": pin[2]}] if pin is not None else []
    print(api.export_schematic(os.path.join(out, "req_nc_gate.svg"), instances=[gate[0]["path"]], nets=nets))
print(api.export_schematic(os.path.join(out, "dcache.svg"), instances=[[ROOT, "dut", "dcache_0"]]))
