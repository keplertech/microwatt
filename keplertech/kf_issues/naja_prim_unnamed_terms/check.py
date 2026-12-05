"""The 2-input gate naja builds for `a and b` has unnamed terminals, so no pin of it
can be named: naja-scope term paths, naja-schematic --net/--trace and
diagnosis_response items all need a terminal name. Same register in SV and VHDL.
Needs naja-scope >= 0.3 and najaeda (pip)."""
import os, subprocess, sys
from naja_scope import api
from najaeda import naja

HERE = os.path.dirname(os.path.abspath(__file__))
for lang, load, top in (("systemverilog", lambda: api.load_systemverilog(files=[os.path.join(HERE, "reg.sv")], top="reg_sv"), "reg_sv"),
                        ("vhdl", lambda: api.load_vhdl([os.path.join(HERE, "reg.vhdl")], top="reg"), "reg")):
    api.reset_universe()
    load()
    for cell in api.get_hierarchy(depth=1)["root"]["children"]:
        if cell["model"] != "and_2":
            continue
        inst = [i for i in naja.NLUniverse.get().getTopDesign().getInstances()
                if (i.getName() or f"#{i.getID()}") == cell["name"]][0]
        names = [t.getName() for t in inst.getModel().getTerms()]
        print(f"{lang:13} {cell['name']} and_2 terminal names: {names}")
        try:
            api.resolve([top, cell["name"], names[0] or "?"], kind="term")
            print(f"{lang:13}   resolve(term): ok")
        except Exception as e:
            print(f"{lang:13}   resolve(term): {e}")
