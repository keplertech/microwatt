"""Id-based addressing of the unnamed terminals of a naja gate primitive.

The 2-input gate naja builds for `a and b` has unnamed terminals (a 1-bit output and a
2-bit input bus). naja-scope >= 0.3.1 and naja-schematic >= 0.5.0 address such a pin by a
final `#<term id>` path segment plus a separate integer `bit`. This script checks that on
the same register in SV and VHDL: resolve, drivers/loads walks, error cases, schematic
view, SVG export, diagnosis annotations, and the naja-schematic `render` command line
(pins given as JSON `id_path` + `term_id` + `bit`).

Netlist facts (instances, term ids, directions, connected nets) come from the raw naja
API only. Paths are lists of literal elements; display labels are never parsed.
Writes SVGs to $OUT (default ../results/gate_pins).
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
OUT = os.environ.get("OUT", os.path.join(HERE, "..", "results", "gate_pins"))
os.makedirs(OUT, exist_ok=True)
OUTPUT = naja.SNLTerm.Direction.Output
CLI = os.path.join(os.path.dirname(sys.executable), "naja-schematic")
design_args = {"systemverilog": ["--systemverilog", os.path.join(HERE, "reg.sv"), "--top", "reg_sv"],
               "vhdl": ["--vhdl", os.path.join(HERE, "reg.vhdl"), "--top", "reg"]}
failures = 0


def check(lang, what, cond, detail=""):
    global failures
    failures += 0 if cond else 1
    # Details are printed on failure only, to keep result.txt stable.
    print(f"{lang:13}   {'ok  ' if cond else 'FAIL'} {what}{'' if cond or not detail else ': ' + detail}")


def expect_error(lang, what, fn, needle):
    try:
        fn()
    except errors.ScopeError as e:
        check(lang, f"{what} -> {type(e).__name__}: {e}", needle in str(e))
        return
    check(lang, what, False, "no error raised")


def id_segment(design, getter, obj_id):
    """`#<id>` addresses an unnamed object only if no object is literally named so."""
    seg = f"#{obj_id}"
    assert getter(design, seg) is None, f"a literal name {seg} exists in {design.getName()}"
    return seg


def diagnosis_items():
    # The diagnosis_response message naja-scope pushed to the viewer (what a browser gets).
    return scope_schematic._viewer._session._diagnosis_push["items"]


print(f"versions      najaeda {najaeda.__version__}, naja-scope {naja_scope.__version__}, "
      f"naja-schematic {naja_schematic.__version__}")
for lang, load, top_name in (
        ("systemverilog", lambda: api.load_systemverilog(files=[os.path.join(HERE, "reg.sv")], top="reg_sv"), "reg_sv"),
        ("vhdl", lambda: api.load_vhdl([os.path.join(HERE, "reg.vhdl")], top="reg"), "reg")):
    api.reset_universe()
    load()
    top = naja.NLUniverse.get().getTopDesign()
    gates = [i for i in top.getInstances() if i.getModel().getName() == "and_2"]
    dffs = [i for i in top.getInstances() if i.getModel().getName() == "naja_dff"]
    assert len(gates) == 1 and len(dffs) == 1, (lang, len(gates), len(dffs))
    gate, dff = gates[0], dffs[0]
    model = gate.getModel()
    out_t = [t for t in model.getTerms() if t.getDirection() == OUTPUT]
    in_t = [t for t in model.getTerms() if t.getDirection() != OUTPUT]
    assert len(out_t) == 1 and len(in_t) == 1, lang
    out_t, in_t = out_t[0], in_t[0]
    print(f"{lang:13} and_2 instance id {gate.getID()} (name {gate.getName()!r}); terms: "
          f"output id {out_t.getID()} {type(out_t).__name__} name {out_t.getName()!r}, "
          f"input id {in_t.getID()} {type(in_t).__name__}[{in_t.getMSB()}:{in_t.getLSB()}] "
          f"name {in_t.getName()!r}")
    # Raw connectivity of each input bit: which top net it is on.
    in_nets = {}
    for it in gate.getInstTerms():
        bt = it.getBitTerm()
        if isinstance(bt, naja.SNLBusTermBit) and bt.getBus().getID() == in_t.getID():
            in_nets[bt.getBit()] = it.getNet().getName()
    print(f"{lang:13} input bits -> nets: {dict(sorted(in_nets.items()))}")

    g = id_segment(top, lambda d, s: d.getInstance(s), gate.getID())
    o = id_segment(model, lambda d, s: d.getTerm(s), out_t.getID())
    i = id_segment(model, lambda d, s: d.getTerm(s), in_t.getID())
    gate_path = [top_name, g]
    out_path = gate_path + [o]
    in_path = gate_path + [i]
    print(f"{lang:13} out_path {out_path}, in_path {in_path} (+ bit)")

    # 1. resolve
    r = api.resolve(out_path, kind="term")["matches"]
    check(lang, "resolve output by final term-id segment",
          len(r) == 1 and r[0]["term_id"] == out_t.getID() and r[0]["dir"] == "output"
          and r[0]["width"] == 1 and r[0]["bit"] is None, str(r))
    r = api.resolve(in_path, kind="term", bit=1)["matches"]
    check(lang, "resolve input bus bit 1 by term id + bit",
          len(r) == 1 and r[0]["term_id"] == in_t.getID() and r[0]["bit"] == 1
          and r[0]["dir"] == "input", str(r))

    # 2. error cases
    expect_error(lang, "unnamed bus without bit is refused", lambda: api.resolve(in_path, kind="term"),
                 "unnamed bus")
    expect_error(lang, "unnamed bus without bit refused by get_drivers",
                 lambda: api.get_drivers(in_path), "unnamed bus")
    unknown = max(t.getID() for t in model.getTerms()) + 7
    expect_error(lang, f"unknown term id #{unknown}",
                 lambda: api.resolve(gate_path + [f"#{unknown}"], kind="term"), "not found")
    expect_error(lang, "unknown instance id",
                 lambda: api.resolve([top_name, f"#{max(x.getID() for x in top.getInstances()) + 7}", o],
                                     kind="term"), "not found")

    # 3. drivers / loads walks with pin_path + pin_bit
    dff_d = [t for t in dff.getModel().getTerms() if t.getName() == "D"][0]
    d = api.get_drivers([top_name, id_segment(top, lambda d_, s: d_.getInstance(s), dff.getID()),
                         dff_d.getName()])["leaf_drivers"]
    check(lang, "dff D is driven by the gate output pin",
          len(d) == 1 and d[0]["pin_path"] == out_path and d[0]["pin_bit"] is None
          and d[0]["term_id"] == out_t.getID(), str(d))
    d2 = api.get_drivers(d[0]["pin_path"], bit=d[0]["pin_bit"])["leaf_drivers"]
    check(lang, "get_drivers on returned pin_path gives the same pin", d2 == d, str(d2))

    a_net = in_nets[1]
    loads = api.get_loads([top_name, a_net])
    lp = [x for x in loads["leaf_loads"] if x["pin_path"][:2] == gate_path]
    check(lang, f"top port {a_net!r} loads gate input with pin_path + pin_bit 1",
          len(lp) == 1 and lp[0]["pin_path"] == in_path and lp[0]["pin_bit"] == 1
          and lp[0]["term_id"] == in_t.getID(), str(lp))
    back = api.get_drivers(lp[0]["pin_path"], bit=lp[0]["pin_bit"])
    tops = back.get("top_drivers", [])
    check(lang, f"walk back from that pin reaches top port {a_net!r}",
          not back["leaf_drivers"] and [t["port"] for t in tops] == [[top_name, a_net]], str(back))
    for bit, net in sorted(in_nets.items()):
        dd = api.get_drivers(in_path, bit=bit)
        check(lang, f"input bit {bit} driven by top port {net!r}",
              [t["port"] for t in dd.get("top_drivers", [])] == [[top_name, net]], str(dd))
    cone = api.trace_cone(out_path, "fanin")
    ports = sorted(p["port"] for p in cone["frontier"]["ports"])
    check(lang, "fan-in cone of the output pin stops at both input ports",
          ports == sorted([top_name, n] for n in in_nets.values()) and not cone["frontier"]["flops"],
          f"counts {cone['counts_by_kind']}, ports {ports}")

    # 4. schematic: viewer, SVG export, annotations
    v = api.open_schematic(gate_path)
    check(lang, "open_schematic on the gate", v["path"] == gate_path and v["url"].startswith("http"), str(v))
    v = api.show_schematic_net(out_path, trace=True)
    check(lang, "show_schematic_net trace on output pin", v["path"] == out_path and v["trace"] is True, str(v))
    v = api.show_schematic_net(in_path, bit=1, add=True)
    check(lang, "show_schematic_net on input bit 1", v["path"] == in_path and v["bit"] == 1, str(v))
    expect_error(lang, "show_schematic_net on unnamed bus without bit",
                 lambda: api.show_schematic_net(in_path), "unnamed bus")
    svg = os.path.join(OUT, f"{lang}_and2_trace.svg")
    e = api.export_schematic(svg, instances=[gate_path], traces=[{"path": out_path}],
                             nets=[{"path": in_path, "bit": 1}])
    body = open(svg).read()
    check(lang, "export_schematic SVG (gate + output trace + input bit 1 net)",
          e["bytes"] > 0 and body.lstrip().startswith(("<svg", "<?xml"))
          and all(f'data-net="{n}"' in body for n in in_nets.values()), f"{svg} {e['bytes']} bytes")
    expect_error(lang, "export_schematic net on unnamed bus without bit",
                 lambda: api.export_schematic(os.path.join(OUT, "x.svg"), nets=[{"path": in_path}]),
                 "unnamed bus")
    a = api.annotate_schematic([
        {"kind": "term", "path": out_path, "severity": "error", "message": "gate output"},
        {"kind": "term", "path": in_path, "bit": 1, "severity": "warning", "message": "gate input bit 1"},
    ])
    items = diagnosis_items()
    check(lang, "annotate_schematic: 2 items pushed", a["count"] == 2 and len(items) == 2, str(a))
    it0, it1 = items
    check(lang, "output annotation carries term_id, no bit, no terminal name",
          it0.get("kind") == "net" and it0.get("id_path") == [gate.getID()]
          and it0.get("term_id") == out_t.getID() and "bit" not in it0 and not it0.get("terminal"), str(it0))
    check(lang, "input annotation carries term_id and bit 1",
          it1.get("kind") == "net" and it1.get("id_path") == [gate.getID()]
          and it1.get("term_id") == in_t.getID() and it1.get("bit") == 1 and not it1.get("terminal"), str(it1))
    expect_error(lang, "annotation on unnamed bus without bit",
                 lambda: api.annotate_schematic([{"kind": "term", "path": in_path, "message": "x"}]),
                 "unnamed bus")

    # 5. naja-schematic command line, pins given as JSON id_path + term_id (+ bit)
    def cli(svg_name, *targets):
        svg_file = os.path.join(OUT, svg_name)
        if os.path.exists(svg_file):
            os.remove(svg_file)
        p = subprocess.run([CLI, "render", "--svg", svg_file, *design_args[lang], *targets],
                           capture_output=True, text=True)
        return p, svg_file

    ids = [gate.getID()]
    out_pin = json.dumps({"id_path": ids, "term_id": out_t.getID()})
    in_pin1 = json.dumps({"id_path": ids, "term_id": in_t.getID(), "bit": 1})
    p, f = cli(f"{lang}_cli_trace.svg", "--instance", json.dumps(ids), "--trace", out_pin, "--net", in_pin1)
    body = open(f).read() if os.path.exists(f) else ""
    check(lang, "CLI render --trace output pin + --net input bit 1 by term_id",
          p.returncode == 0 and all(f'data-net="{n}"' in body for n in in_nets.values()),
          f"rc {p.returncode}: {p.stderr.strip()[-300:]}")
    for what, target, needle in (
            ("unnamed bus without bit", json.dumps({"id_path": ids, "term_id": in_t.getID()}), "bus"),
            (f"unknown term id {unknown}", json.dumps({"id_path": ids, "term_id": unknown}), f"no term with id {unknown}")):
        p, f = cli(f"{lang}_cli_err.svg", "--net", target)
        err = p.stderr.strip().splitlines()[-1] if p.stderr.strip() else ""
        check(lang, f"CLI refuses {what}, writes nothing -> {err}",
              p.returncode != 0 and not os.path.exists(f) and needle in err, f"rc {p.returncode}: {p.stderr[-300:]}")

print(f"summary       {'PASS' if failures == 0 else f'FAIL ({failures} checks)'}")
scope_schematic.close()
sys.exit(1 if failures else 0)
