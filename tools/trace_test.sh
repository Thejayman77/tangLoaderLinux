#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
{
cat <<'SV'
module tb;
 reg clk48=0,rst48=1,req=0,we=0,valid=0;
 reg [15:0] ca=0;
 reg [23:0] ctrl=0;
 reg [7:0] tx;
 wire ua=0,la=0,da=1;
 wire [7:0] ur=0,lr=0,dr=8'hce,osr=0;
 always #1 clk48=~clk48;
SV
sed -n '/^reg \[7:0\] tail_bytes/,/^wire \[7:0\] rd =/p' rtl/probe_body.vh
cat <<'SV'
 initial begin
  repeat(4) @(negedge clk48);rst48=0;
  req=1;ca='hc00;@(negedge clk48);if(rd!==8'hce)$fatal;
  ctrl=1;@(negedge clk48);ctrl=0;req=0;valid=1;
  for(integer j=0;j<4715;j++)begin tx=j;@(negedge clk48);end
  valid=0;req=1;
  if(tx_count!==4715)$fatal;
  for(integer j=4715-128;j<4715;j++) begin
   ca='hc00+(j%128);@(negedge clk48);if(rd!==j[7:0])$fatal;
  end
  ca='hc82;@(negedge clk48);if(rd!==8'hce)$fatal;
  $display("PASS tail wrap and register selection");
  $finish;
 end
endmodule
SV
} >.work/tail.sv
iverilog -g2012 -o .work/tail .work/tail.sv
vvp .work/tail
