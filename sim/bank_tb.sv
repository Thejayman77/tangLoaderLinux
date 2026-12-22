// Reproduce the old mapping. A successful reproduction means a BAD netlist.
module bank_tb;
reg clk=0,rd=0,we=0,bank=0;
reg [31:0] data;
wire sel;
Ram_1w_1rs dut(.clk48(clk),.when_DataCache_l664(rd),
`ifdef CP8_BANK
 .memory_to_writeBack_IS_DBUS_SHARING_15(1'b1),
 .stage0_dataColisions_0_4(~we),
`else
 .memory_to_writeBack_IS_DBUS_SHARING_8(1'b1),
 .stage0_dataColisions_0_8(1'b0),.dataCache_1_io_cpu_execute_refilling(1'b1),
 .dBus_rsp_regNext_valid(we),
`endif
 .dataCache_1_io_cpu_execute_address({bank,9'd8}),
 .dataWriteCmd_payload_data(data),.dataWriteCmd_payload_mask(4'hf),
 .dataWriteCmd_payload_address(4'd8),.dataCache_1_io_mem_cmd_payload_address({bank,5'd0}),
 .\ram_block_ADBREG_G[9] (sel));
wire [31:0] lo=dut.ram_block_ram_block_0_0_s.DO;
wire [31:0] hi=dut.ram_block_ram_block_1_0_s.DO;
reg delayed;
always @(posedge clk)delayed<=sel;
task tick;begin #10 clk=1; #10 clk=0;end endtask
initial begin
    tick();
    we=1;data=32'h407c9b58;tick();
    bank=1;data=32'hffffa390;tick();
    we=0;rd=1;bank=0;tick();
    bank=1;tick();
    $display("low=%h high=%h select=%b delayed=%b observed=%h aligned=%h",lo,hi,sel,delayed,sel?hi:lo,delayed?hi:lo);
    if({lo,hi,sel,delayed}!=={32'h407c9b58,32'hffffa390,2'b10})$fatal;
    $finish;
end
endmodule
