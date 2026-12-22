"""Add readback only to the private Linux FPGA project."""
from pathlib import Path
import shutil
src=Path('.work/net46/gateware')
d=Path('.work/usb71/gateware')
d.mkdir(parents=True,exist_ok=True)
for f in src.iterdir():
    if f.suffix in ('.v','.init','.sdc','.cst'):shutil.copyfile(f,d/f.name)
usb=Path('.work/platform/fabric/usb/tl_usb.v').resolve()
s=usb.read_text()
for old,new in [
    ('reg [7:0] rx_q = 0,','reg [7:0] tx_check = 0, rx_q = 0,'),
    ('rx_q <= rxbuf[rd_a];','rx_q <= rxbuf[rd_a];\n        tx_check <= txbuf[rd_a];'),
    ("10'b0010??????: reg_rdata <= rx_q;", """10'h010: reg_rdata <= 8'h71;
                        10'b0001??????: reg_rdata <= tx_check;
                        10'b0010??????: reg_rdata <= rx_q;""")]:
    assert s.count(old)==1
    s=s.replace(old,new)
(d/'tl_usb.v').write_text(s)
t=(src/'combined.tcl').read_text().replace('/net46/','/usb71/')
assert t.count(str(usb))==1
(d/'combined.tcl').write_text(t.replace(str(usb),'tl_usb.v'))
