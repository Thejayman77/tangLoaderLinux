wire la;
wire [7:0] lr;
wire [31:0] word, flags;
wire pop,commit,reject;
wire guest_rst;
assign guest_active_reset=guest_rst;
guest_reset restart(.clk48(clk),.platform_reset(rst | guest_reboot),.hold(hold),.reset(guest_rst));
boot_stream loader(.clk(clk),.reset(rst),.hold(hold),.wr(wr),.addr(offset),.data(byte_in),
    .ready(ready),.req(req),.we(we),.ca(ca),.wd(wd),.ack(la),.rd(lr),.status(status),
    .word(word),.flags(flags),.pop(pop),.commit(commit),.reject(reject));
wire [31:0] report;
wire [7:0] dr;
wire da,report_we;
diagnostic test_mode(.clk(clk),.reset(rst),.hold(hold),.guest_reboot(guest_reboot),
    .req(req),.we(we),.ca(ca),.wd(wd),.ack(da),.rd(dr),.report_we(report_we),
    .report(report),.reboot_pending(reboot_pending),.run(run),.dvi(dvi),.tap(tap));
assign ack=la|da;
`ifdef BOOT_TRACE
wire [1:0] load_status=status;
wire TRACE_CLK=clk;
`include "../rtl/inspect.vh"
assign rd=debug_hit?debug_rd:da?dr:lr;
`else
assign rd=da?dr:lr;
`endif
