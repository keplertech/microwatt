# naja: a VHDL entity with only constant outputs becomes an opaque leaf for kepler-formal

**Components:** naja VHDL frontend + DNL (flattened view), seen through kepler-formal SEC.
**Effect on Microwatt:** `nonrandom.vhdl` (`random`, all outputs `'1'`, used by `execute1` for `darn`)
makes kepler-formal skip **203 of 276** core outputs as "opaque internal cell `dut/execute1_0/random_0`".

## Symptom

`top.vhdl`: `const_src` drives `data <= (others => '1')`; `top` outputs `q <= a xor c` and `r <= a`.

```
SEC checked-output coverage: 50.00% (4/8 covered/existing outputs).
  - q[0]: design0 opaque-internal: opaque internal cell `src` (model `const_src`) pin `data[0]`: no initialized combinational truth table or usable sequential model | ...
SEC partially proved equivalence at k = 0: 4/8 outputs proved; remaining outputs are inconclusive.
```

The same design in SystemVerilog (`top.sv`) proves 8/8.

## Cause

* The SV frontend builds `const_src` with 4 `assign` instances fed by a constant net.
* The VHDL frontend (naja `f2285602`) builds it with **no instances**: the output net `data` itself has
  type `Assign1`.
* DNL makes every instance whose model has no instances a leaf (`src/dnl/DNL_impl.h:214-216` and
  `:271-273`, `inst->getModel()->getInstances().empty()`; the `isBlackBox() || isPrimitive()` test is
  commented out). So `src` is a leaf, the constant net inside it is never seen, and kepler-formal finds no
  model for the leaf's outputs.
* Only constants are affected: a VHDL feed-through entity (`y <= x`) gets 4 `assign` instances and proves 4/4.
* naja-scope sees it too: in VHDL, `get_drivers("top.c")` returns no drivers and `trace_cone("top.q")`
  lists `src` as a blackbox; in SV, the drivers are the 4 `assign` cells, reported as constant `1`.
* In the Microwatt core, `random` (nonrandom.vhdl) is the only design with no instances.

Both netlists are valid SNL; the two representations are handled differently downstream.

## Status

Fixed in naja `391f0602` ("constant port drivers in VHDL", #495): the VHDL frontend now drives constant
output ports through `assign` cells. With kepler-formal rebuilt on it, `run.sh` proves 8/8
(`logs/vhdl-naja-391f0602/`), naja-scope finds the 4 `assign` drivers of `top.c`, and the Microwatt core
self-check proves 276/276 outputs (was 73/276).

## Reproduce

```sh
KF=<kepler-formal>/build/src/bin/kepler-formal ./run.sh
```

Measured with kepler-formal `a669e56` built on naja `f2285602`, plus the local
`../kf_vhdl_per_file_load/kepler-formal-constructFiles.patch`. Log: `logs/vhdl/sec.log`.

## Suggested fix (either)

* naja VHDL frontend: drive constant outputs through `assign` instances, as the SV frontend does; or
* DNL: treat a non-primitive, non-blackbox design with no instances as hierarchical (descend into it),
  so its constant nets reach the equipotentials.
