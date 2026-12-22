`ifdef PREFIXED
`define NET(sig) soc.__main___``sig
`elsif SOC_PREFIX
`define NET(sig) soc.soc_``sig
`else
`define NET(sig) soc.sig
`endif
// Functional models for board pads only. SDRAM clock samples opposite sys.
module ODDR(input CLK,D0,D1,TX,output Q0,Q1);
 assign Q0=CLK?D0:D1;
 assign Q1=TX;
endmodule
module bench(
`ifdef STREAM
    output fpga_drive,run,dvi,reboot_pending, output [2:0] tap,
    input hold, wr, req, we, input [23:0] offset, input [7:0] byte_in, wd,
    input [15:0] ca, output ready, ack, output guest_reboot, output guest_active_reset, output [1:0] status, output [7:0] rd,
`endif
    output [31:0] wb,output wb_ack,output rdr, output [31:0] sampled,output sample_valid, input clk,rst, input [31:0] din, input drive, output [31:0] dout,
    output [10:0] addr,output [1:0] bank, output [3:0] mask,cmd,
    output txv,output [7:0] tx, input rxv,input [7:0] rx,output rxr);
`ifdef STREAM
    `include "stream_ports.svh"
    assign fpga_drive=soc.sdr_bit.drive;
`else
    wire guest_rst=rst;
`endif
    wire [31:0] dq;
    `include "l1_check.svh"
    assign sampled=`NET(dfi_p0_rddata); assign sample_valid=`NET(dfi_p0_rddata_valid);
    assign wb=`NET(probe_wb_sdram_dat_r); assign wb_ack=`NET(probe_wb_sdram_ack); assign rdr=`NET(probe_port_rdata_valid);
    assign dq=drive?din:32'bz;
    assign dout=dq;
    wire cs,ras,cas,sdram_we,cke;
    assign cmd={cs|!cke,ras,cas,sdram_we};
    sipeed_tang_nano_20k soc(.clk27(clk),.soc_reset(guest_rst),
`ifdef STREAM
`ifdef BOOT_TRACE
        `include "../rtl/inspect_ports.vh"
`endif
        .guest_reboot(guest_reboot),.boot_word(word),.tap(tap),.boot_report(report),.boot_report_we(report_we),
        .boot_flags({flags[31:8],run,flags[6:0]}),.boot_pop(pop),.boot_commit(commit),.boot_reject(reject),
`endif
        .O_sdram_addr(addr),.O_sdram_ba(bank),.O_sdram_dqm(mask),
        .O_sdram_cs_n(cs),.O_sdram_ras_n(ras),.O_sdram_cas_n(cas),.O_sdram_wen_n(sdram_we),
        .O_sdram_cke(cke),.O_sdram_clk(),.IO_sdram_dq(dq),
        .tx_valid(txv),.tx_data(tx),.tx_ready(1'b1),.rx_data(rx),.rx_valid(rxv),.rx_ready(rxr));
endmodule
