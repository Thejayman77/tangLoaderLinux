"""Check routed resources and the pad-to-DFI mapping in the synthesis netlist."""
from pathlib import Path
import re, sys
root = Path(sys.argv[1] if len(sys.argv)>1 else ".work/stream/gateware/impl")
net = (root/"gwsynthesis/project.vg").read_text()
area = (root/"pnr/project.rpt.txt").read_text()
cells = re.findall(r'^module sdr_bit(?:_\d+)? \(.*?^endmodule', net, re.M|re.S)
assert len(cells)==32, len(cells)
bits=set()
for cell in cells:
    pad=re.search(r'\.IO\(IO_sdram_dq\[(\d+)\]\)',cell)
    assert pad and f"_dfi_p0_rddata[{pad[1]}]" in cell
    bits.add(int(pad[1]))
    compact=''.join(cell.split())
    assert 'IOBUFpad(.O(di)' in compact
    assert 'IODELAYdelay_cell(.DO(delayed)' in compact
    assert '.DI(di),.SDTAP(tap[1]),.VALUE(tap[0]),.SETN(GND)' in compact
    assert 'delay_cell.C_STATIC_DLY=0;' in compact
    assert 'IDDRcapture(.Q0(early),.Q1(normal),.D(delayed),.CLK(clk48)' in compact
    lut=re.search(r'LUT3\w+\(.F\(\w+_dfi_p0_rddata\[\d+\]\),(.+?)\);defparam\w+.INIT=8\'h(\w+);',compact)
    assert lut and lut.groups() in [
        ('.I0(early),.I1(normal),.I2(tap[2])','AC'),
        ('.I0(normal),.I1(early),.I2(tap[2])','CA')],pad[1]
assert bits==set(range(32))
for unit in ('IDDR','IODELAY'):
    assert re.search(r'--'+unit+r'\s+\| 32\b',area)
print("PASS DQ0..31 -> IODELAY -> IDDR -> matching DFI bits. Default Q1, optional Q0.")
print("PASS routed 32 IDDR and 32 IODELAY")
