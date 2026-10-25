"""Ask naja-scope for the source line of every leaf cell, for the same register
written in SystemVerilog and in VHDL. Run from naja-scope's src/ with najaeda on PYTHONPATH."""
import os
from naja_scope import api

HERE = os.path.dirname(os.path.abspath(__file__))
for lang, load, top in (("systemverilog", lambda: api.load_systemverilog(files=[os.path.join(HERE, "reg.sv")], top="reg_sv"), "reg_sv"),
                        ("vhdl", lambda: api.load_vhdl([os.path.join(HERE, "reg.vhdl")], top="reg"), "reg")):
    api.reset_universe()
    load()
    for cell in api.get_hierarchy(depth=1)["root"]["children"]:
        src = api.get_source(top + "." + cell["name"], context_lines=0)
        where = src.get("error") or f"{os.path.basename(src.get('file', '?'))}:{src.get('start', '?')}"
        print(f"{lang:13} {cell['name']:6} {cell['model']:16} -> {where}")
