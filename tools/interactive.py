"""Build from pinned history sources. --watch retains the extra event recorder."""
from pathlib import Path
from split import split
import sys,shutil
place=int(sys.argv[1])
watch='--watch' in sys.argv
src=Path('.work/'+('bytes-3' if watch else 'history-3')+'/gateware').resolve()
variant='term-watch' if watch else 'term'
out=Path(f'.work/{variant}-{place}/gateware').resolve()
out.mkdir(parents=True,exist_ok=True)
for path in [*src.glob('*.init'),src/'defines.v']:shutil.copy(path,out)
for f in [*src.glob('Vex*.v'),src/'sipeed_tang_nano_20k.v',src/'top.v']:
    s=f.read_text()
    if f.name=='top.v':
        s=s.replace('// Keyboard and text are still fit probes. Never program this build.','// Interactive SRAM trial. Ctrl bit 1 pauses decode and CLINT.')
        s=s.replace('.hist_req(req),','.pause_guest(ctrl[1]),.hist_req(req),')
        s=s.replace('wire stream_ready, la;', '''wire tx_valid,tx_ready,rx_valid,f12;
wire [7:0] rx;
wire [15:0] dropped,stalls;
assign valid=tx_valid && tx_ready;
reg term_hit;
reg [7:0] stats;
always @(posedge clk48)begin
 term_hit<=req && !we && ca[15:2]==14'h32c;
 case(ca[1:0])
 0:stats<=dropped[7:0];1:stats<=dropped[15:8];
 2:stats<=stalls[7:0];3:stats<=stalls[15:8];
 endcase
end
wire stream_ready, la;''').replace('wire [7:0] rd = ','wire [7:0] rd = term_hit ? stats : ')
        s=s.replace(".tx_valid(valid), .tx_ready(1'b1)",".tx_valid(tx_valid), .tx_ready(tx_ready)").replace('.rx_data(keys[23:16]), .rx_valid(key_stb)', '.rx_data(rx), .rx_valid(rx_valid)')
        s=s.replace("jp1 | (pad1 & 16'h8000)","jp1 | {f12,15'b0}").replace("jp2 | (pad2 & 16'h8000)","jp2")
        s=s[:s.index('// 128 x 32')]+'''keyboard kb(.clk(clk48),.reset(sys_reset),.hidden(|ctrl[2:1]),.keys(keys),.strobe(key_stb),
 .f12(f12),.valid(rx_valid),.ready(ready),.data(rx),.dropped(dropped));
wire [17:0] view,visible;
wire [7:0] value;
wire [11:0] cell_addr;
wire write_cell;
terminal term(.clk(clk48),.reset(sys_reset),.valid(tx_valid),.ready(tx_ready),.ch(tx),
 .write(write_cell),.addr(cell_addr),.value(value),.view(view),.stalls(stalls));
term_view bridge(.clk(clk48),.pclk(pclk),.view(view),.visible(visible));
reg [7:0] cells [0:4095];
reg [7:0] font [0:4095];
initial $readmemh(`TL_FONT_HEX, font);
always @(posedge clk48) if(write_cell) cells[cell_addr]<=value;
reg caret,caret1;
'''+s[s.index('reg [10:0] x=0'):]
        s=s.replace('ch <= cells[{y[8:4],x[9:3]}];','''ch <= cells[{(visible[16:12]+y[8:4]),x[9:3]}];
    caret1<=visible[17] && visible[11:0]=={y[8:4],x[9:3]} && y[3:1]==7;
    caret<=caret1;''').replace("row[~x2[2:0]]) ? 24'hffffff","(row[~x2[2:0]] ^ caret)) ? (opt2[2]?24'h777777:24'hffffff)")
    else:
        s=s.replace('input wire hist_req,','input wire pause_guest,input wire hist_req,').replace('.hist_req(hist_req),','.pause_guest(pause_guest),.hist_req(hist_req),')
        if f.name.startswith('Vex'):
            # Do not add a control port to the optional DataCache watch taps.
            if watch:
                i=s.index('  DataCache dataCache_1 (')
                j=s.index(');',i)
                s=s[:i]+s[i:j].replace('.pause_guest(pause_guest),','')+s[j:]
            assert s.count("decode_arbitration_haltByOther = 1'b0;")==1
            s=s.replace("decode_arbitration_haltByOther = 1'b0;","decode_arbitration_haltByOther = pause_guest;")
            assert s.count(".io_stop                             (1'b0")==1
            s=s.replace(".io_stop                             (1'b0",".io_stop                             (pause_guest")
        elif 'boot_sram boot_bytes' not in s:
            assert not (src/'sipeed_tang_nano_20k_sram.init').read_bytes()
            s=split(s)
    (out/f.name).write_text(s)
t=(src/'combined.tcl').read_text().replace(str(src),str(out))
t=t.replace('set_option -place_option 3','add_file ../../../rtl/terminal.v\nadd_file ../../../rtl/keyboard.v\nset_option -place_option '+str(place))
t=t.replace('../../../rtl/fit.sdc','term.sdc')
(out/'term.sdc').write_text(Path('rtl/fit.sdc').read_text()+'set_false_path -to [get_pins {bridge/req_meta_s0/D bridge/ack_meta_s0/D bridge/visible_*_s0/D}]\n')
(out/'combined.tcl').write_text(t)
