module linux_fit (
	input        clk_27,
	input        key_s1,     // pressed = high
	input        key_s2,
	output [5:0] led,
	output       tmds_clk_p,
	output       tmds_clk_n,
	output [2:0] tmds_d_p,
	output [2:0] tmds_d_n,
	output       sd_clk,
	output       sd_cmd,
	input        sd_dat0,
	output       sd_dat3,
	inout        usb_dp,
	inout        usb_dn,
	// in-package SDRAM (no pins: Gowin binds it by these port names)
	output        O_sdram_clk, O_sdram_cke, O_sdram_cs_n, O_sdram_cas_n, O_sdram_ras_n, O_sdram_wen_n,
	inout  [31:0] IO_sdram_dq,
	output [10:0] O_sdram_addr,
	output [1:0]  O_sdram_ba,
	output [3:0]  O_sdram_dqm,
	input        tck_pad_i,
	input        tms_pad_i,
	input        tdi_pad_i,
	output       tdo_pad_o
);
	// ---------------------------------------------------------------- clocks
	wire sclk, pclk, clk48, lock;
	rPLL #(
		.FCLKIN("27"),
		.DYN_IDIV_SEL("false"), .IDIV_SEL(2),
		.DYN_FBDIV_SEL("false"), .FBDIV_SEL(31),
		.DYN_ODIV_SEL("false"), .ODIV_SEL(2),
		.PSDA_SEL("0000"), .DYN_DA_EN("false"), .DUTYDA_SEL("1000"),
		.CLKOUT_FT_DIR(1'b1), .CLKOUTP_FT_DIR(1'b1),
		.CLKOUT_DLY_STEP(0), .CLKOUTP_DLY_STEP(0),
		.CLKFB_SEL("internal"),
		.CLKOUT_BYPASS("false"), .CLKOUTP_BYPASS("false"), .CLKOUTD_BYPASS("false"),
		.DYN_SDIV_SEL(6), .CLKOUTD_SRC("CLKOUT"), .CLKOUTD3_SRC("CLKOUT"),
		.DEVICE("GW2AR-18C")
	) pll (
		.CLKIN(clk_27), .CLKFB(1'b0), .RESET(1'b0), .RESET_P(1'b0),
		.FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
		.PSDA(4'd0), .DUTYDA(4'd0), .FDLY(4'd0),
		.CLKOUT(sclk), .LOCK(lock), .CLKOUTP(), .CLKOUTD(clk48), .CLKOUTD3()
	);
	CLKDIV #(.DIV_MODE("5"), .GSREN("false")) pdiv (
		.HCLKIN(sclk), .RESETN(clock_ready), .CALIB(1'b0), .CLKOUT(pclk)
	);
	wire clock_ready, rst, rst48;
	tl_pll_qualify qualify (.ref_clk(clk_27), .pll_lock(lock), .ready(clock_ready));
	tl_domain_reset #(.HOLD_CYCLES(256)) reset_pixel (.clk(pclk), .async_reset(!clock_ready), .reset(rst));
	tl_domain_reset reset_usb (.clk(clk48), .async_reset(!clock_ready || rst), .reset(rst48));

	// Fit-only continuation of the platform port and clock declarations.
// Interactive SRAM trial. Ctrl bit 1 pauses decode and CLINT.
wire [23:0] addr, ctrl;
wire [7:0] data, wd, ur, osr, tx;
wire [15:0] ca, jp1, jp2, pad1, pad2, color;
wire [63:0] keys;
wire wr, req, we, ua, oa, menu_req, key_stb, valid, ready;
wire tx_valid,tx_ready,rx_valid,f12;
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
wire stream_ready, la;
wire [7:0] lr;
wire [1:0] load_status;
wire [31:0] word, flags;
wire pop, commit, reject;
wire guest_reboot,reboot_pending,run,dvi;
reg loaded_once=0;
wire u_read,u_write; wire [3:0] u_addr; wire [15:0] u_wdata,u_rdata;
wire raw_reset,safe_hold,mb_hit,save,cancel;
wire [18:0] check_report; wire [15:0] completed,read_completed;
wire [127:0] pinned_cid;
wire id_hit,id_ok,sd_released;
wire [7:0] id_rd;
wire [7:0] mb_rd,session_flags,generation;
card_mailbox mailbox_sd(clk48,rst48,req,we,ca,wd,session_flags,generation,completed,read_completed,check_report,mb_hit,mb_rd,save,cancel);
reg [2:0] tap=0;    // CP77: sampling controls, named for check_capture
`ifdef STREAM
wire [31:0] report;
wire [7:0] dr;
wire da,report_we;
// CP77: test_mode removed. 0x0B0B guest reboot latch (S3 production use) and
// the 0x0B81 sampling controls {tap, dvi}: writable only before the first
// hold, cleared at every hold. run and report are unused (always idle).
reg reboot_q=0, da_q=0, dvi_q=0;
reg [7:0] dr_q=0;
always @(posedge clk48) begin
    if(rst48 || safe_hold) begin reboot_q<=0; tap<=0; dvi_q<=0; end
    else begin
        if(guest_reboot) reboot_q<=1;
        if(req && we && ca==16'h0b81 && !loaded_once) begin tap<={wd[1],wd[3],wd[2]}; dvi_q<=wd[0]; end
    end
    da_q<=req && !we && (ca==16'h0b0b || ca==16'h0b81);
    dr_q<=ca[7] ? {4'b0,tap[1:0],tap[2],dvi_q} : {7'b0,reboot_q};
end
assign reboot_pending=reboot_q, da=da_q, dr=dr_q, run=1'b0, dvi=dvi_q;

boot_stream loader(.clk(clk48),.reset(rst48),.hold(safe_hold),.wr(wr),.addr(addr),.data(data),
    .ready(stream_ready),.req(req),.we(we),.ca(ca),.wd(wd),.ack(la),.rd(lr),.status(load_status),
    .word(word),.flags(flags),.pop(pop),.commit(commit),.reject(reject));
`else
wire da=0;
wire [7:0] dr=0;
assign reboot_pending=0;
assign dvi=key_s2;
assign la=0;
assign lr=0;
assign stream_ready=1;
assign load_status={ready,valid};
`endif
// Preserve a read-only UART tail after file hold. Diagnostic counters
// are unavailable after hold, so reuse their 128-byte window.
reg [7:0] tail_bytes[0:127];
reg [15:0] tx_count=0;
reg [7:0] tail_rd;
reg tail_ack=0;
always @(posedge clk48) begin
    if(rst48) loaded_once<=0;
    else if(safe_hold) loaded_once<=1;
    if(rst48 || safe_hold) tx_count<=0;
    else if(valid) begin
        tail_bytes[tx_count[6:0]]<=tx;
        tx_count<=tx_count+1'b1;
    end
    tail_ack<=req && !we && loaded_once && ca[15:7]==9'h018;
    tail_rd<=tail_bytes[ca[6:0]];
end
wire hist_hit;wire [7:0] hist_rd,trace_byte,receipt;
wire [31:0] answer;
wire inspect=req && !we && ca[15:4]==12'h0ca && load_status==1;
wire trace_snap=req && !we && ca==16'h0cc0;
reg [7:0] debug_rd;
reg debug_hit;
always @(posedge clk48) begin
    debug_hit<=req && !we && ca[15:8]==8'h0c && (ca[7:6]==3 || ca[7:4]==9);
    debug_rd<=ca[6] ? 8'd0 : ca[2] ? receipt : answer[8*ca[1:0]+:8];
end
wire card_irq,card_ack,card_cyc,card_stb,card_we;
wire [3:0] card_sel;
wire [9:2] card_addr;
wire [31:0] card_rdata,card_wdata,card_base,card_sectors;
wire [127:0] card_cid;
wire sh_clk,sh_mosi,sh_cs,sh_idle,sh_block,sh_close;
wire host_owns,card_grant,card_reject,card_cfg,hc,cid_ok,sd_hit,write_seal,card_draining;
wire [7:0] sd_rd;
card_identity session_id(clk48,rst48,safe_hold,host_owns,card_cfg,write_seal,sd_released,
 req,we,ca,wd,pinned_cid,id_ok,id_hit,id_rd);
card_setup #(.ENABLE_RW(1)) setup_sd(clk48,rst48,safe_hold,host_owns,card_grant,card_reject,
 req,we,ca,wd,sd_hit,sd_rd,card_cfg,hc,cid_ok,card_base,card_sectors,card_cid,write_seal,card_draining);
// Linux network window. Host CREG 7000..75db and 7800..7802,
 // stream 700000..700fff after verified launch. No access during loading.
wire sys_reset,net_hit,disk_cyc,disk_ack;
wire [7:0] net_rd;
wire [31:0] disk_data;
wire usb_cyc,net_ack; wire [31:0] net_data;
usb_window storage_usb(clk48,sys_reset || rst48,load_status[0] && card_grant && session_flags[0],
 card_cyc,card_stb,card_we,card_sel,card_addr,card_wdata,usb_cyc,net_ack,net_data,
 card_ack,card_rdata,u_read,u_write,u_addr,u_wdata,u_rdata);
net_window network(clk48,sys_reset || rst48,load_status[0] && card_grant && session_flags[0],
 usb_cyc,card_stb,card_we,card_sel,card_addr,card_wdata,disk_cyc,disk_ack,disk_data,
 net_ack,net_data,wr && stream_ready,addr,data,req,we,ca,wd,net_hit,net_rd);
card_session card(.released(sd_released),.pinned_cid(pinned_cid),.save(save),.cancel(cancel),.guest_reset_request(raw_reset),
 .safe_hold(safe_hold),.safe_reset(guest_reboot),.flags(session_flags),.generation(generation),.report(check_report),.completed(completed),.read_completed(read_completed),.draining(card_draining),.write_seal(write_seal),.clk(clk48),.reset(rst48),.cyc(disk_cyc),.stb(card_stb),.we(card_we),
 .sel(card_sel),.addr(card_addr),.wdata(card_wdata),.ack(disk_ack),.rdata(disk_data),
 .hold(ctrl[0]),.committed(load_status[0]),.configure(card_cfg),.high_capacity(hc && id_ok),
 .base(card_base),.sectors(card_sectors),.cid(card_cid),.cid_verified(cid_ok),
 .shell_idle(sh_idle),.shell_cs_n(sh_cs),.shell_sck(sh_clk),.shell_mosi(sh_mosi),
 .miso(sd_dat0),.block_shell(sh_block),.closing(sh_close),.granted(card_grant),
 .rejected(card_reject),.cs_n(sd_dat3),.sck(sd_clk),.mosi(sd_cmd),
 .irq(card_irq),.host_owns(host_owns));
wire [7:0] rd = net_hit ? net_rd : id_hit ? id_rd : mb_hit ? mb_rd : sd_hit ? sd_rd : term_hit ? stats : hist_hit ? hist_rd : debug_hit ? debug_rd : ua ? ur : la ? lr : tail_ack ? tail_rd : da ? dr : osr;

`ifndef STREAM
assign raw_reset=0;
`endif
guest_reset restart(.clk48(clk48), .platform_reset(rst48 | guest_reboot), .hold(safe_hold), .reset(sys_reset));
sipeed_tang_nano_20k soc (
.card_irq(card_irq),.card_ack(card_ack),.card_rdata(card_rdata),
.card_cyc(card_cyc),.card_stb(card_stb),.card_we(card_we),.card_sel(card_sel),
.card_addr(card_addr),.card_wdata(card_wdata),.pause_guest(ctrl[1]),.hist_req(1'b0),.hist_we(1'b0),.hist_ca(ca),.hist_wd(wd),.hist_hit(hist_hit),.hist_rd(hist_rd),.trace_byte(), .trace_index(ca[5:0]), .trace_snap(1'b0),
.inspect(1'b0), .item(ca[3:0]), .answer(answer), .receipt(receipt),

`ifdef STREAM
    .guest_reboot(raw_reset), .boot_word(word),.tap(tap),.boot_report(report),.boot_report_we(report_we),
        .boot_flags({flags[31:8],run,flags[6:0]}),.boot_pop(pop),.boot_commit(commit),.boot_reject(reject),
`endif
    .clk27(clk48), .soc_reset(sys_reset), .tx_data(tx), .tx_valid(tx_valid), .tx_ready(tx_ready),
    .rx_data(rx), .rx_valid(rx_valid), .rx_ready(ready),
    .O_sdram_clk(O_sdram_clk), .O_sdram_cke(O_sdram_cke), .O_sdram_cs_n(O_sdram_cs_n),
    .O_sdram_cas_n(O_sdram_cas_n), .O_sdram_ras_n(O_sdram_ras_n), .O_sdram_wen_n(O_sdram_wen_n),
    .IO_sdram_dq(IO_sdram_dq), .O_sdram_addr(O_sdram_addr), .O_sdram_ba(O_sdram_ba),
    .O_sdram_dqm(O_sdram_dqm));
// CP77: DOSPGA USB host. The guest drives storage through usb_window; the
// S3 sees only usb_keys (0x020-0x029) and no block at 0x000.
wire kv; wire [63:0] kr;
dos_usb usb(.clk(clk48),.rst(rst48),.usb_dp(usb_dp),.usb_dn(usb_dn),
    .storage_read(u_read),.storage_write(u_write),.storage_addr(u_addr),
    .storage_wdata(u_wdata),.storage_rdata(u_rdata),.report_valid(kv),.report(kr),
    .stage(),.error(),.success());
usb_keys usb_compat(.clk(clk48),.reset(rst48),.report_valid(kv),.report(kr),
    .keys(keys),.strobe(key_stb),.pad(pad1),.req(req),.we(we),.ca(ca),.ack(ua),.rd(ur));
assign pad2=0, jp1=0, jp2=0;
tl_hotkeys #(.CLK_HZ(48000000), .RESETTABLE(1)) hk (
    .clk(clk48), .rst(rst48), .pad1(jp1 | {f12,15'b0}),
    .pad2(jp2), .menu_req(menu_req));
tl_shell #(.CORE_ID(8'h0a), .FILT(4), .CLK_KHZ(48000), .RESETTABLE(1)) shell (
    .clk(clk48), .rst(rst48),
    .tck_pad_i(tck_pad_i), .tms_pad_i(tms_pad_i), .tdi_pad_i(tdi_pad_i), .tdo_pad_o(tdo_pad_o),
    .sd_block(sh_block),.sd_closing(sh_close),.sd_idle(sh_idle),
    .sd_clk(sh_clk), .sd_mosi(sh_mosi), .sd_cs_n(sh_cs), .sd_miso(sd_dat0),
    .rom_wr(wr), .rom_addr(addr), .rom_data(data), .rom_ready(stream_ready),
    .core_ctrl(ctrl), .core_status({keys[15:2],load_status}), .core_info({16'h4c39,tx_count}),
    .menu_req(menu_req | raw_reset), .creg_req(req), .creg_we(we), .creg_addr(ca), .creg_wdata(wd),
    .creg_ack(ua|oa|la|da|sd_hit|mb_hit|id_hit|net_hit), .creg_rdata(rd));

keyboard kb(.clk(clk48),.reset(sys_reset),.hidden(|ctrl[2:1]),.keys(keys),.strobe(key_stb),
 .f12(f12),.valid(rx_valid),.ready(ready),.data(rx),.dropped(dropped));
wire [17:0] view,visible;
wire [7:0] value,attr;
wire [11:0] cell_addr;
wire write_cell;
terminal term(.clk(clk48),.reset(sys_reset),.valid(tx_valid),.ready(tx_ready),.ch(tx),
 .write(write_cell),.addr(cell_addr),.value(value),.attr(attr),.view(view),.stalls(stalls));
term_view bridge(.clk(clk48),.pclk(pclk),.view(view),.visible(visible));
reg [15:0] cells [0:4095];
reg [7:0] font [0:4095];
initial $readmemh(`TL_FONT_HEX, font);
always @(posedge clk48) if(write_cell) cells[cell_addr]<={attr,value};
reg caret,caret1;
reg [10:0] x=0, x1, x2;
reg [9:0] y=0, y1, y2;
reg [7:0] ch, row, ink1, ink2;
reg [10:0] tick=0;
reg [5:0] frames=0;
reg [2:0] opt1=0, opt2=0;
always @(posedge pclk) begin
    if (rst) begin x<=0; y<=0; tick<=0; end
    else begin
        tick <= tick==1199 ? 0 : tick+1'b1;
        if (x==1535) begin
            x<=0;
            y<=y==639 ? 0 : y+1'b1;
            if (y==639) frames<=frames+1'b1;
        end else x<=x+1'b1;
    end
    opt1 <= {ctrl[2],key_s1,dvi}; opt2 <= opt1;
    x1<=x; y1<=y; x2<=x1; y2<=y1;
    ink2<=ink1;
    {ink1,ch} <= cells[{(visible[16:12]+y[8:4]),x[9:3]}];
    caret1<=visible[17] && visible[11:0]=={y[8:4],x[9:3]} && y[3:1]==7;
    caret<=caret1;
    row <= font[{ch,y1[3:0]}];
end
tl_osd overlay (
    .wclk(clk48), .wr(wr && addr[23]), .waddr(addr[9:0]), .wdata(data),
    .creg_req(req), .creg_we(we), .creg_addr(ca), .creg_wdata(wd),
    .creg_ack(oa), .creg_rdata(osr), .pclk(pclk), .x(x), .y(y), .color(color));
wire [23:0] osrgb = {color[4:0],3'b0,color[9:5],3'b0,color[14:10],3'b0};
wire [3:0] pen = y2>=512 ? 4'd0 : (row[~x2[2:0]] ^ caret) ? ink2[3:0] : ink2[7:4];
wire [11:0] shade;
ansi_palette palette(pen,shade);
wire [23:0] paper = {{2{shade[11:8]}},{2{shade[7:4]}},{2{shade[3:0]}}};
wire [23:0] rgb = opt2[2] && color[15] ? osrgb : opt2[1] ? {x2[9:2],y2[9:2],frames,2'b0} :
                  opt2[2] ? {1'b0,paper[23:17],1'b0,paper[15:9],1'b0,paper[7:1]} : paper;
wire vs = (y2==602 && x2>=1184) || (y2>=603 && y2<608) || (y2==608 && x2<1184);
gw_hdmi_tx #(.H_TOTAL(1536), .V_TOTAL(640)) video (
    .pclk(pclk), .sclk(sclk), .rst(rst), .de(x2<1024 && y2<600),
    .hs(!(x2>=1184 && x2<1320)), .vs(vs), .x(x2), .y({1'b0,y2}), .rgb(rgb),
    .hdmi_enable(!opt2[0]), .speaker_dvi(1'b1), .sample_tick(tick==1199),
    .pcm_left(16'd0), .pcm_right(16'd0), .tmds_clk_p(tmds_clk_p),
    .tmds_clk_n(tmds_clk_n), .tmds_d_p(tmds_d_p), .tmds_d_n(tmds_d_n));
assign led = ~{lock,ready,valid,ctrl[2:1],safe_hold};
endmodule
