from pathlib import Path
import shutil,sys
src=Path('.work/net46/gateware')
d=Path('.work/console49/gateware')
d.mkdir(parents=True,exist_ok=True)
for f in src.iterdir():
 if f.suffix in ('.v','.init','.sdc','.cst'):shutil.copyfile(f,d/f.name)
t=(src/'combined.tcl').read_text().replace('/net46/','/console49/')
(d/'combined.tcl').write_text(t.replace('add_file top.v','add_file ../../../rtl/dev_console.sv\nadd_file top.v').replace('place_option 1','place_option '+sys.argv[1]))
s=(src/'top.v').read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
edit('wire [7:0] rd = net_hit ?', '''wire dev_hit,k_valid,k_ready;
wire [7:0] dev_rd,k_data;
dev_console dev(clk48,sys_reset || rst48,load_status[0] && card_grant && (session_flags & 8'hbf)==1 &&
 !safe_hold && !(|ctrl[2:1]) && !f12,keys,key_stb,k_data,k_valid,k_ready,ready,rx,rx_valid,
 valid,tx,req,we,ca,wd,dev_hit,dev_rd);
wire [7:0] rd = dev_hit ? dev_rd : net_hit ?''')
edit('id_hit|net_hit)','id_hit|net_hit|dev_hit)')
edit('.valid(rx_valid),.ready(ready),.data(rx)', '.valid(k_valid),.ready(k_ready),.data(k_data)')
(d/'top.v').write_text(s)
