# kepler-formal: VHDL entity elaborated with its default generics instead of its parent's

**Component:** kepler-formal (`src/bin/KeplerFormal.cpp`, `constructVhdlDesign`).
**Effect:** kepler-formal 0.5.0 cannot load the Microwatt core from VHDL; najaeda, using the same naja revision, can.

## Symptom

```
[naja] [critical] Netlist loading failed: VHDL constructor: null or oversized hardware array in 'cache_ram.vhdl' at line 30, column 5
```

`cache_ram` declares defaults for every generic (`ROW_BITS := 16`, `WIDTH := 64`), i.e. a 2^16 x 64 array.
The core instantiates it with small values (`top.vhdl` here uses `ROW_BITS => 6`).

## Cause

`constructVhdlDesign` loads one file per `VHDLConstructor::constructFile` call. A file holding a single entity
whose generics all have defaults is elaborated immediately with those defaults, before the instantiating
parent is read. naja's batch entry point `VHDLConstructor::constructFiles` (used by najaeda's `load_vhdl`
with a list) registers every file first and elaborates from the top with the parent's actuals.
The per-file path also depends on file order: with `top.vhdl` listed first, 0.5.0 fails with
`missing entity: cache_ram`; with the fix, both orders prove 64/64.

## Reproduce

```sh
KF=<kepler-formal>/build/src/bin/kepler-formal ./run.sh
```

`run.sh` takes `cache_ram.vhdl` from this repository's git history (Microwatt `f341bed3`) and runs SEC of
`top.vhdl` against itself.

| kepler-formal build | naja | Result | Log |
|---|---|---|---|
| 0.5.0 `a669e56` (bundled naja) | `538d3f72` | load fails, exit 1 | `logs/kepler-formal-0.5.0/` |
| 0.5.0 `a669e56` rebuilt on naja main | `f2285602` | load fails, exit 1 | `logs/kepler-formal-najamain/` |
| same + `kepler-formal-constructFiles.patch` | `f2285602` | 64/64 outputs proved, exit 0 | `logs/kepler-formal-constructFiles/` |

## Suggested fix

`kepler-formal-constructFiles.patch` (against `a669e56`): call `constructFiles(paths, top)` once. `constructFiles`
also exists in the bundled naja `538d3f72`.
