#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
d=.work/vga-test
g=.work/term-dual-$1/gateware
# Use the generated raster and HDMI instance directly. Exclude overlay and character contents.
{
cat <<'SV'
module raster;
reg pclk=0,rst=1;
always #5 pclk=!pclk;
wire sclk=0,dvi=0,key_s1=0;
wire [2:0] ctrl=0;
wire [23:0] rgb=0;
wire tmds_clk_p,tmds_clk_n;
wire [2:0] tmds_d_p,tmds_d_n;
SV
sed -n '/^reg \[10:0\] x=0/,/^    x1<=/p' "$g/top.v"
echo end
sed -n '/^wire vs =/,/tmds_d_n(tmds_d_n));/p' "$g/top.v"
cat <<'SV'
integer count=0,payload=0,ticks=0,active=0;
initial begin
 repeat(4) @(negedge pclk);
 rst=0;
 repeat(420002) @(negedge pclk);
 for(integer line=0;line<525;line++)begin
  for(integer px=0;px<800;px++)begin
   if(video.x!=px || video.y!=line || video.de!=(px<640 && line<480) ||
      video.hs!=(px<656 || px>=752) || video.vs!=(line<490 || line>=492))
       $fatal(1,"timing at %d,%d",px,line);
   if(video.sample_tick)ticks++;
   if(video.mode==3)payload++;
   if(video.mode==1)active++;
   @(negedge pclk);
  end
 end
 if(video.x!=0 || video.y!=0 || active!=307200 || payload!=16800 || ticks!=800)$fatal;
 $display("PASS 800x525 exact XY, DE, HS and VS, 307200 active pixels, 16800 packet symbols, 800 audio ticks");
 $finish;
end
endmodule
SV
sed -n "/^module OSER10/,\$p" sim/islands_tb.sv
} >"$d/raster.sv"
verilator --binary --timing -Wno-fatal --top-module raster -j 4 --Mdir "$d/raster" "$g/vga_tx.sv" "$d"/packets/*.sv "$d/raster.sv" >"$d/raster.log" 2>&1
"$d/raster/Vraster"
