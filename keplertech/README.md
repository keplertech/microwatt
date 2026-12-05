# Microwatt with the naja tools

Status on 2026-12-05 of four open-source tools from the [naja](https://github.com/najaeda/naja)
ecosystem on the Microwatt `core` (VHDL), at Microwatt `590057a` (upstream `0a93a05`). All four are
installed from PyPI.

* **[najaeda](https://github.com/najaeda/naja)**: a Python netlist API with a VHDL frontend. It turns
  the Microwatt RTL into a netlist you can query, edit and dump.
* **[naja-scope](https://github.com/keplertech/naja-scope)**: lets you, or an AI assistant, ask
  questions of the elaborated design: what drives this signal, what is in this cone, which RTL line.
* **[kepler-formal](https://github.com/keplertech/kepler-formal)**: an equivalence checker. Sequential
  equivalence checking (SEC) proves that two versions of a design have the same outputs.
* **[naja-schematic](https://github.com/keplertech/naja-schematic)**: draws part of the netlist
  (SVG, or a browser viewer) and overlays diagnoses on it.

## Status at a glance

| Tool | Version | On Microwatt HEAD |
|---|---|---|
| najaeda | 0.8.5 | **Works.** Elaborates the core unpatched: 103,739 leaf cells, 0 errors, 7–11 s, under 350 MB |
| naja-scope | 0.3.0 | **Works.** Drivers, cones, and cell → VHDL file:line |
| naja-schematic | 0.4.0 | **Works, with a gap.** SVG drawing and diagnosis overlay; gate pins cannot be targeted ([#3](kf_issues/README.md)) |
| kepler-formal | 1.0.0 | **Cannot load HEAD.** It is tied to najaeda 0.7.33, which rejects `core_debug.vhdl` ([#1, #2](kf_issues/README.md)). On `e900a4f`, the newest commit 0.7.33 loads, the self-check proves 276/276. An injected bug gets no verdict in 30 min ([#4](kf_issues/README.md)) |

No Microwatt bug is open from this evaluation. Open tool limitations, with reproducers, are listed in
[`kf_issues/`](kf_issues/README.md).

Configuration: `core` with the generics `core_tb`/`soc` pass (`naja_configured.vhdl`), `SIM=false`,
FPU and BTC on, 64-line 2-way caches, `HAS_DMI_COUNTERS` at its default (`false`). 35 VHDL files
(`core_files.txt`). Machine: Apple M1, 8 cores, 16 GB; times are wall-clock, one job at a time.

## najaeda: elaboration

| Sources | najaeda 0.8.5 | najaeda 0.7.33 (kepler-formal's) |
|---|---|---|
| HEAD `590057a` | **103,739 leaf cells, 0 errors** | rejected: `signal initializer is neither registered nor provably redundant`, `core_debug.vhdl:10` |
| `e900a4f` | loads | loads |

Diagnostics on HEAD are informational: 93 ignored assertions, 74 ignored `report` statements and 20
ignored attributes, all simulation-only (`results/elab/590057a/diagnostics.log`).

## naja-scope

`scope_example.py` on HEAD (`results/scope_example.txt`):

```
resolve dut/dcache_0/req_nc  -> net, dcache.vhdl:435 (declaration), assigned in dcache.vhdl:935-1171
drivers: dut/dcache_0/#2139 or_2  src dcache.vhdl:1093
fanin counts: {"internal": 395, "flop": 144, "root": 1}
fanin flops: r0_dff__w154, tlb_valid_way_dff__w2, dtlb_ptes_mem, dtlb_tags_mem
```

`dcache.vhdl:1093` is `nc := r0.req.nc or perm_attr.nocache;`. The fan-in stops at the `r0` request
register and the TLB state, as the RTL says.

## kepler-formal: sequential equivalence

kepler-formal 1.0.0 is a Python API. It compares two live najaeda designs in one process, with no
CLI (`run_sec.py`). Settings are the defaults: PDR engine, dual-rail encoding, `max_k` 32.

| design1 | design2 | Result | SEC time | Peak footprint (RSS) |
|---|---|---|---|---|
| `e900a4f` | `e900a4f` (self-check) | **equivalent, 276/276 outputs proved**, 0 skipped | 237 s | 12.1 GB (4.6 GB) |
| `e900a4f` | `e900a4f` + injected bug (najaeda edit) | **no verdict after 30 min** (no counterexample, no proof) | >1800 s | |

SEC (dual-rail mode) proves the two designs never differ on an output whose value is defined (0 or 1)
in both. Registers without a reset start as X. A run peaks at about 12 GB, close to this 16 GB machine.

## The four tools together: an injected bug (not caught yet)

The flow a regression check would follow, on a known bug (`inject_bug.py`):

1. **naja-scope** finds the target: the `or_2` gate driving `req_nc` (see above).
2. **najaeda** edits a second copy of the elaborated core. The gate input fed by `perm_attr.nocache`
   is reconnected to constant 0, so cache-inhibited pages are cached. The script resolves the gate
   through the net and fails, editing nothing, if the target is missing or ambiguous.
3. **kepler-formal** compares the original and edited cores. It does **not** reach a verdict in
   30 minutes (#4). A no-verdict result is not a pass. The bug only shows once the TLB holds a
   cache-inhibited entry, so the counterexample is probably many cycles deep. Next to try: a
   shallower bug, and the other SEC engines (`k_induction`, `imc`).
4. **naja-schematic** shows the result. `schematic_diagnosis.py` turns the SEC result into
   `diagnosis_response` items. Each item is resolved by naja-scope on the viewer's design;
   unresolved names go to `unresolved.txt`, not into the payload. It also draws the gate and
   `dcache_0` (`results/schematic/e900a4f_injected/`). With no verdict there is no failing output to
   mark, so the diagnosis is one `warning` on `dut/dcache_0`. It passes the schema check, but it
   has not been checked in a browser. The gate drawing is a bare box, because its pins are unnamed
   (#3).

## Reproducing

```sh
cd keplertech
python3.14 -m venv build/venv    && build/venv/bin/pip install najaeda==0.8.5 naja-scope==0.3.0 naja-schematic==0.4.0
python3.14 -m venv build/venv-kf && build/venv-kf/bin/pip install kepler-formal==1.0.0   # pulls najaeda 0.7.33

./prepare_sources.sh                                   # HEAD -> build/src/<short hash>
build/venv/bin/python naja_load.py                     # results/elab/<short hash>/
build/venv/bin/python scope_example.py                 # naja-scope example
caffeinate -i ./sec_e900a4f.sh                         # 2 SEC runs, results/kf/e900a4f_*/
build/venv/bin/python schematic_diagnosis.py e900a4f_injected build/src/e900a4f

# interactive viewer with the diagnosis (opens a browser page)
build/venv/bin/naja-schematic --vhdl $(sed 's|^|build/src/e900a4f/|' core_files.txt) \
    naja_configured.vhdl --top naja_configured \
    --diagnosis results/schematic/e900a4f_injected/diagnosis.json --open
```

Two environments are needed because of [#1](kf_issues/README.md). Run one SEC at a time.

| Path | Content |
|---|---|
| `prepare_sources.sh [rev] [name]` | exports `rev` into `build/src/<name>` (default: short hash) |
| `core_files.txt`, `naja_configured.vhdl` | the 35 core files; the configured top |
| `naja_load.py` | najaeda elaboration: summary, hierarchy, diagnostics, Verilog and naja_if in `results/elab/` |
| `scope_example.py` | the naja-scope example |
| `run_sec.py` | kepler-formal SEC of two source trees, or of one tree against a najaeda-edited copy (`--candidate`) |
| `sec_e900a4f.sh` | the two SEC runs above |
| `inject_bug.py` | the najaeda edit for the injected-bug run |
| `schematic_diagnosis.py` | SEC result → naja-schematic diagnosis + SVG drawings |
| `kf_issues/` | open tool limitations, with reproducers |

`build/` and `results/` are generated and not tracked.
