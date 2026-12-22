#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
d=.work/vga-test
mkdir -p "$d"
sed -e 's/terminal t(/terminal #(.COLS(80),.ROWS(30)) t(/' -e 's/i<128/i<80/' \
 -e 's/verify(0,0,"9");verify(30,0,"9");verify(31,0,"d");verify(31,4,32);/verify(0,0,"1");verify(28,0,"9");verify(29,0,"d");verify(29,4,32);/' \
 -e 's/39 scrolls/41 scrolls/' sim/terminal_tb.sv >"$d/terminal_tb.sv"
for tb in sim/terminal_tb.sv "$d/terminal_tb.sv"; do
  iverilog -g2012 -s terminal_tb -o "$d/tt" rtl/terminal.v rtl/keyboard.v "$tb"
  vvp "$d/tt"
done
sed -e 's/1199/524/g;s/1535/799/g;s/639/524/g;s/1536\*640/800*525/g;s/20480/16800/g;s/614400/307200/g' \
 -e 's/.H_TOTAL(1536),.V_TOTAL(640)/.H_TOTAL(800),.V_TOTAL(525),.H_ACTIVE(640),.V_ACTIVE(480),.PIXEL_HZ(25200000.0)/' \
 -e 's/x<1024 \&\& y<600/x<640 \&\& y<480/;s/\.hs(1.b1),\.vs(1.b1)/.hs(!(x>=656 \&\& x<752)),.vs(!(y>=490 \&\& y<492))/' sim/islands_tb.sv >"$d/islands_tb.sv"
sed -e 's|^cd .*|cd "$PWD"|' -e 's|sim/islands_tb.sv|.work/vga-test/islands_tb.sv|;s|.work/islands|.work/vga-test/islands|g;s|.work/packets|.work/vga-test/packets|g' tools/islands.sh >"$d/packets.sh"
bash "$d/packets.sh"
