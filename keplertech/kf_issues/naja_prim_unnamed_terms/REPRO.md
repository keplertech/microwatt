# naja gate primitives have unnamed terminals

**Component:** naja primitives (`and_2`, `or_2`, ... built by the SV and VHDL frontends), and
the naja-scope / naja-schematic addressing that depends on names.
**Versions:** najaeda 0.8.5, naja-scope 0.3.0, naja-schematic 0.4.0 (pip).

The 2-input gates that naja creates for `a and b` / `a & b` have terminals with empty names
(`['', '']`: a 2-bit input bus and a 1-bit output). Their instances can be addressed (`#<id>`),
but no pin of them can be:

* naja-scope `resolve`/`get_drivers` paths need non-empty names, so the gate's output pin
  cannot be a `kind="term"` target (`show_schematic_net`, `export_schematic(nets/traces)`,
  `annotate_schematic(kind="term")`);
* naja-schematic `render --net/--trace INST:TERM` needs a terminal name;
* a `diagnosis_response` `net` item needs a non-empty `terminal`.

On Microwatt this means the gate that computes `req_nc` in `dcache.vhdl:1093`
(`nc := r0.req.nc or perm_attr.nocache`, an `or_2`) can be shown as a box, but its fan-in
cone cannot be traced from its output pin, and a diagnosis cannot point at that pin.

```sh
PY=<python with naja-scope> ./run.sh
```

Result ([`result.txt`](result.txt)):

```
systemverilog #0 and_2 terminal names: ['', '']
systemverilog   resolve(term): element 2 '?' not found under ['reg_sv', '#0']
vhdl          #0 and_2 terminal names: ['', '']
vhdl            resolve(term): element 2 '?' not found under ['reg', '#0']
```

Expected: named terminals (for example `I`/`O`), as on `naja_dff` and the other primitives.
