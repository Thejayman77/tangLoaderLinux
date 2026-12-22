"""Layer the packet subwindow over the verified lite43 top, in a private build."""
from pathlib import Path
import shutil
src=Path('.work/lite43/gateware')
d=Path('.work/net46/gateware')
d.mkdir(parents=True,exist_ok=True)
for f in src.iterdir():
 if f.suffix in ('.v','.init','.sdc','.cst'):shutil.copyfile(f,d/f.name)
t=(src/'combined.tcl').read_text().replace('/lite43/','/net46/')
(d/'combined.tcl').write_text(t.replace('add_file top.v','add_file ../../../rtl/net_port.sv\nadd_file ../../../rtl/net_window.sv\nadd_file top.v'))
s=(src/'top.v').read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
edit('wire sys_reset;','')
edit('card_session card(','''// Linux network window. Host CREG 7000..75db and 7800..7802,
 // stream 700000..700fff after verified launch. No access during loading.
wire sys_reset,net_hit,disk_cyc,disk_ack;
wire [7:0] net_rd;
wire [31:0] disk_data;
net_window network(clk48,sys_reset || rst48,load_status[0] && card_grant && session_flags[0],
 card_cyc,card_stb,card_we,card_sel,card_addr,card_wdata,disk_cyc,disk_ack,disk_data,
 card_ack,card_rdata,wr && stream_ready,addr,data,req,we,ca,wd,net_hit,net_rd);
card_session card(''')
edit('.cyc(card_cyc)', '.cyc(disk_cyc)')
edit('.ack(card_ack),.rdata(card_rdata)', '.ack(disk_ack),.rdata(disk_data)')
edit('rd = id_hit ?', 'rd = net_hit ? net_rd : id_hit ?')
edit('mb_hit|id_hit)', 'mb_hit|id_hit|net_hit)')
(d/'top.v').write_text(s)
