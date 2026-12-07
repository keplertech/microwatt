# Open tool limitations found on Microwatt

Feedback for the naja / naja-scope / kepler-formal / naja-schematic sources, as of 2026-12-06 with
najaeda 0.8.5, naja-scope 0.3.0 and 0.3.1, naja-schematic 0.4.0 and 0.5.0, and kepler-formal 1.0.0
(PyPI). Only limitations that are still open are listed.

| # | Component | Finding | Repro |
|---|---|---|---|
| 1 | kepler-formal 1.0.0 (pip) | Pins `najaeda==0.7.33` and checks it at import (`ImportError: Kepler Formal was built against NajaEDA with getVersion() = 0.7.33`); kepler-formal main (`3f1648b`) still pins it. naja-scope 0.3.0 and 0.3.1 need `najaeda>=0.8.5`, naja-schematic 0.4.0 needs `>=0.8.3` and 0.5.0 needs `>=0.8.4`, so the four tools cannot share one environment: pip reports `ResolutionImpossible`. | `pip install najaeda==0.8.5 naja-scope==0.3.0 kepler-formal==1.0.0` |
| 2 | najaeda 0.7.33 (so kepler-formal 1.0.0) | Cannot load Microwatt HEAD: `signal initializer is neither registered nor provably redundant` at `core_debug.vhdl:10:1`. That location is the entity, not the offending signal. The cause is the DMI counters added by upstream 0a93a05. najaeda 0.8.5 loads HEAD. With #1, the released kepler-formal cannot check current Microwatt. | `build/venv-kf/bin/python run_sec.py self_head build/src/<HEAD> build/src/<HEAD>` |
| 3 | kepler-formal 1.0.0 | SEC of `e900a4f` against a najaeda-edited copy with a one-bit bug gives no verdict in 30 min. The bug (`inject_bug.py`) makes `req_nc` ignore the TLB `nocache` bit. The self-check proves 276/276 in ~4 min. `verify_designs` has no time limit and writes `log_file` only when it ends, so a stopped run leaves no trace of progress or partial coverage. The bug needs a cache-inhibited TLB entry to show, so the counterexample is probably deep. | `RUNS=injected ./sec_e900a4f.sh` |
| 4 | kepler-formal 1.0.0 | The Python API writes `boundary_terms.txt` and `skipped_*_pos.txt` to the current directory, not next to `log_file`, and nothing in the result points to them. Successive runs in one directory overwrite each other's reports. `run_sec.py` works around it by changing into its output directory. | any `verify_designs` call |
| 5 | naja regress/vhdl (docs) | Co-simulation against GHDL needs GHDL with the LLVM/GCC backend. On macOS the Homebrew `ghdl` cask is disabled (Gatekeeper, since 2026-09-01) and there is no GNAT to build it, so the elaboration cannot be checked by simulation here. | `brew info ghdl` |
