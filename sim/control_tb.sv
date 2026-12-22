// Test the decoded shell commands. Serial shifting is outside this bench.
module control;
 reg clk=0,pclk=0,reset=1,reboot=0,report_we=0;
 reg [31:0] report;
 always #6 clk=~clk;
 always #5 pclk=~pclk;
 wire req,we,ack,run,dvi,pending;
 wire [15:0] ca;
 wire [7:0] wd,rd;
 wire [2:0] tap;
 wire [23:0] ctrl;
 tl_shell #(.CORE_ID(10),.RESETTABLE(1)) shell(.clk(clk),.rst(reset),
     .menu_req(reboot),.core_ctrl(ctrl),.creg_req(req),.creg_we(we),.creg_addr(ca),
     .creg_wdata(wd),.creg_ack(ack),.creg_rdata(rd));
 diagnostic diag(.clk(clk),.reset(reset),.hold(ctrl[0]),.guest_reboot(reboot),
     .req(req),.we(we),.ca(ca),.wd(wd),.rd(rd),.ack(ack),.report_we(report_we),
     .report(report),.reboot_pending(pending),.run(run),.dvi(dvi),.tap(tap));
 task send(input [31:0] word);
    @(negedge clk); force shell.cmd=word;force shell.cmd_stb=1;
    @(negedge clk); release shell.cmd;release shell.cmd_stb;
    shell.cmd_stb=0;
    repeat(5) @(negedge clk);
 endtask
 task read_reg(input [15:0] addr,input [7:0] expected);
    send({8'h22,8'b0,addr});send(32'h24000000);
    if(shell.err || shell.rdata!==expected)$fatal(1,"read %x %x",addr,shell.rdata);
 endtask
 task sweep(input [7:0] mode,input [2:0] controls);
    send(32'h2598b000);
    send(32'h22000901); // intervening poll changes the shell pointer
    send({24'h2598b1,mode});
    if(shell.err || !diag.busy)$fatal(1,"start");
    wait(run);
    if(tap!==controls)$fatal(1,"static vs dynamic");
    @(negedge clk);report_we=1;report=98304;
    @(negedge clk);report=32'h80000000;
    @(negedge clk);report_we=0;
    read_reg('hc82,4);read_reg('hc01,'h80);read_reg('hc02,1);
 endtask
 reg write_mode=0;
 reg [7:0] mode=0;
 tl_osd osd(.wclk(clk),.pclk(pclk),.wr(1'b0),.creg_req(write_mode),
     .creg_we(1'b1),.creg_addr(16'h901),.creg_wdata(mode));
 always @(negedge pclk)
    if(osd.mode_p!==0 && osd.mode_p!==8'h5a && osd.mode_p!==8'ha5)$fatal(1,"torn mode");
 initial begin
    repeat(8) @(negedge clk);reset=0;
    write_mode=1;
    repeat(1000)begin mode=mode==8'h5a ? 8'ha5:8'h5a;@(negedge clk);end
    write_mode=0;repeat(30) @(negedge pclk);
    if(osd.mode_p!==mode)$fatal(1,"stale mode");
    $display("PASS OSD burst, coherent values and final state");
    send(32'h25000000); if(!shell.err)$fatal(1,"bad key");
    read_reg('hc85,'hd6);
    sweep('ha6,4);sweep('ha2,6);read_reg('hc84,2);
    $display("PASS atomic write, early static then dynamic zero, 98304 errors, sequence");
    reboot=1;@(negedge clk);reboot=0;
    read_reg('hb0b,1);
    if(!shell.menu_flag)$fatal(1,"no event");
    send(32'h08000001);if(shell.menu_flag)$fatal(1,"ack");
    read_reg('hb0b,1);
    send(32'h21000001);send(32'h21000000);
    read_reg('hb0b,0);read_reg('hc82,8);
    $display("PASS guest event, acknowledgement, pending until hold, lockout");
    $finish;
 end
 initial #60000000 $fatal(1,"timeout");
endmodule
module GW_JTAG(input tck_pad_i,tms_pad_i,tdi_pad_i,tdo_er1_i,tdo_er2_i,output tdo_pad_o,
    tck_o,tdi_o,test_logic_reset_o,run_test_idle_er1_o,run_test_idle_er2_o,
    shift_dr_capture_dr_o,update_dr_o,pause_dr_o,enable_er1_o,enable_er2_o);
 assign tck_o=0;assign update_dr_o=0;assign enable_er1_o=0;assign enable_er2_o=0;
endmodule
