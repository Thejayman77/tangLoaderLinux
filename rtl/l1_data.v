// GW2A binding for the pinned VexRiscv 4 KiB data RAM.
// Each primitive spans all 1024 addresses. No depth mux or output pipeline.
// The generic implementation remains the independent simulation reference.
module Ram_1w_1rs #(
    parameter wordCount=0, wordWidth=0, clockCrossing=0, technology="auto",
    readUnderWrite="dontCare",wrAddressWidth=0,wrDataWidth=0,wrMaskWidth=0,
    wrMaskEnable=0,rdAddressWidth=0,rdDataWidth=0,rdLatency=1
)(input wr_clk,wr_en, input [3:0] wr_mask,input [9:0] wr_addr,input [31:0] wr_data,
  input rd_clk,rd_en,rd_dataEn,input [9:0] rd_addr,output [31:0] rd_data);
    if (wordCount!=1024 || wordWidth!=32 || clockCrossing || wrAddressWidth!=10 ||
        rdAddressWidth!=10 || wrDataWidth!=32 || rdDataWidth!=32 ||
        !wrMaskEnable || wrMaskWidth!=4 || rdLatency!=1) begin
        unsupported_l1_geometry invalid();
    end
    // Both ports are clocked by clk48. Hold both mux inputs and select
    // across a stalled read, even if the writer changes the same word.
    for(genvar h=0; h<4; h=h+1) begin: lane
        wire [31:0] q;
        wire write_lane=wr_en && wr_mask[h];
        wire collision=write_lane && wr_addr==rd_addr;
        reg forwarded;
        reg [7:0] saved;
        always @(posedge rd_clk) if(rd_en) begin
            forwarded<=collision;
            saved<=wr_data[8*h+:8];
        end
        SDPB #(.BIT_WIDTH_0(8),.BIT_WIDTH_1(8),.READ_MODE(1'b0)) l1_byte (
            .CLKA(wr_clk),.CEA(write_lane),.ADA({1'b0,wr_addr,3'b000}),
            .DI({24'b0,wr_data[8*h+:8]}),.BLKSELA(3'b000),.RESETA(1'b0),
            .CLKB(rd_clk),.CEB(rd_en && !collision),.ADB({1'b0,rd_addr,3'b000}),
            .DO(q),.BLKSELB(3'b000),.RESETB(1'b0),.OCE(1'b1));
        assign rd_data[8*h+:8]=forwarded ? saved : q[7:0];
    end
endmodule

module boot_sram(input clk,input [10:0] addr,input [3:0] we,
                 input [31:0] data,output [31:0] result);
    for(genvar h=0;h<4;h=h+1) begin: lane
        wire [31:0] q;
        SP #(.BIT_WIDTH(8),.READ_MODE(1'b0),.WRITE_MODE(2'b01)) boot_byte(
            .CLK(clk),.CE(1'b1),.OCE(1'b1),.RESET(1'b0),.BLKSEL(3'b000),
            .WRE(we[h]),.AD({addr,3'b000}),.DI({24'b0,data[8*h+:8]}),.DO(q));
        assign result[8*h+:8]=q[7:0];
    end
endmodule
