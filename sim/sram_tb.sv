`include "sram.svh"
`timescale 1ns/1ps
module sram_tb;
GSR GSR(.GSRI(1'b1));
wire VCC=1,GND=0;
wire [5:0] slaves=8;
reg clk48=0;
reg [29:0] soc_probe_pbus_adr;
reg [31:0] soc_probe_pbus_dat_w, gold[0:1535];
reg [3:0] soc_probe_ram_we;
integer seed=713,checks=0;
wire [31:0] q;
boot_sram dut(clk48,soc_probe_pbus_dat_w,
`ifdef SPLIT_SRAM_ADDR
              soc_probe_pbus_adr[7:0],soc_probe_pbus_adr[10:8],
`else
              soc_probe_pbus_adr[10:0],
`endif
              soc_probe_ram_we,
              q[7:0],q[15:8],q[23:16],q[31:24]);
task step(input integer a,input [3:0] mask,input [31:0] wd);
begin
 soc_probe_pbus_adr=a;soc_probe_ram_we=mask;soc_probe_pbus_dat_w=wd;
 #10;clk48=1;
 for(integer j=0;j<4;j++)if(mask[j])gold[a][8*j+:8]=wd[8*j+:8];
 #5;
 if(q!==gold[a])$fatal(1,"address %d mask %h got %h expected %h",a,mask,q,gold[a]);
 #5;clk48=0;checks=checks+1;
end endtask
initial begin
 for(integer i=0;i<1536;i++)step(i,15,$random(seed));
 for(integer i=0;i<2048;i++)begin
   step(i%1536,0,0);
   step(i%1536,i,$random(seed));
   step(i%1536,0,0);
   step((i+512)%1536,0,0);
 end
 for(integer i=0;i<1536;i++)step(i,0,0);
 $display("PASS %d SRAM checks, four lanes, held addresses, all masks",checks);$finish;
end
endmodule
