`timescale 1ns/1ps
module card_session_tb;
 reg clk=0,reset=1,hold=1,committed=0,req=0,we=0,stb=0,guest_reset_request=0;
 always #5 clk=!clk;
 reg [15:0] ca=0;
 reg [7:0] wd=0,addr=0;
 reg [31:0] wdata=0;
 wire cfg,hc,verified,seal,host,grant,rejected,irq,draining,safe_hold,safe_reset,released;
 wire [31:0] base,count,rdata;
 wire [127:0] cid;
 wire [7:0] rd,flags,generation,status;
 wire [18:0] report; wire [15:0] completed,read_completed;
 wire ack,ctrl_ack,save,cancel;
 card_setup #(.ENABLE_RW(1)) setup(clk,reset,safe_hold,host,grant,rejected,req,we,ca,wd,ack,rd,cfg,hc,verified,base,count,cid,seal,draining);
 card_mailbox ctl(clk,reset,req,we,ca,wd,flags,generation,completed,read_completed,report,ctrl_ack,status,save,cancel);
 card_session dut(.report(report),.completed(completed),.read_completed(read_completed),.clk(clk),.reset(reset),.cyc(stb),.stb(stb),.we(stb),.addr(addr),
   .sel(4'hf),.wdata(wdata),.rdata(rdata),.hold(hold),.committed(committed),
   .configure(cfg),.high_capacity(hc),.cid_verified(verified),.base(base),.sectors(count),.cid(cid),
   .host_owns(host),.granted(grant),.rejected(rejected),.shell_idle(1'b1),.shell_cs_n(1'b1),
   .shell_sck(1'b0),.shell_mosi(1'b1),.miso(1'b1),.write_seal(seal),.irq(irq),
   .draining(draining),.save(save),.cancel(cancel),.guest_reset_request(guest_reset_request),
   .safe_hold(safe_hold),.safe_reset(safe_reset),.released(released),.flags(flags),.generation(generation));
 task automatic access(input integer n,input integer v,input bit wr);begin
   ca='hb10+n;wd=v;req=1;we=wr;
   @(negedge clk);
   if(n<4 ? (!ack || ctrl_ack || (!wr && rd!==v[7:0])) :
      (!ctrl_ack || ack || (!wr && status!==v[7:0])))$fatal(1,"bad host access %d %h %h",n,rd,status);
   we=0;req=0;@(negedge clk);
 end endtask
 task automatic wb(input integer n,input integer v);begin
   addr=n;wdata=v;stb=1;@(negedge clk);stb=0;addr=7;@(negedge clk);
 end endtask
 task automatic launch(input [7:0] key);begin
   hold=1;committed=0;repeat(5)@(negedge clk);
   access(0,0,1);
   for(integer i=1;i<=24;i++)access(1,i,1);
   access(2,key,1);access(2,9,0);hold=0;committed=1;
   repeat(80)@(negedge clk);access(2,2,0);
 end endtask
 initial begin
   repeat(5)@(negedge clk);reset=0;
   launch('ha3);hold=1;guest_reset_request=1;#1;if(!safe_reset || !safe_hold)$fatal;
   guest_reset_request=0;launch('ha5);access(3,2,0);access(4,1,0);
   hold=1;guest_reset_request=1;@(negedge clk);
   if(safe_hold || safe_reset || !grant)$fatal;
   hold=0;guest_reset_request=0;
   access(4,129,0);access(6,0,0);access(7,0,0);
   access(6,0,1);access(7,0,1);access(4,129,0);
   dut.read_completed=16'h9e13;
   access('h50,0,1);access('h51,0,1);
   access('h50,'h13,0);access('h51,'h9e,0);
   if(flags!=129 || generation!=0)$fatal;
   $display("PASS read counter low/high, host writes do not change phase or progress");
   dut.completed=16'habfe;
   access(6,'hfe,0);access(7,'hab,0);
   // Invalid, incomplete CMD24 must fault without advancing progress.
   wb(6,0);
   if(grant || completed!==16'habfe)$fatal;
   $display("PASS blocked reset sticky, progress low/high order, register writes ignored, failed submit not counted");
   reset=1;repeat(3)@(negedge clk);reset=0;launch('ha5);
   access(4,55,1);access(5,0,0);
   access(4,0,1);access(4,0,1);access(5,1,0);access(4,3,0);
   wb(8,'h100);if(released || rdata!='h101)$fatal;
   access(5,0,1);if(rdata!='h101)$fatal;
   access(5,1,1);wb(8,'h101);if(released || rdata!='h201)$fatal;
   wb(8,'h201);access(4,1,0);
   $display("PASS A3 compatibility, A5 blocks raw hold/reset, stale and duplicate requests, cancel beats late save");
   access(4,1,1);wb(8,'h902);access(4,17,0);if(released)$fatal;
   access(5,2,1);wb(8,'h202);access(4,1,0);
   access(4,2,1);wb(8,'h103);access(4,5,0);
   wb(6,0);if(!released || irq || !grant)$fatal;
   guest_reset_request=1;#1;if(safe_reset)$fatal;guest_reset_request=0;
   access(5,3,1);wb(8,'h203);access(4,1,0);
   $display("PASS freeze error and retry after thaw, saved I/O lock, cancelled exit");
   wb(9,1);access(4,35,0);
   access(5,4,1);wb(8,'h104);if(released || rdata!='h504)$fatal;
   wb(8,'h504);guest_reset_request=1;hold=1;#1;if(!safe_reset || !safe_hold)$fatal;
   guest_reset_request=0;
   launch('ha5);access(5,4,0);
   access(4,4,1);wb(3,0);wb(8,'h105);
   if(released || !(flags&16))$fatal;
   $display("PASS reboot needs distinct token, generation survives hold, active engine cannot release");
   access(5,5,1);
   // Duplicate cancel and the driver reply arriving on the same clock.
   ca='hb15;wd=5;req=1;we=1;addr=8;wdata='h205;stb=1;
   @(negedge clk);req=0;we=0;stb=0;
   if(flags!=1 || dut.engine_idle || released)$fatal;
   $display("PASS duplicate cancel cannot swallow thaw ACK during active I/O");
   // New session after simulated reconfiguration.
   reset=1;repeat(2)@(negedge clk);reset=0;
   launch('ha5);
   access('h57,'h40,0);access('h55,7,1);access('h55,0,0);
   wb(10,'h265);access('h55,0,0);
   wb(10,'h232);access('h55,2,0);access('h54,50,0);
   wb(10,'h702);wb(10,'h700);access('h55,7,0);access('h54,2,0);
   access(4,0,1);wb(8,'h101);access(4,5,0);
   wb(9,1);access(4,37,0);access(5,1,0);
   guest_reset_request=1;hold=1;#1;if(!released || !safe_reset || !safe_hold)$fatal;
   $display("PASS reboot after save preserves release and generation through host hold");
   @(negedge clk);access('h56,0,0);access('h54,2,0);
   launch('ha5);access('h55,0,0);wb(10,'h700);access('h56,1,0);
   $display("PASS guest-only report, limits, terminal lock, receipt across hold, fresh launch generation");
   $finish;
 end
 initial #200000 $fatal;
endmodule
