# Gate primitive pins addressed by id

**Component:** naja primitives (`and_2`, `or_2`, ... built by the SV and VHDL frontends), and
naja-scope / naja-schematic pin addressing.
**Versions:** najaeda 0.8.5, naja-scope 0.3.1, naja-schematic 0.5.0 (PyPI).
**Status:** works. The terminals are unnamed; naja-scope 0.3.1 and naja-schematic 0.5.0 address
them by id.

The 2-input gates that naja creates for `a and b` / `a & b` have unnamed terminals: output term
id 0 (scalar) and input term id 1 (a 2-bit bus, `[1:0]`). A pin is addressed by a final
`#<term id>` path segment, and a bus bit by the separate integer `bit` argument:

```python
api.resolve(["reg", "#0", "#0"], kind="term")         # gate output
api.resolve(["reg", "#0", "#1"], kind="term", bit=1)  # gate input bit 1 (net a)
```

`check.py` builds these paths from the raw naja model (`from najaeda import naja`): the instance
id, the term ids and directions, and the net on each input bit. It checks that no object is
literally named `#<id>` before it uses that segment. It never parses display labels such as
`<pin #1>`. It checks, in SV and VHDL:

* `resolve` of the output (`#0`) and of input bit 1 (`#1`, `bit=1`), with `term_id`, direction
  and width;
* errors: an unknown term id or instance id gives `ResolveError`. The unnamed input bus without
  `bit` is refused (`<pin #1> is an unnamed bus; select a bit with bit.`) by `resolve`,
  `get_drivers`, `show_schematic_net`, `export_schematic` and `annotate_schematic`;
* walks: the flop's `D` pin is driven by the gate, with `pin_path` `[top, "#0", "#0"]`. Calling
  `get_drivers(pin_path, bit=pin_bit)` gives the same pin back. The loads of port `a` include the
  gate's `[top, "#0", "#1"]` with `pin_bit` 1, and the walk back from it reaches port `a`. Each
  input bit is driven by the expected port, and the fan-in cone of the output stops at `a` and `b`;
* schematic: `open_schematic` on the gate. `show_schematic_net` on the output with `trace=True`,
  and on input bit 1. `export_schematic` of the gate, the output trace and the input-bit-1 net
  (the SVG has nets `a` and `b`). `annotate_schematic` on both pins: the `diagnosis_response`
  items pushed to the viewer carry `id_path` and `term_id`, and `bit: 1` for the input. The
  output item has no `bit` and neither item has a `terminal` name;
* command line: `naja-schematic render --instance '[<gate id>]' --trace '{"id_path": [<gate id>],
  "term_id": 0}' --net '{"id_path": [<gate id>], "term_id": 1, "bit": 1}'` writes an SVG with nets
  `a` and `b`. The JSON pin form is used, not the `INST:TERM` text form. Without `bit` on the
  bus, or with an unknown term id, it exits non-zero and writes nothing (`<pin #1> is a bus [1:0]:
  give one bit`, `no term with id 8 on and_2`).

```sh
PY=<python with naja-scope 0.3.1 and naja-schematic 0.5.0> ./run.sh   # exit 0 = all checks pass
```

SVGs go to `results/gate_pins/` (not tracked). Result ([`result.txt`](result.txt)),
all 26 checks pass in each language:

```
systemverilog and_2 instance id 0 (name ''); terms: output id 0 SNLScalarTerm name '', input id 1 SNLBusTerm[1:0] name ''
systemverilog out_path ['reg_sv', '#0', '#0'], in_path ['reg_sv', '#0', '#1'] (+ bit)
vhdl          and_2 instance id 0 (name ''); terms: output id 0 SNLScalarTerm name '', input id 1 SNLBusTerm[1:0] name ''
vhdl          out_path ['reg', '#0', '#0'], in_path ['reg', '#0', '#1'] (+ bit)
summary       PASS
```

The same addressing on the Microwatt `req_nc` gate is checked by
[`../req_nc_pin.py`](../req_nc_pin.py) (see the main [README](../README.md)).
