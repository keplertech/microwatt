# Microwatt with the naja tools

Three open-source tools from the [naja](https://github.com/najaeda/naja) ecosystem, run on the Microwatt
`core` (this repository at `f341bed3`, VHDL):

* **[najaeda](https://github.com/najaeda/naja)**: a Python netlist API with a VHDL frontend. It turns
  the Microwatt RTL into a netlist you can query, edit and dump.
* **[naja-scope](https://github.com/keplertech/naja-scope)**: lets you, or an AI assistant, ask
  questions of the elaborated design: what drives this signal, what is in this cone.
* **[kepler-formal](https://github.com/keplertech/kepler-formal)**: an equivalence checker. Sequential
  equivalence checking (SEC) proves that two versions of a design have the same outputs.

## Tool versions

* naja `391f0602` (main, with "constant port drivers in VHDL", #495), which provides najaeda 0.7.31.
* kepler-formal `a669e56` (0.5.0) with `thirdparty/naja` at `391f0602`, plus a **local patch**
  ([`kepler-formal-constructFiles.patch`](kf_issues/kf_vhdl_per_file_load/kepler-formal-constructFiles.patch)):
  without it kepler-formal 0.5.0 cannot load the core ([kepler-formal#291](https://github.com/keplertech/kepler-formal/issues/291)).
* naja-scope 0.1.20 (`e4517b9`).

## What is compared

Each kepler-formal SEC run compares two versions of the design, `design1` against `design2`:

* **self-check**: the same sources on both sides. It must prove; it shows the tools handle the whole core.
* **regression**: an upstream commit (`after`) against its parent commit (`before`), the tree just before it.

**Upstream and patched sources.** Upstream Microwatt does not elaborate in naja (see Notes), so every
result below, except the "upstream elaboration" line, uses the **patched** sources: upstream plus
the one-line move in [`patches/dcache-nc-order.patch`](patches/dcache-nc-order.patch) (`nc` assigned
before it is read in `dcache.vhdl`). In a regression run both `before` and `after` get the same patch,
so the only difference between them is the upstream commit. The repository checkout is never
modified; sources are exported into `build/src/`.

Configuration: `core` with the generics `core_tb`/`soc` pass (`naja_configured.vhdl`), `SIM=false`,
FPU and BTC on, 64-line 2-way caches. 35 VHDL files (`core_files.txt`).

## Results

Apple M1, 8 cores, 16 GB. Times are wall-clock, one job at a time.

| | Result |
|---|---|
| najaeda elaboration, **upstream** | rejected: `variable read before definite assignment: nc` (`dcache.vhdl:1094`) |
| najaeda elaboration, patched | 103,858 leaf cells, 0 errors, 14.3 s, 531 MB |
| kepler-formal self-check SEC, patched | **276/276 outputs proved**, 0 skipped, 203 s, 5.1 GB RSS (12 GB peak footprint) |

## A regression flow for Microwatt

1. **Elaborate** with najaeda (`naja_load.py`).
2. **Check the elaboration** by co-simulation against GHDL (naja's `regress/vhdl`). **Not done**: GHDL
   is not installed here (see Notes).
3. **Prove** with kepler-formal (`regress_demo.sh <commit>`): `before` against `before` and `after`
   against `after` (controls, must prove), then `before` against `after`.
4. **Explain** a difference with naja-scope: drivers, cones, and RTL file:line (not yet for VHDL).

Upstream commit `6081646` (loadstore1: fix reading PIDR/PTCR via the debug interface, `dmi_dout`)
against its parent `efd0571` (merge of PR #461), patched sources on both sides:

| design1 | design2 | Result |
|---|---|---|
| `efd0571` (before) | `efd0571` (before) | 276/276 proved, 203 s |
| `6081646` (after) | `6081646` (after) | 276/276 proved, 192 s |
| `efd0571` (before) | `6081646` (after) | **no result after 44 min** (no proof, no counterexample), stopped by hand |

**No regression has been detected yet.** Two more bug-fix commits are scripted but not run:
`41e341f` (icache: clear fetch-failed flag on flush) and `84eebf5` (execute1: SRR0 set 4 too high).

### naja-scope example

```sh
cd <naja-scope>/src && PYTHONPATH=.:$PYTHONPATH python3.14 <keplertech>/scope_example.py <keplertech>
```

```
drivers of naja_configured.dut.dcache_0.req_nc
  naja_configured.dut.dcache_0.#2129 or_2 src: -
  get_source: {"error": "No source range known for this object.", ...}
fanin cone: {"internal": 103, "flop": 4, "root": 1}
fanin flops: 4
  naja_configured.dut.dcache_0.#584 r0_dff__w154
  naja_configured.dut.dcache_0.#598 tlb_pte_way_dff__w128
  naja_configured.dut.dcache_0.#600 tlb_tag_way_dff__w96
  naja_configured.dut.dcache_0.#601 tlb_valid_way_dff__w2
```

`req_nc` is the OR of `r0.req.nc` and the TLB's `nocache` attribute, fed by the `r0` and TLB registers,
which matches `dcache.vhdl`. The cell cannot be mapped to its VHDL line: naja records no source
locations for VHDL ([`kf_issues/` #3](kf_issues/README.md)).

## Notes

* **What "proved" means:** SEC (default dual-rail mode) proves the two designs never differ on an output
  whose value is defined (0 or 1) in both. Registers without a reset start as X.
* **The `nc` patch.** Upstream `dcache.vhdl` (since `9645ab6`) reads the process variable `nc` at line
  1094 before assigning it at line 1112; in VHDL simulation that read returns the value from the
  previous process run. naja rejects it. Whether simulation and synthesis really disagree on upstream
  has **not** been shown (needs GHDL).
* **No co-simulation yet**, so the elaboration itself is not independently checked. On macOS the
  Homebrew `ghdl` cask is disabled and there is no GNAT to build it.
* **Memory:** a SEC run peaks at 12 GB, close to this 16 GB machine.
* Every limitation found is logged, with reproducers, in [`kf_issues/`](kf_issues/README.md).

## Reproducing

The tools listed under Tool versions, built from source (Release, C++20, Python 3.14 for the
najaeda module):

```sh
# naja
git -C <naja> checkout 391f0602 && git -C <naja> submodule update --init --recursive
cmake -S <naja> -B <naja-build> -DCMAKE_BUILD_TYPE=Release -DPython3_EXECUTABLE=$(which python3.14)
cmake --build <naja-build> -j8

# kepler-formal
git -C <kf> checkout a669e56 && git -C <kf> apply <keplertech>/kf_issues/kf_vhdl_per_file_load/kepler-formal-constructFiles.patch
git -C <kf>/thirdparty/naja checkout 391f0602 && git -C <kf>/thirdparty/naja submodule update --init --recursive
cmake -S <kf> -B <kf>/build -DCMAKE_BUILD_TYPE=Release && cmake --build <kf>/build -j8

# environment
export PYTHONPATH=<naja-build>/src/nl/python/naja_wrapping:<naja>/src/najaeda:<naja>/regress/vhdl
export KF=<kf>/build/src/bin/kepler-formal

cd keplertech
./prepare_sources.sh                  # build/src/{upstream,patched} from HEAD
python3.14 naja_load.py upstream      # expected: rejected on nc
python3.14 naja_load.py patched       # results/elab/patched/
./run_sec.sh self build/src/patched build/src/patched    # self-check SEC, results/kf/self/
./regress_demo.sh 6081646             # 3 SEC runs, results/kf/6081646_*/
```

Run one SEC at a time (each needs up to 12 GB), and keep the machine awake (`caffeinate -i` on macOS).

| Path | Content |
|---|---|
| `patches/dcache-nc-order.patch` | the only source change: `nc` assigned before it is read |
| `prepare_sources.sh [rev] [name]` | exports `rev` into `build/src/[name/]upstream` and `.../patched` |
| `core_files.txt`, `naja_configured.vhdl` | the 35 core files in dependency order; the configured top |
| `naja_load.py` | najaeda elaboration, writes summary, hierarchy, diagnostics and Verilog to `results/elab/` |
| `run_sec.sh`, `regress_demo.sh` | kepler-formal SEC wrapper and the before/after demo, results in `results/kf/` |
| `scope_example.py` | the naja-scope example above |
| `kf_issues/` | tool limitations, one reproducer per directory |

`build/` and `results/` are generated and not tracked.
