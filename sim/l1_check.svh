// The generated cache RAM addresses use bits 11:6 of the byte address.
`define CPU soc.VexRiscvLitexSmpCluster_Cc1_Iw32Is4096Iy1_Dw32Ds4096Dy1_ITs4DTs4_Ood_Wm.cores_0_cpu_logic_cpu
`define IC `CPU.IBusCachedPlugin_cache
`define DC `CPU.dataCache_1
reg [63:0] i_seen=0, d_seen=0;
reg first=1;
always @(posedge clk) begin
    if (rst || `CPU.systemCd_logic_outputReset) begin
        i_seen <= 0; d_seen <= 0; first <= 1;
    end else if (first) begin
        if (`IC.lineLoader_write_tag_0_valid && !`IC.lineLoader_write_tag_0_payload_data_valid)
            i_seen[`IC.lineLoader_write_tag_0_payload_address] <= 1;
        if (`DC.tagsWriteCmd_valid && `DC.tagsWriteCmd_payload_way[0] && !`DC.tagsWriteCmd_payload_data_valid)
            d_seen[`DC.tagsWriteCmd_payload_address] <= 1;
        if (`NET(probe_probe_ram_bus_cyc) && `NET(probe_probe_ram_bus_stb)) begin
            if (!(&i_seen && &d_seen)) $fatal(1,"L1 incomplete I=%h D=%h", i_seen,d_seen);
            $display("L1 invalidated before ROM fetch I=%h D=%h",i_seen,d_seen);
            first <= 0;
        end
    end
end
`ifdef BANK_CHECK
`include "bank_check.svh"
`endif
`ifdef TRACE_PRINTK
`include "printk.svh"
`endif
`ifdef SBI_RETURN
`include "sbi_return.svh"
`endif
`undef DC
`undef IC
`ifdef RETIRE_TRACE
integer tracefd;
initial tracefd=$fopen("rtl.trace","w");
always @(posedge clk) if(!guest_rst && `CPU.lastStageIsFiring)
 $fdisplay(tracefd,"%08h %02h %08h",`CPU.lastStagePc,
    `CPU.lastStageRegFileWrite_valid ? `CPU.lastStageRegFileWrite_payload_address : 5'b0,
    `CPU.lastStageRegFileWrite_valid ? `CPU.lastStageRegFileWrite_payload_data : 32'b0);
`endif
`undef CPU
