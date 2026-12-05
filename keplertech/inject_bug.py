"""Candidate edit for the najaeda -> kepler-formal demo (run_sec.py --candidate).

Injects a known bug into the elaborated core: dcache's req_nc ignores the TLB
nocache attribute. In dcache.vhdl, `nc := r0.req.nc or perm_attr.nocache`
becomes `nc := r0.req.nc or '0'`, at netlist level: the or_2 input bit fed by
perm_attr[3] is reconnected to a constant-0 net.

Targets are resolved structurally (net name -> driver chain); the edit fails if
the chain or the bit is missing or ambiguous. Returns the edit-log record.
"""
from najaeda import netlist


def _drivers(net):
    return [t for t in net.get_inst_terms() if t.is_output()]


def _one(items, what):
    if len(items) != 1:
        raise RuntimeError(f"expected exactly one {what}, found {len(items)}")
    return items[0]


def edit(top):
    dcache = top.get_child_instance("dut").get_child_instance("dcache_0")
    req_nc = dcache.get_net("req_nc")
    if req_nc is None:
        raise RuntimeError("dut/dcache_0/req_nc not found")
    cell = _one(_drivers(req_nc), "driver of req_nc").get_instance()
    if cell.get_model_name() == "assign":   # VHDL signal <= variable copy
        in_net = _one(list(cell.get_input_terms()), "assign input").get_upper_net()
        cell = _one(_drivers(in_net), "driver of the assign input").get_instance()
    if cell.get_model_name() != "or_2":
        raise RuntimeError(f"req_nc is driven by {cell.get_model_name()}, expected or_2")
    hits = []
    for term in cell.get_input_terms():
        for bit in term.get_bits():
            n = bit.get_upper_net()
            # a bus-bit net is named after its bus ("perm_attr"); str() adds the bit
            if n is not None and n.get_name().split("[")[0] == "perm_attr":
                hits.append((bit, str(n)))
    bit, before = _one(hits, "or_2 input bit on perm_attr")
    zero = dcache.create_net("kt_injected_zero")
    zero.set_type(netlist.Net.Type.ASSIGN0)
    bit.disconnect_upper_net()
    bit.connect_upper_net(zero)
    src = cell.get_source_range() if cell.has_source_references() else None
    return {
        "attempt": "inject-req_nc-nocache-0",
        "target": "dut/dcache_0 or_2 driving req_nc"
                  + (f" ({src.file.split('/')[-1]}:{src.line})" if src else ""),
        "pin_bit": f"{term.get_name() or '<unnamed>'}[{bit.get_bit_number()}]",
        "before": before,
        "after": "kt_injected_zero (constant 0)",
        "intent": "known bug: req_nc ignores the TLB nocache attribute; SEC must NOT prove",
    }
