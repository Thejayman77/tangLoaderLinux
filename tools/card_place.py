"""Offline placement from the verified interactive baseline, IRQ 3."""
import shutil,sys
from pathlib import Path
place=int(sys.argv[1])
src=Path('.work/term-3/gateware').resolve()
pilot='--session' in sys.argv
prefix='session40' if pilot else 'card'
out=Path(f'.work/{prefix}-{place}/gateware').resolve()
out.mkdir(parents=True,exist_ok=True)
for f in [*src.glob('*.init'),*src.glob('Vex*.v'),src/'defines.v',src/'term.sdc']:
    shutil.copy(f,out)
def once(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
soc='sipeed_tang_nano_20k.v'
s=(src/soc).read_text()
once('  input wire pause_guest,','''  input wire card_irq, card_ack,input wire [31:0] card_rdata,
  output wire card_cyc,card_stb,card_we,output wire [3:0] card_sel,
  output wire [9:2] card_addr,output wire [31:0] card_wdata,
  input wire pause_guest,''')
once('soc_probe_interrupt[2] =','soc_probe_interrupt[3] = card_irq;\n    soc_probe_interrupt[2] =')
once('assign shared_cyc = rhs_self3;',"""wire card_decode = soc_probe_pbus_adr[29:8]==22'h3c0020;
assign card_cyc = card_decode && soc_probe_pbus_cyc;
assign card_stb = soc_probe_pbus_stb;
assign card_we = soc_probe_pbus_we;
assign card_sel = soc_probe_pbus_sel;
assign card_addr = soc_probe_pbus_adr[7:0];
assign card_wdata = soc_probe_pbus_dat_w;
assign shared_cyc = rhs_self3 && !card_decode;""")
once('assign shared_stb = rhs_self4;', 'assign shared_stb = rhs_self4 && !card_decode;')
once('pbus_dat_r = shared_dat_r;', 'pbus_dat_r = card_decode ? card_rdata : shared_dat_r;')
once('pbus_ack = (shared_ack', 'pbus_ack = card_decode ? card_ack : (shared_ack')
once('pbus_err = (shared_err', 'pbus_err = !card_decode && (shared_err')
if pilot:
    # Both LiteX reset bits must leave the SoC before reaching the CPU.
    once('assign guest_reboot = soc_probe_soc_rst;', 'assign guest_reboot = soc_probe_reset;')
    once('.debugCd_external_reset ((sys_rst | soc_probe_reset))','.debugCd_external_reset (sys_rst)')
    assert s.count('soc_probe_reset;')==2 and s.count('soc_probe_reset ')==1
(out/soc).write_text(s)
s=(src/'top.v').read_text()
once('wire [7:0] rd = ','''wire card_irq,card_ack,card_cyc,card_stb,card_we;
wire [3:0] card_sel;
wire [9:2] card_addr;
wire [31:0] card_rdata,card_wdata,card_base,card_sectors;
wire [127:0] card_cid;
wire sh_clk,sh_mosi,sh_cs,sh_idle,sh_block,sh_close;
wire host_owns,card_grant,card_reject,card_cfg,hc,cid_ok,sd_hit,write_seal,card_draining;
wire [7:0] sd_rd;
card_setup setup_sd(clk48,rst48,ctrl[0],host_owns,card_grant,card_reject,
 req,we,ca,wd,sd_hit,sd_rd,card_cfg,hc,cid_ok,card_base,card_sectors,card_cid,write_seal,card_draining);
card_port card(.draining(card_draining),.write_seal(write_seal),.clk(clk48),.reset(rst48),.cyc(card_cyc),.stb(card_stb),.we(card_we),
 .sel(card_sel),.addr(card_addr),.wdata(card_wdata),.ack(card_ack),.rdata(card_rdata),
 .hold(ctrl[0]),.committed(load_status[0]),.configure(card_cfg),.high_capacity(hc),
 .base(card_base),.sectors(card_sectors),.cid(card_cid),.cid_verified(cid_ok),
 .shell_idle(sh_idle),.shell_cs_n(sh_cs),.shell_sck(sh_clk),.shell_mosi(sh_mosi),
 .miso(sd_dat0),.block_shell(sh_block),.closing(sh_close),.granted(card_grant),
 .rejected(card_reject),.cs_n(sd_dat3),.sck(sd_clk),.mosi(sd_cmd),
 .irq(card_irq),.host_owns(host_owns));
wire [7:0] rd = sd_hit ? sd_rd : ''')
once('.pause_guest(ctrl[1])','''.card_irq(card_irq),.card_ack(card_ack),.card_rdata(card_rdata),
.card_cyc(card_cyc),.card_stb(card_stb),.card_we(card_we),.card_sel(card_sel),
.card_addr(card_addr),.card_wdata(card_wdata),.pause_guest(ctrl[1])''')
once('.sd_clk(sd_clk), .sd_mosi(sd_cmd), .sd_cs_n(sd_dat3)', '''.sd_block(sh_block),.sd_closing(sh_close),.sd_idle(sh_idle),
    .sd_clk(sh_clk), .sd_mosi(sh_mosi), .sd_cs_n(sh_cs)''')
once('.creg_ack(ua|oa|la|da)', '.creg_ack(ua|oa|la|da|sd_hit)')
if pilot:
    once('wire guest_reboot,reboot_pending,run,dvi;', """wire guest_reboot,reboot_pending,run,dvi;
wire raw_reset,safe_hold,mb_hit,save,cancel;
wire [18:0] check_report; wire [15:0] completed,read_completed;
wire [127:0] pinned_cid;
wire id_hit,id_ok,sd_released;
wire [7:0] id_rd;
wire [7:0] mb_rd,session_flags,generation;
card_mailbox mailbox_sd(clk48,rst48,req,we,ca,wd,session_flags,generation,completed,read_completed,check_report,mb_hit,mb_rd,save,cancel);""")
    assert s.count('ctrl[0]')==7
    s=s.replace('ctrl[0]','safe_hold')
    once('ctrl[2:0]', 'ctrl[2:1],safe_hold')
    once('card_setup setup_sd','card_setup #(.ENABLE_RW(1)) setup_sd')
    once('card_setup #', '''card_identity session_id(clk48,rst48,safe_hold,host_owns,card_cfg,write_seal,sd_released,
 req,we,ca,wd,pinned_cid,id_ok,id_hit,id_rd);
card_setup #''')
    once('.high_capacity(hc)', '.high_capacity(hc && id_ok)')
    once('card_port card(',"""card_session card(.released(sd_released),.pinned_cid(pinned_cid),.save(save),.cancel(cancel),.guest_reset_request(raw_reset),
 .safe_hold(safe_hold),.safe_reset(guest_reboot),.flags(session_flags),.generation(generation),.report(check_report),.completed(completed),.read_completed(read_completed),""")
    once('.hold(safe_hold),.committed', '.hold(ctrl[0]),.committed')
    once('assign guest_reboot=0;', 'assign raw_reset=0;')
    once('.guest_reboot(guest_reboot), .boot_word', '.guest_reboot(raw_reset), .boot_word')
    once('rd = sd_hit ?', 'rd = id_hit ? id_rd : mb_hit ? mb_rd : sd_hit ?')
    once('|da|sd_hit)', '|da|sd_hit|mb_hit|id_hit)')
    # A rejected emergency restart wakes the controller without setting B0B.
    once('menu_req | guest_reboot','menu_req | raw_reset')
    assert s.count('ctrl[0]')==1 and s.count('raw_reset')==5
(out/'top.v').write_text(s)
s=(src/'combined.tcl').read_text().replace(str(src),str(out))
once(str(Path('.work/platform/fabric/shell/tl_shell.v').resolve()),'../../card-ro/tl_shell.v')
once('set_option -place_option 3',f'''add_file ../../../rtl/card_ro.sv
add_file ../../../rtl/card_port.sv
add_file ../../../rtl/card_setup.sv
set_option -place_option {place}''')
if pilot:
    once('add_file top.v','add_file ../../../rtl/card_identity.sv\nadd_file ../../../rtl/card_mailbox.sv\nadd_file ../../../rtl/card_session.sv\nadd_file top.v')
(out/'combined.tcl').write_text(s)
