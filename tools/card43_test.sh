#!/bin/bash
set -euo pipefail
d=.work/boot43
verilator --lint-only -Wall -DTL_FAST_READ --top-module card_session rtl/card_{session,port,ro}.sv
for top in card_ro card_setup card_write card_session; do
  iverilog -g2012 -DTL_FAST_READ -s ${top}_tb -o "$d/$top" .work/card-ro/{jtag,tl_shell}.v rtl/card_{session,mailbox,setup,port,ro}.sv sim/${top}_tb.sv
  vvp "$d/$top"
done
