#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .work/rw34
verilator --lint-only -Wall --top-module card_session rtl/card_{session,port,ro}.sv
iverilog -g2012 -s card_session_tb -o .work/rw34/session rtl/card_{session,mailbox,port,ro,setup}.sv sim/card_session_tb.sv
vvp .work/rw34/session
