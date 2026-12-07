"""The or_2 that computes dcache req_nc (dcache.vhdl:1093, `nc := r0.req.nc or perm_attr.nocache`),
addressed by its unnamed output pin with naja-scope >= 0.3.1 and naja-schematic >= 0.5.0.

Usage: python req_nc_pin.py [src-dir]      (default build/src/<short HEAD hash>, see prepare_sources.sh)
Writes results/req_nc_pin/: req_nc_pin.json (paths, ids, input connections, cone summary),
req_nc_trace.svg (the gate and the fan-in trace of its output pin), req_nc_trace_cli.svg (the
same drawing from the naja-schematic command line). Exit status 0 when every
check passes.

Netlist facts (instances, term ids, directions, nets) come from the raw naja API only; the gate
is found by its connection to the req_nc net, never by a generated instance id. Paths are lists
of literal elements; unnamed objects are addressed by `#<id>` segments built from raw ids.
"""
import json
import os
import subprocess
import sys

from najaeda import naja
from naja_scope import api, errors
from naja_scope import schematic as scope_schematic
import naja_scope
import naja_schematic
import najaeda

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build/src", subprocess.check_output(
    ["git", "-C", HERE, "rev-parse", "--short=7", "HEAD"], text=True).strip()))
OUT = os.path.join(HERE, "results", "req_nc_pin")
os.makedirs(OUT, exist_ok=True)
OUTPUT = naja.SNLTerm.Direction.Output
failures = 0


def check(what, cond, detail=""):
    global failures
    failures += 0 if cond else 1
    print(f"{'ok  ' if cond else 'FAIL'} {what}{'' if cond or not detail else ': ' + str(detail)}")


def id_segment(obj_id, literal_lookup):
    """`#<id>` addresses an unnamed object only if no object is literally named so."""
    seg = f"#{obj_id}"
    assert literal_lookup(seg) is None, f"a literal name {seg} exists"
    return seg


print(f"versions najaeda {najaeda.__version__}, naja-scope {naja_scope.__version__}, "
      f"naja-schematic {naja_schematic.__version__}; src {os.path.relpath(SRC, HERE)}")
files = [os.path.join(SRC, l.strip()) for l in open(os.path.join(HERE, "core_files.txt")) if l.strip()]
files.append(os.path.join(HERE, "naja_configured.vhdl"))
api.load_vhdl(files, top="naja_configured")

# -- discovery, raw naja only --------------------------------------------------
top = naja.NLUniverse.get().getTopDesign()
dut = top.getInstance("dut")
dcache_0 = dut.getModel().getInstance("dcache_0")
dcache = dcache_0.getModel()
req_nc = dcache.getNet("req_nc")
assert req_nc is not None


def out_term(model):
    t = [t for t in model.getTerms() if t.getDirection() == OUTPUT]
    return t[0] if len(t) == 1 else None


def leaf_drivers(net, via):
    """Instances whose output is on `net`, seen through `assign` cells (an assign's output
    on a net continues at the net on its input). `via` collects the assign ids crossed."""
    found = []
    for it in net.getInstTerms():
        if it.getBitTerm().getDirection() != OUTPUT:
            continue
        inst = it.getInstance()
        if inst.getModel().getName() == "assign":
            via.append(inst.getID())
            for it2 in inst.getInstTerms():
                if it2.getBitTerm().getDirection() != OUTPUT and it2.getNet() is not None:
                    found += leaf_drivers(it2.getNet(), via)
        else:
            found.append((inst, net))
    return found


assigns = []
drivers = leaf_drivers(req_nc, assigns)
gates = [(i, n) for i, n in drivers if i.getModel().getName() == "or_2"]
check("net req_nc has one leaf driver, an or_2 (raw, through assign cells)",
      len(drivers) == 1 and len(gates) == 1, [(i.getID(), i.getModel().getName()) for i, _ in drivers])
gate, gate_net = gates[0]
print(f"req_nc net id {req_nc.getID()} <- assign {assigns} <- gate output net id {gate_net.getID()} "
      f"name {gate_net.getName()!r}")
model = gate.getModel()
o_t = out_term(model)
in_t = [t for t in model.getTerms() if t.getDirection() != OUTPUT]
assert len(in_t) == 1 and isinstance(in_t[0], naja.SNLBusTerm)
in_t = in_t[0]
inputs = {}
for it in gate.getInstTerms():
    bt = it.getBitTerm()
    if isinstance(bt, naja.SNLBusTermBit) and bt.getBus().getID() == in_t.getID():
        n = it.getNet()
        bus = n.getBus() if isinstance(n, naja.SNLBusNetBit) else n
        inputs[bt.getBit()] = {"net_name": bus.getName(), "net_id": bus.getID(), "net_kind": type(n).__name__,
                               "net_bit": n.getBit() if isinstance(n, naja.SNLBusNetBit) else None}
print(f"gate: instance id {gate.getID()} name {gate.getName()!r} model {model.getName()}; "
      f"output term id {o_t.getID()} {type(o_t).__name__} name {o_t.getName()!r}; "
      f"input term id {in_t.getID()} {type(in_t).__name__}[{in_t.getMSB()}:{in_t.getLSB()}] name {in_t.getName()!r}")

ROOT = top.getName()
g_seg = id_segment(gate.getID(), dcache.getInstance)
gate_path = [ROOT, "dut", "dcache_0", g_seg]
out_path = gate_path + [id_segment(o_t.getID(), model.getTerm)]
in_path = gate_path + [id_segment(in_t.getID(), model.getTerm)]
print(f"gate_path {gate_path}\nout_path  {out_path}\nin_path   {in_path} (+ bit)")

# -- naja-scope ------------------------------------------------------------------
r = api.resolve(gate_path, kind="instance")["matches"]
src = r[0].get("src", "") if len(r) == 1 else ""
check("gate instance resolves; source is dcache.vhdl:1093",
      len(r) == 1 and r[0]["model"] == "or_2" and src.endswith("dcache.vhdl:1093"), r)
r = api.resolve(out_path, kind="term")["matches"]
check("output pin resolves by final term-id segment",
      len(r) == 1 and r[0]["term_id"] == o_t.getID() and r[0]["dir"] == "output" and r[0]["width"] == 1, r)
try:
    api.resolve(in_path, kind="term")
    check("unnamed input bus without bit is refused", False, "no error")
except errors.ScopeError as e:
    check(f"unnamed input bus without bit is refused -> {e}", "unnamed bus" in str(e))

d = api.get_drivers(out_path)["leaf_drivers"]
check("get_drivers(output pin) is the gate itself, with pin_path == out_path",
      len(d) == 1 and d[0]["pin_path"] == out_path and d[0]["pin_bit"] is None and d[0]["term_id"] == o_t.getID(), d)
dn = api.get_drivers([ROOT, "dut", "dcache_0", "req_nc"])["leaf_drivers"]
check("get_drivers(net req_nc) returns the same pin_path", [x["pin_path"] for x in dn] == [out_path], dn)
again = api.get_drivers(dn[0]["pin_path"], bit=dn[0]["pin_bit"])["leaf_drivers"]
check("walk continues from returned pin_path/pin_bit", again == d, again)

for bit in sorted(inputs):
    dd = api.get_drivers(in_path, bit=bit)
    inputs[bit]["drivers"] = [{k: x.get(k) for k in ("path", "model", "label", "pin_path", "pin_bit", "term_id", "src")}
                              for x in dd["leaf_drivers"]]
    inputs[bit]["top_drivers"] = [x["port"] for x in dd.get("top_drivers", [])]
    check(f"input bit {bit} (net {inputs[bit]['net_name'] or 'id ' + str(inputs[bit]['net_id'])}"
          f"{'' if inputs[bit]['net_bit'] is None else '[' + str(inputs[bit]['net_bit']) + ']'}) has drivers",
          bool(dd["leaf_drivers"] or dd.get("top_drivers")), dd)
    for x in inputs[bit]["drivers"]:
        print(f"    bit {bit} <- {x['model']} {x['pin_path']} pin_bit {x['pin_bit']} src {x['src']}")
    # one step further back: the driver's own fan-in, from its returned pin
    for x in dd["leaf_drivers"]:
        step = api.get_drivers(x["pin_path"], bit=x["pin_bit"])["leaf_drivers"]
        check(f"input bit {bit}: driver pin_path re-resolves to itself",
              [s["pin_path"] for s in step] == [x["pin_path"]], step)

cone = api.trace_cone(out_path, "fanin")
cone_net = api.trace_cone([ROOT, "dut", "dcache_0", "req_nc"], "fanin")
flops = [{"path": f["path"], "label": f.get("label")} for f in cone["frontier"]["flops"]]
check("fan-in cone of the output pin equals that of net req_nc",
      cone["counts_by_kind"] == cone_net["counts_by_kind"]
      and sorted(map(tuple, (f["path"] for f in cone["frontier"]["flops"])))
      == sorted(map(tuple, (f["path"] for f in cone_net["frontier"]["flops"]))),
      (cone["counts_by_kind"], cone_net["counts_by_kind"]))
print(f"fan-in counts {cone['counts_by_kind']}, frontier flops {len(flops)}:")
for f in flops:
    print(f"    {f['path']} {f['label']}")

# -- naja-schematic ---------------------------------------------------------------
v = api.show_schematic_net(out_path, trace=True)
check("show_schematic_net(output pin, trace=True)", v["path"] == out_path and v["trace"] is True, v)
svg = os.path.join(OUT, "req_nc_trace.svg")
e = api.export_schematic(svg, instances=[gate_path], traces=[{"path": out_path}])
body = open(svg).read()
check(f"export_schematic SVG trace ({e['bytes']} bytes)",
      e["bytes"] > 0 and body.lstrip().startswith(("<?xml", "<svg")), e)
a = api.annotate_schematic([{"kind": "term", "path": out_path, "severity": "info",
                             "message": "req_nc: nc := r0.req.nc or perm_attr.nocache (dcache.vhdl:1093)"}])
item = scope_schematic._viewer._session._diagnosis_push["items"][0]  # message pushed to the viewer
id_path = [dut.getID(), dcache_0.getID(), gate.getID()]
check("annotation on output pin carries id_path and term_id, no bit",
      a["count"] == 1 and item.get("kind") == "net" and item.get("id_path") == id_path
      and item.get("term_id") == o_t.getID() and "bit" not in item and not item.get("terminal"), item)

# naja-schematic command line: the same trace, the pin given as JSON id_path + term_id
cli_svg = os.path.join(OUT, "req_nc_trace_cli.svg")
if os.path.exists(cli_svg):
    os.remove(cli_svg)
cli = subprocess.run([os.path.join(os.path.dirname(sys.executable), "naja-schematic"), "render",
                      "--svg", cli_svg, "--vhdl", *files, "--top", ROOT,
                      "--instance", json.dumps(id_path),
                      "--trace", json.dumps({"id_path": id_path, "term_id": o_t.getID()})],
                     capture_output=True, text=True)
check(f"CLI render --trace {{id_path {id_path}, term_id {o_t.getID()}}}",
      cli.returncode == 0 and os.path.exists(cli_svg) and os.path.getsize(cli_svg) > 0,
      f"rc {cli.returncode}: {cli.stderr.strip()[-400:]}")
cli_bytes = os.path.getsize(cli_svg) if os.path.exists(cli_svg) else 0
print(f"    CLI SVG {os.path.relpath(cli_svg, HERE)} {cli_bytes} bytes")

record = {
    "versions": {"najaeda": najaeda.__version__, "naja-scope": naja_scope.__version__,
                 "naja-schematic": naja_schematic.__version__},
    "src": os.path.relpath(SRC, HERE),
    "gate": {"instance_id": gate.getID(), "instance_name": gate.getName(), "model": model.getName(),
             "id_path": id_path, "path": gate_path, "src": src},
    "output": {"term_id": o_t.getID(), "term_name": o_t.getName(), "path": out_path,
               "net": {"name": gate_net.getName(), "id": gate_net.getID()},
               "reaches_req_nc": {"req_nc_net_id": req_nc.getID(), "via_assign_ids": assigns}},
    "input": {"term_id": in_t.getID(), "term_name": in_t.getName(), "msb": in_t.getMSB(), "lsb": in_t.getLSB(),
              "path": in_path, "bits": {str(b): v for b, v in sorted(inputs.items())}},
    "fanin": {"counts_by_kind": cone["counts_by_kind"], "frontier_flops": flops},
    "annotation_item": item,
    "artifacts": {"svg": os.path.relpath(svg, HERE), "cli_svg": os.path.relpath(cli_svg, HERE), "json": os.path.relpath(os.path.join(OUT, "req_nc_pin.json"), HERE)},
    "result": "PASS" if failures == 0 else f"FAIL ({failures} checks)",
}
json.dump(record, open(os.path.join(OUT, "req_nc_pin.json"), "w"), indent=2)
print(f"summary {record['result']}; wrote {record['artifacts']['json']}, {record['artifacts']['svg']}")
scope_schematic.close()
sys.exit(1 if failures else 0)
