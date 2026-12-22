`timescale 1ns/1ps
module card_setup_tb;
 reg clk=0,reset=1,hold=0,commit=0,req=0,we=0;
 reg [15:0] ca;
 reg [7:0] wd;
 wire host,grant,rejected,ack,cfg,hc,verified,blocked,closing;
 wire [7:0] rd;
 wire [31:0] base,count;
 wire [127:0] cid;
 wire irq,seal;
 reg start=0;
 always #5 clk=!clk;
 card_setup setup(clk,reset,hold,host,grant,rejected,req,we,ca,wd,ack,rd,cfg,hc,verified,base,count,cid,seal,1'b0);
 card_port dut(.write_seal(seal),.clk(clk),.reset(reset),.hold(hold),.committed(commit),
   .configure(cfg),.high_capacity(hc),.cid_verified(verified),.base(base),.sectors(count),.cid(cid),
   .host_owns(host),.granted(grant),.rejected(rejected),.shell_idle(1'b1),.shell_cs_n(1'b0),
   .shell_sck(1'b0),.shell_mosi(1'b0),.miso(1'b1),.block_shell(blocked),.closing(closing),
   .cyc(start),.stb(start),.we(start),.sel(4'hf),.addr(8'd3),.wdata(32'd0),.irq(irq));
 task access(input [1:0] n,input wr,input [7:0] value);begin
    ca=16'hb10+n;req=1;we=wr;wd=value;
    @(negedge clk);if(!ack || (!wr && rd!==value))$fatal(1,"reg %d got %h expected %h",n,rd,value);
    req=0;we=0;@(negedge clk);
 end endtask
 task stage(input integer bytes);begin
    access(0,1,0);
    for(integer i=1;i<=bytes;i=i+1)access(1,1,i[7:0]);
    access(1,0,bytes);
 end endtask
 initial begin
   repeat(4)@(negedge clk);reset=0;
   access(0,0,8'h53);access(3,0,1);access(2,0,1);
   stage(0);access(1,1,8'ha5);access(1,0,0);
   hold=1;
   stage(23);access(2,1,8'ha3);access(2,0,1);
   stage(25);access(2,1,8'ha3);access(2,0,1);
   stage(24);access(2,1,8'ha5);access(2,0,5);
   hold=0;commit=1;repeat(80)@(negedge clk);if(grant || !host)$fatal;
   $display("PASS version 1 refuses write seal");
   commit=0;hold=1;
   stage(24);access(2,1,8'ha2);access(2,0,5);
   hold=0;commit=1;repeat(80)@(negedge clk);if(grant || !host)$fatal;
   commit=0;hold=1;stage(24);
   if({base,count,cid}!==192'h0102030405060708090a0b0c0d0e0f101112131415161718)$fatal;
   access(2,1,8'ha3);access(2,0,9);access(0,1,0);access(1,0,24);
   hold=0;commit=1;repeat(70)@(negedge clk);
   access(2,0,2);
   start=1;@(negedge clk);start=0;repeat(600)@(negedge clk);
   hold=1;commit=0;access(2,0,0);
   if(!blocked || host || grant)$fatal;
   wait(host);@(negedge clk);access(2,0,1);
   if(irq)$fatal;
   $display("PASS hold-only descriptor, exact length, endian, SDSC rejection, seal, low MOSI, host status through timeout drain");
   $finish;
 end
 initial #90000000 $fatal;
endmodule
