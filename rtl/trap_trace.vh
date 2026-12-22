// Injected inside the pinned VexRiscv module, observation only.
// The I-cache has one outstanding 64-byte line with 16 response beats.
reg [31:0] retired,entries,waiting,pc_last,first_epc,first_tval,vector_at_trap,
           target_pc,target_word,first_after,last_fetch;
reg [4:0] beats;
reg [4:0] first_cause;
reg seen,capture_csr,decoded,resumed;
wire trap_entry=when_CsrPlugin_l1315 && when_CsrPlugin_l1323;
wire [31:0] vector_now={CsrPlugin_mtvec_base,CsrPlugin_mtvec_mode};
always @(posedge debugCd_external_clk) begin
    if(systemCd_logic_outputReset) begin
        retired<=0; entries<=0; waiting<=0; beats<=0;
        seen<=0; capture_csr<=0; decoded<=0; resumed<=0;
    end else begin
        if(writeBack_arbitration_isFiring) begin
            retired<=retired+1'b1;
            pc_last<=writeBack_PC;
            if(seen && !resumed) begin
                first_after<=writeBack_PC;
                resumed<=1;
            end
        end
        if(beats!=0) waiting<=waiting+1'b1;
        if(iBus_cmd_valid && iBus_cmd_ready) begin
            beats<=16;
            last_fetch<=iBus_cmd_payload_address;
        end else if(iBus_rsp_valid) beats<=beats-1'b1;
        if(trap_entry) entries<=entries+1'b1;
        capture_csr<=trap_entry && !seen;
        if(trap_entry && !seen) begin
            seen<=1;
            vector_at_trap<=vector_now;
            target_pc<=CsrPlugin_jumpInterface_payload;
        end
        if(capture_csr) begin
            first_epc<=CsrPlugin_mepc;
            first_tval<=CsrPlugin_mtval;
            first_cause<={CsrPlugin_mcause_interrupt,CsrPlugin_mcause_exceptionCode};
        end
        if(seen && !decoded && decode_arbitration_isValid && decode_PC==target_pc) begin
            decoded<=1;
            target_word<=decode_INSTRUCTION;
        end
    end
end
// Freeze counters together on a read of the signature byte.
reg [31:0] r_snap,t_snap,w_snap;
always @(posedge debugCd_external_clk) if(trace_snap) begin
    r_snap<=retired; t_snap<=entries; w_snap<=waiting;
end
wire [511:0] view_data={
    32'h39504354, last_fetch, first_after, target_word, target_pc,
    first_tval, {first_cause[4],27'b0,first_cause[3:0]},first_epc,
    vector_at_trap,vector_now,pc_last,w_snap,t_snap,r_snap,
    {16'b0,beats,8'b0,resumed,decoded,seen},32'h39425054};
assign trace_byte=view_data[trace_index*8+:8];
