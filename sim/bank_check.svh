// Model the synthesized two SDPBs with registered outputs and a single
// selector flop. Compare against the original two-stage data path.
reg [9:0] bank_addr;
reg [31:0] low_out,high_out;
reg bank_b;
wire [31:0] selected=bank_addr[9]?high_out:low_out;
always @(posedge clk) begin
    if (`DC.ways_0_data_rd_en) bank_addr<=`DC.dataReadCmd_payload;
    if (`DC.when_DataCache_l821_1) begin
        bank_b<=bank_addr[9];
        low_out<=`DC.ways_0_data.ram_block[{1'b0,bank_addr[8:0]}];
        high_out<=`DC.ways_0_data.ram_block[{1'b1,bank_addr[8:0]}];
    end
    if (`CPU.writeBack_arbitration_isFiring && `CPU.writeBack_PC==32'h407c79ec) begin
        $display("load PC=%h address=%h RTL=%h stageB_bank=%b selector=%b low=%h high=%h single_selector=%h",
         `CPU.writeBack_PC,`CPU.dataCache_1_io_cpu_writeBack_address,`DC.stageB_dataReadRsp_0,bank_b,bank_addr[9],low_out,high_out,selected);
    end
    if (`CPU.writeBack_arbitration_isFiring && `CPU.writeBack_PC==32'h407c7a10) begin
        $display("mtvec=%h",`CPU.vector_now);
        $fflush();
    end
end
