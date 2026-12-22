// Fit-only continuation of the platform port and clock declarations.
// Keyboard and text are still fit probes. Never program this build.
wire [23:0] addr, ctrl;
wire [7:0] data, wd, ur, osr, tx;
wire [15:0] ca, jp1, jp2, pad1, pad2, color;
wire [63:0] keys;
wire wr, req, we, ua, oa, menu_req, key_stb, valid, ready;
wire stream_ready, la;
wire [7:0] lr;
wire [1:0] load_status;
wire [31:0] word, flags;
wire pop, commit, reject;
wire guest_reboot,reboot_pending,run,dvi;
wire [2:0] tap;
`ifdef STREAM
wire [31:0] report;
wire [7:0] dr;
wire da,report_we;
diagnostic test_mode(.clk(clk48),.reset(rst48),.hold(ctrl[0]),.guest_reboot(guest_reboot),
    .req(req),.we(we),.ca(ca),.wd(wd),.ack(da),.rd(dr),.report_we(report_we),
    .report(report),.reboot_pending(reboot_pending),.run(run),.dvi(dvi),.tap(tap));

boot_stream loader(.clk(clk48),.reset(rst48),.hold(ctrl[0]),.wr(wr),.addr(addr),.data(data),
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
reg tail_ack=0, loaded_once=0;
always @(posedge clk48) begin
    if(rst48) loaded_once<=0;
    else if(ctrl[0]) loaded_once<=1;
    if(rst48 || ctrl[0]) tx_count<=0;
    else if(valid) begin
        tail_bytes[tx_count[6:0]]<=tx;
        tx_count<=tx_count+1'b1;
    end
    tail_ack<=req && !we && loaded_once && ca[15:7]==9'h018;
    tail_rd<=tail_bytes[ca[6:0]];
end
wire [7:0] rd = ua ? ur : la ? lr : tail_ack ? tail_rd : da ? dr : osr;
wire sys_reset;
`ifndef STREAM
assign guest_reboot=0;
`endif
guest_reset restart(.clk48(clk48), .platform_reset(rst48 | guest_reboot), .hold(ctrl[0]), .reset(sys_reset));
sipeed_tang_nano_20k soc (
`ifdef STREAM
    .guest_reboot(guest_reboot), .boot_word(word),.tap(tap),.boot_report(report),.boot_report_we(report_we),
        .boot_flags({flags[31:8],run,flags[6:0]}),.boot_pop(pop),.boot_commit(commit),.boot_reject(reject),
`endif
    .clk27(clk48), .soc_reset(sys_reset), .tx_data(tx), .tx_valid(valid), .tx_ready(1'b1),
    .rx_data(keys[23:16]), .rx_valid(key_stb), .rx_ready(ready),
    .O_sdram_clk(O_sdram_clk), .O_sdram_cke(O_sdram_cke), .O_sdram_cs_n(O_sdram_cs_n),
    .O_sdram_cas_n(O_sdram_cas_n), .O_sdram_ras_n(O_sdram_ras_n), .O_sdram_wen_n(O_sdram_wen_n),
    .IO_sdram_dq(IO_sdram_dq), .O_sdram_addr(O_sdram_addr), .O_sdram_ba(O_sdram_ba),
    .O_sdram_dqm(O_sdram_dqm));
tl_usb_port #(.RESETTABLE(1)) usb (
    .clk(clk48), .rst(rst48), .clk48(clk48), .rst48(rst48), .usb_dp(usb_dp), .usb_dn(usb_dn),
    .creg_req(req), .creg_we(we), .creg_addr(ca), .creg_wdata(wd),
    .creg_ack(ua), .creg_rdata(ur), .pad1(pad1), .pad2(pad2),
    .jpad1(jp1), .jpad2(jp2), .kbd(keys), .kbd_stb(key_stb));
tl_hotkeys #(.CLK_HZ(48000000), .RESETTABLE(1)) hk (
    .clk(clk48), .rst(rst48), .pad1(jp1 | (pad1 & 16'h8000)),
    .pad2(jp2 | (pad2 & 16'h8000)), .menu_req(menu_req));
tl_shell #(.CORE_ID(8'h0a), .FILT(4), .CLK_KHZ(48000), .RESETTABLE(1)) shell (
    .clk(clk48), .rst(rst48),
    .tck_pad_i(tck_pad_i), .tms_pad_i(tms_pad_i), .tdi_pad_i(tdi_pad_i), .tdo_pad_o(tdo_pad_o),
    .sd_clk(sd_clk), .sd_mosi(sd_cmd), .sd_cs_n(sd_dat3), .sd_miso(sd_dat0),
    .rom_wr(wr), .rom_addr(addr), .rom_data(data), .rom_ready(stream_ready),
    .core_ctrl(ctrl), .core_status({keys[15:2],load_status}), .core_info({16'h4c58,tx_count}),
    .menu_req(menu_req | guest_reboot), .creg_req(req), .creg_we(we), .creg_addr(ca), .creg_wdata(wd),
    .creg_ack(ua|oa|la|da), .creg_rdata(rd));

// 128 x 32 character plane, linear console output only.
reg [7:0] cells [0:4095];
reg [7:0] font [0:4095];
initial $readmemh(`TL_FONT_HEX, font);
reg [11:0] cursor = 0;
always @(posedge clk48) begin
    if (rst48 || ctrl[0]) cursor <= 0;
    else if (valid) cursor <= cursor + 1'b1;
    if (valid) cells[cursor] <= tx;
end
reg [10:0] x=0, x1, x2;
reg [9:0] y=0, y1, y2;
reg [7:0] ch, row;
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
    ch <= cells[{y[8:4],x[9:3]}];
    row <= font[{ch,y1[3:0]}];
end
tl_osd overlay (
    .wclk(clk48), .wr(wr && addr[23]), .waddr(addr[9:0]), .wdata(data),
    .creg_req(req), .creg_we(we), .creg_addr(ca), .creg_wdata(wd),
    .creg_ack(oa), .creg_rdata(osr), .pclk(pclk), .x(x), .y(y), .color(color));
wire [23:0] osrgb = {color[4:0],3'b0,color[9:5],3'b0,color[14:10],3'b0};
wire [23:0] rgb = opt2[2] && color[15] ? osrgb : opt2[1] ? {x2[9:2],y2[9:2],frames,2'b0} :
                  (y2<512 && row[~x2[2:0]]) ? 24'hffffff : 24'h061020;
wire vs = (y2==602 && x2>=1184) || (y2>=603 && y2<608) || (y2==608 && x2<1184);
gw_hdmi_tx #(.H_TOTAL(1536), .V_TOTAL(640)) video (
    .pclk(pclk), .sclk(sclk), .rst(rst), .de(x2<1024 && y2<600),
    .hs(!(x2>=1184 && x2<1320)), .vs(vs), .x(x2), .y({1'b0,y2}), .rgb(rgb),
    .hdmi_enable(!opt2[0]), .speaker_dvi(1'b1), .sample_tick(tick==1199),
    .pcm_left(16'd0), .pcm_right(16'd0), .tmds_clk_p(tmds_clk_p),
    .tmds_clk_n(tmds_clk_n), .tmds_d_p(tmds_d_p), .tmds_d_n(tmds_d_n));
assign led = ~{lock,ready,valid,ctrl[2:0]};
endmodule
