# Microwatt with the naja tools

Status on 2026-12-06 of four open-source tools from the [naja](https://github.com/najaeda/naja)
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
| naja-scope | 0.3.0, 0.3.1 | **Works.** Drivers, cones, and cell → VHDL file:line. 0.3.1 also addresses the unnamed pins of gate primitives by term id ([below](#the-req_nc-gate-by-its-pins)) |
| naja-schematic | 0.4.0, 0.5.0 | **Works.** SVG drawing and diagnosis overlay. With 0.5.0 (through naja-scope 0.3.1) a gate pin can be traced and annotated by term id |
| kepler-formal | 1.0.0 | **Cannot load HEAD.** It is tied to najaeda 0.7.33, which rejects `core_debug.vhdl` ([#1, #2](kf_issues/README.md)). On `e900a4f`, the newest commit 0.7.33 loads, the self-check proves 276/276. An injected bug gets no verdict in 30 min ([#3](kf_issues/README.md)) |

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

## The req_nc gate by its pins

`req_nc_pin.py` (naja-scope 0.3.1, naja-schematic 0.5.0, najaeda 0.8.5; sources of `590057a`, the RTL at HEAD) finds the
gate from the raw naja model, without a hardcoded instance id. Net `req_nc` in `dcache` has one
leaf driver, through one `assign` cell: an `or_2` whose source is `dcache.vhdl:1093`
(`nc := r0.req.nc or perm_attr.nocache;`). Its terminals are unnamed: output term id 0, input
term id 1 (a 2-bit bus). The script addresses them with `#<id>` path segments and a separate
`bit`, as checked on a small register in [`gate_pins/`](gate_pins/REPRO.md). Saved run: `results/req_nc_pin/req_nc_pin.txt`.

| Object | Path (list) | Ids |
|---|---|---|
| gate | `["naja_configured", "dut", "dcache_0", "#2139"]` | `id_path` [0, 21, 2139] |
| output pin | `[..., "#2139", "#0"]` | term id 0, on net id 1737 (unnamed) → `assign` 2240 → `req_nc` (net id 36) |
| input bit 1 | `[..., "#2139", "#1"]`, `bit=1` | term id 1, on `r0[146]`, driven by flop `[..., "#587", "Q"]` bit 146 (`naja_dff__w154`, `dcache.vhdl:599-638`) |
| input bit 0 | `[..., "#2139", "#1"]`, `bit=0` | term id 1, on `perm_attr[3]`, driven by mux `[..., "#840", "Y"]` bit 3 (`naja_mux2__w6`, `dcache.vhdl:766-783`) |

All 16 checks pass:

* the output pin resolves by id, and the input bus without `bit` is refused (`<pin #1> is an
  unnamed bus; select a bit with bit.`);
* `get_drivers` on the output pin and on net `req_nc` both return the gate with `pin_path`
  `[..., "#2139", "#0"]`. Each input bit's driver `pin_path`/`pin_bit` resolves back to itself;
* the fan-in cone of the output pin equals that of net `req_nc`: 395 internal cells, 144 flop
  bits (as `trace_cone` counts them). Frontier flops: `#587` (`naja_dff__w154`, process `stage_0`,
  `dcache.vhdl:599-638`), `#604` (`naja_dff__w2`, process `tlb_read`, `dcache.vhdl:653-687`),
  `dtlb_ptes_mem` and `dtlb_tags_mem`;
* `show_schematic_net(..., trace=True)` and an SVG export of the gate and its fan-in trace
  (`results/req_nc_pin/req_nc_trace.svg`, 407 KB). The SVG was checked as a file, not viewed;
* the same drawing from the command line, the pin given as JSON
  (`naja-schematic render --instance '[0,21,2139]' --trace '{"id_path":[0,21,2139],"term_id":0}'`):
  `results/req_nc_pin/req_nc_trace_cli.svg`, byte-identical to the API export;
* `annotate_schematic` on the output pin pushes a `diagnosis_response` item with `id_path`
  [0, 21, 2139] and `term_id` 0, and no `bit` or `terminal`.

The ids and the `#2139` path segment are those of this elaboration. The script finds them again
on each run. Paths, ids and input connections are also in `results/req_nc_pin/req_nc_pin.json`.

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
   30 minutes (#3). A no-verdict result is not a pass. The bug only shows once the TLB holds a
   cache-inhibited entry, so the counterexample is probably many cycles deep. Next to try: a
   shallower bug, and the other SEC engines (`k_induction`, `imc`).
4. **naja-schematic** shows the result. `schematic_diagnosis.py` turns the SEC result into
   `diagnosis_response` items. Each item is resolved by naja-scope on the viewer's design;
   unresolved names go to `unresolved.txt`, not into the payload. It also draws the gate and
   `dcache_0` (`results/schematic/e900a4f_injected/`). With no verdict there is no failing output to
   mark, so the diagnosis is one `warning` on the edited pin itself: the `or_2` input bit on
   `perm_attr[3]`, found in the raw model as `inject_bug.py` finds it and named by ids
   (`id_path` [0, 21, 2136], `term_id` 1, `bit` 0; the pin is unnamed). The gate drawing shows the
   net on that pin. Run with naja-scope 0.3.1 and naja-schematic 0.5.0 (`build/venv-scope031`). The
   items pass naja-schematic's `diagnosis_response` check and the anchor is found in the design
   (`review.locate`), but it has not been checked in a browser.

## Reproducing

```sh
cd keplertech
python3.14 -m venv build/venv    && build/venv/bin/pip install najaeda==0.8.5 naja-scope==0.3.0 naja-schematic==0.4.0
python3.14 -m venv build/venv-kf && build/venv-kf/bin/pip install kepler-formal==1.0.0   # pulls najaeda 0.7.33
python3.14 -m venv build/venv-scope031 && build/venv-scope031/bin/pip install naja-scope==0.3.1 naja-schematic==0.5.0

./prepare_sources.sh                                   # HEAD -> build/src/<short hash>
build/venv/bin/python naja_load.py                     # results/elab/<short hash>/
build/venv/bin/python scope_example.py                 # naja-scope example
build/venv-scope031/bin/python req_nc_pin.py           # req_nc gate by its pins, results/req_nc_pin/
PY=build/venv-scope031/bin/python gate_pins/run.sh     # small SV/VHDL gate-pin check
caffeinate -i ./sec_e900a4f.sh                         # 2 SEC runs, results/kf/e900a4f_*/
build/venv-scope031/bin/python schematic_diagnosis.py e900a4f_injected build/src/e900a4f

# interactive viewer with the diagnosis (opens a browser page)
build/venv/bin/naja-schematic --vhdl $(sed 's|^|build/src/e900a4f/|' core_files.txt) \
    naja_configured.vhdl --top naja_configured \
    --diagnosis results/schematic/e900a4f_injected/diagnosis.json --open
```

Separate environments are needed because of [#1](kf_issues/README.md); `build/venv-scope031` holds
naja-scope 0.3.1 and naja-schematic 0.5.0 for `req_nc_pin.py`, `schematic_diagnosis.py` and the gate-pin check, without touching
`build/venv`. Run one SEC at a time.

| Path | Content |
|---|---|
| `prepare_sources.sh [rev] [name]` | exports `rev` into `build/src/<name>` (default: short hash) |
| `core_files.txt`, `naja_configured.vhdl` | the 35 core files; the configured top |
| `naja_load.py` | najaeda elaboration: summary, hierarchy, diagnostics, Verilog and naja_if in `results/elab/` |
| `scope_example.py` | the naja-scope example |
| `req_nc_pin.py` | the `req_nc` gate addressed by term id: drivers, fan-in, SVG trace, annotation |
| `gate_pins/` | the same addressing on a small SV/VHDL register (`run.sh`, `REPRO.md`) |
| `run_sec.py` | kepler-formal SEC of two source trees, or of one tree against a najaeda-edited copy (`--candidate`) |
| `sec_e900a4f.sh` | the two SEC runs above |
| `inject_bug.py` | the najaeda edit for the injected-bug run |
| `schematic_diagnosis.py` | SEC result → naja-schematic diagnosis + SVG drawings |
| `kf_issues/` | open tool limitations, with reproducers |

`build/` and `results/` are generated and not tracked.
