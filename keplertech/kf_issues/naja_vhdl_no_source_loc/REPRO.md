# naja: VHDL frontend records no source locations (naja-scope cannot map cells to VHDL lines)

**Component:** naja VHDL frontend (`src/nl/formats/vhdl`); visible in naja-scope `get_source`.
**Effect:** on Microwatt, naja-scope can trace drivers and cones, but cannot say which VHDL file:line a
netlist cell comes from. Cell and register names (e.g. `r0_dff__w154`) are the only link back to the RTL.

## Symptom

The same register in SystemVerilog and VHDL (`reg.sv`, `reg.vhdl`):

```
systemverilog #0     and_2            -> reg.sv:2
systemverilog #1     naja_dff         -> reg.sv:2
vhdl          #0     and_2            -> No source range known for this object.
vhdl          #1     naja_dff         -> No source range known for this object.
```

## Cause

In naja `f2285602`, source declarations/origins (`SNLRTLInfos`) are set by the SystemVerilog constructor
(`SNLSVConstructor.cpp`) and the Verilog constructor, but nothing under `src/nl/formats/vhdl` sets them.

## Reproduce

```sh
NAJA_SCOPE=<naja-scope checkout> PY=python3.14 \
PYTHONPATH=<naja build>/src/nl/python/naja_wrapping:<naja>/src/najaeda ./run.sh
```

Measured with naja `f2285602` (Release build) and naja-scope `e4517b9` (0.1.20). Output: `result.txt`.

## Suggested fix

Have the VHDL constructor attach the source range of the statement/process that creates each instance
and net, as the SV constructor does.
