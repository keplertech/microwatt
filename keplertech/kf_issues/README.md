# Tool limitations found on Microwatt

Feedback for the naja / naja-scope / kepler-formal sources. One line per finding; details and a
self-contained reproducer in the linked directory where there is one.

| # | Component | Finding | Status | Repro |
|---|---|---|---|---|
| 1 | kepler-formal 0.5.0 | `-vhdl` loads one file per `constructFile` call: needs dependency-ordered files, and an entity whose generics all have defaults (`cache_ram`) is elaborated with the defaults, not the parent's actuals → "null or oversized hardware array". Blocks Microwatt entirely. | Reported: [kepler-formal#291](https://github.com/keplertech/kepler-formal/issues/291); fix tested locally (`constructFiles`) | [`kf_vhdl_per_file_load/`](kf_vhdl_per_file_load/REPRO.md) |
| 2 | kepler-formal 0.5.0 | Bundled naja `538d3f72` predates naja's Microwatt work (`f2285602`, #492). With fix 1 alone it is untested on the full core; we rebuilt on naja main. | Open: bump `thirdparty/naja` | (see #1 logs) |
| 3 | naja VHDL frontend | No source locations are recorded for VHDL cells/nets, so naja-scope `get_source` returns "No source range known" on every Microwatt cell. | Open | [`naja_vhdl_no_source_loc/`](naja_vhdl_no_source_loc/REPRO.md) |
| 4 | naja VHDL frontend | A process variable read before assignment (upstream `dcache.vhdl:1094`, `nc`) is rejected: "variable read before definite assignment". Clear diagnostic, and arguably right (see main README); noted so the behaviour is documented. | By design (to confirm with naja) | `naja_load.py upstream` |
| 5 | naja regress/vhdl (docs) | README asks for GHDL with the LLVM/GCC backend; on macOS the Homebrew `ghdl` cask is disabled (Gatekeeper, since 2026-09-01) and Homebrew has no GNAT to build it, so the install path is unclear. | Open | — |
| 6 | naja VHDL frontend + DNL | A VHDL entity whose outputs are only constants has no instances (output net typed `Assign1`); DNL treats it as a leaf, so kepler-formal reports it opaque. Microwatt `nonrandom.vhdl` → 203/276 core outputs skipped. SV builds `assign` cells and is fine. | **Fixed** in naja `391f0602` (#495): repro 8/8, core self-check 276/276 |  [`kf_constant_only_instance/`](kf_constant_only_instance/REPRO.md) |
| 7 | kepler-formal 0.5.0 | On naja `391f0602`, SEC of upstream `6081646` (loadstore1 debug fix) against its parent gives no result after 44 min (no proof, no counterexample, nothing logged after loading), while each self-check proves in ~200 s. | Open (no reproducer yet) | `regress_demo.sh 6081646` |
