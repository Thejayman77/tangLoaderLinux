`timescale 1ns/1ps
module chip_tb;
reg clk=0;
always #10.417 clk=~clk;
wire [31:0] dq;
wire [10:0] a;
wire [1:0] ba;
wire [3:0] mask;
wire sclk,cke,cs,ras,cas,wen;
tri0 dp,dn;
linux_fit dut(.clk_27(1'b0),.key_s1(1'b0),.key_s2(1'b0),.sd_dat0(1'b1),
 .tck_pad_i(1'b0),.tms_pad_i(1'b1),.tdi_pad_i(1'b0),.usb_dp(dp),.usb_dn(dn),
 .O_sdram_clk(sclk),.O_sdram_cke(cke),.O_sdram_cs_n(cs),.O_sdram_ras_n(ras),
 .O_sdram_cas_n(cas),.O_sdram_wen_n(wen),.IO_sdram_dq(dq),.O_sdram_addr(a),
 .O_sdram_ba(ba),.O_sdram_dqm(mask));
reg [31:0] mem[0:2097151];
reg [10:0] row[0:3];
reg [31:0] q,out;
reg pending=0,drive=0;
assign dq=drive?out:32'bz;
wire [20:0] idx={row[ba],ba,a[7:0]};
always @(posedge sclk) begin
    drive<=#4 pending; out<=#4 q; pending<=0;
    if(cke && !cs) case({ras,cas,wen})
      3:row[ba]<=a;
      4:for(integer i=0;i<4;i++)if(!mask[i])mem[idx][i*8+:8]<=dq[i*8+:8];
      5:begin pending<=1;q<=mem[idx];end
    endcase
end

`define CPU dut.soc.VexRiscvLitexSmpCluster_Cc1_Iw32Is4096Iy1_Dw32Ds4096Dy1_ITs4DTs4_Ood_Wm.cores_0_cpu_logic_cpu
integer tracefd,cycles=0;
wire extended_run=$test$plusargs("linux");
initial if($test$plusargs("linux"))tracefd=$fopen("mapped.trace","w");
always @(posedge clk) if(extended_run)begin
 if(`CPU.writeBack_arbitration_isFiring)
   $fdisplay(tracefd,"%08h %02h %08h",{`CPU.memory_to_writeBack_PC,2'b00},
      `CPU.lastStageRegFileWrite_valid ? `CPU.lastStageRegFileWrite_payload_address : 5'b0,
      `CPU.lastStageRegFileWrite_valid ? `CPU.lastStageRegFileWrite_payload_data : 32'b0);
 if(cycles%50000==0)begin $display("cycle=%d pc=%h",cycles,{dut.pc_last,2'b00});$fflush(tracefd);end
end
`ifdef TERM_TEST
`include "interactive.svh"
`endif
`ifdef WATCH_TEST
`ifdef BYTE_TEST
`include "bytes_test.svh"
`else
`include "watch_test.svh"
`endif
`endif
`undef CPU
reg [87:0] banner;
always @(posedge clk)begin
 cycles<=cycles+1;
 if(cycles%5000==0 && banner===88'bx)$display("cycle=%d reset=%b pc=%h",cycles,dut.sys_reset,{dut.pc_last,2'b00});
 if(cycles%1000==0)$fflush();
 if(cycles>(extended_run?8000000:300000) || dut.flags[2]===1'b1)$fatal(1,"timeout/rejected");
 if(dut.valid)begin
    $write("%c",dut.tx);
    banner={banner[79:0],dut.tx};
    if(extended_run && banner=="SBI specifi")begin $display(" PASS past Initmem");$finish;end
    if(extended_run && banner=="ernel panic")$fatal(1,"Linux panic");
    if(banner=="OpenSBI v0.")begin
      $display(" vector=%h mepc=%h cause=%h decoded=%h retired=%h",dut.vector_at_trap,dut.first_epc,dut.first_cause,dut.target_word,{dut.first_after,2'b00});
      if(dut.vector_at_trap!==32'h407c9b58 || dut.first_epc!==32'h407c7a14 || dut.first_cause!==2 ||
        dut.target_word!==32'h34102773 || {dut.first_after,2'b0}!==32'h407c9b58)$fatal;
      $display("PASS OpenSBI banner and handler retirement");if(!extended_run)$finish;
    end
 end
end
initial begin
 for(integer i=0;i<2097152;i++)mem[i]=0;
 $readmemh("preload.hex",mem);
`ifdef HISTORY_TEST
 if($test$plusargs("fault"))begin
    if(mem['h113dbc/4]!==32'h38c50513)$fatal;
    mem['h113dbc/4]=32'hfd000513; // simulation-only li a0,-48
 end
`endif
 force dut.clk48=clk;force dut.pclk=clk;force dut.sclk=1'b0;
 force dut.clock_ready=1'b0;
 repeat(30)@(negedge clk);force dut.clock_ready=1'b1;
end
`ifdef HISTORY_TEST
wire [95:0] history_q={dut.\slice[5].q ,dut.\slice[4].q ,dut.\slice[3].q ,
                     dut.\slice[2].q ,dut.\slice[1].q ,dut.\slice[0].q };
integer fd;
initial if($test$plusargs("fault"))begin
 wait(dut.frozen);
 repeat(100)@(negedge clk);
 $display("Frozen ptr=%h wrapped=%b",dut.ptr,dut.wrapped);
 fd=$fopen("history.hex","w");
 $fdisplay(fd,"%h",dut.ptr);
 for(integer p=0;p<256;p++) begin
   force dut.req=1;force dut.we=1;force dut.ca=16'hc80;force dut.wd=p[7:0];
   @(negedge clk);
   if(dut.page!==p[7:0])$fatal(1,"page");
   force dut.we=0;
   for(integer r=0;r<4;r++)begin
      force dut.ca=16'hc40+(r<<4);
      @(negedge clk);
      if(!dut.hist_hit)$fatal(1,"hit");
      $fdisplay(fd,"%h",history_q);
   end
 end
 $fclose(fd);
 $display("PASS history readout");$finish;
end
`endif
endmodule
