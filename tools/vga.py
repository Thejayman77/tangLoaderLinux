"""Generate a temporary 640x480 trial from the CP17 interactive gateware."""
import sys, shutil
from pathlib import Path
place=int(sys.argv[1])
src=Path('.work/term-3/gateware').resolve()
out=Path(f'.work/term-dual-{place}/gateware').resolve()
out.mkdir(exist_ok=True,parents=True)
for path in [*src.glob('*.init'),*src.glob('*.v')]:
    shutil.copy(path,out)
def edit(name,changes):
    data=(src/name).read_text()
    for a,b in changes:
        assert a in data,a
        data=data.replace(a,b)
    (out/name).write_text(data)
edit('combined.tcl',[(str(src),str(out)),('place_option 3',f'place_option {place}')])
edit('term.sdc',[('32 -divide_by 15','14 -divide_by 15')])
# Retain the baseline system PLL and all its 48 MHz consumers including USB.
top=(src/'top.v').read_text()
base=top[top.index('rPLL #('):top.index('CLKDIV #(')]
system=base.replace('.CLKOUT(sclk)', '.CLKOUT()').replace('.LOCK(lock)', '.LOCK(system_locked)')
pixel=(base.replace('FBDIV_SEL(31)','FBDIV_SEL(55)').replace('DYN_SDIV_SEL(6)','DYN_SDIV_SEL(4)')
       .replace(') pll (',') vpll (').replace('.CLKOUT(sclk)', '.CLKOUT()')
       .replace('.CLKOUTD(clk48)', '.CLKOUTD(sclk)').replace('.LOCK(lock)', '.LOCK(video_locked)'))
edit('top.v',[
 (base, 'wire system_locked, video_locked;\n    assign lock = system_locked && video_locked;\n    '+system+pixel),
 ('terminal term(', 'terminal #(.COLS(80),.ROWS(30)) term('),
 ('tl_osd overlay','tl_osd #(.X0(64),.Y0(16),.YB(464)) overlay'),
 ('tick==1199','tick==524'),('x==1535','x==799'),('y==639','y==524'),('y2<512','y2<480'),
 ('(y2==602 && x2>=1184) || (y2>=603 && y2<608) || (y2==608 && x2<1184)','!(y2>=490 && y2<492)'),
 ('.H_TOTAL(1536), .V_TOTAL(640)', '.H_ACTIVE(640), .H_TOTAL(800), .V_ACTIVE(480), .V_TOTAL(525), .PIXEL_HZ(25200000.0)'),
 ('x2<1024 && y2<600','x2<640 && y2<480'),('x2>=1184 && x2<1320','x2>=656 && x2<752')])
# The serializer clock now uses CLKOUTD. Keep the common reset within
# the recovery/removal window at both corners. Check all four pins after P&R.
video=Path('.work/platform/fabric/video').resolve()
tcl=(video/'hdmi_audio.tcl').read_text().replace('[file dirname [info script]]',str(video))
(out/'vga.tcl').write_text(tcl.replace('$video/gw_hdmi_tx.sv','vga_tx.sv'))
p=out/'combined.tcl'
p.write_text(p.read_text().replace(str(video/'hdmi_audio.tcl'),'vga.tcl'))
tx=(video/'gw_hdmi_tx.sv').read_text()
buf="LUT1 #(.INIT(2'b10))"
path='wire [4:0] extension;\n    '+buf+' rst_buf_d(.I0(reset_c), .F(extension[0]));'
for i in range(5):
    dest=f'extension[{i+1}]' if i<4 else 'lane_reset'
    path+=f'\n    {buf} vga_delay_{i}(.I0(extension[{i}]), .F({dest}));'
assert 'rst_buf_d(.I0(reset_c), .F(lane_reset));' in tx
(out/'vga_tx.sv').write_text(tx.replace(buf+' rst_buf_d(.I0(reset_c), .F(lane_reset));',path))
