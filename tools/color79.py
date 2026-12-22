"""Apply the terminal changes to the same routed CP77 sources as Unit 1."""
from pathlib import Path
import shutil

src=Path('.work/usb77/gateware')
d=Path('.work/color79/gateware')
d.mkdir(parents=True,exist_ok=True)
for f in src.iterdir():
    if f.suffix in ('.v','.sdc','.cst','.init'): shutil.copyfile(f,d/f.name)
t=(src/'top.v').read_text()
def replace(old,new):
    global t
    assert t.count(old)==1,old
    t=t.replace(old,new)
replace('wire [7:0] value;', 'wire [7:0] value,attr;')
replace('.value(value),','.value(value),.attr(attr),')
replace('reg [7:0] cells','reg [15:0] cells')
replace('cells[cell_addr]<=value;', 'cells[cell_addr]<={attr,value};')
replace('reg [7:0] ch, row;', 'reg [7:0] ch, row, ink1, ink2;')
replace('ch <= cells[','ink2<=ink1;\n    {ink1,ch} <= cells[')
replace('wire [23:0] rgb =','''wire [3:0] pen = y2>=512 ? 4'd0 : (row[~x2[2:0]] ^ caret) ? ink2[3:0] : ink2[7:4];
wire [11:0] shade;
ansi_palette palette(pen,shade);
wire [23:0] paper = {{2{shade[11:8]}},{2{shade[7:4]}},{2{shade[3:0]}}};
wire [23:0] rgb =''')
replace("(y2<512 && (row[~x2[2:0]] ^ caret)) ? (opt2[2]?24'h777777:24'hffffff) : 24'h061020;",
        "opt2[2] ? {1'b0,paper[23:17],1'b0,paper[15:9],1'b0,paper[7:1]} : paper;")
(d/'top.v').write_text(t)
(d/'defines.v').write_text((src/'defines.v').read_text()+'\n`define TL_COLOR 1\n')
tcl=(src/'combined.tcl').read_text().replace('/usb77/','/color79/').replace('add_file top.v','add_file ../../../rtl/ansi_palette.v\nadd_file top.v')
(d/'combined.tcl').write_text(tcl)
