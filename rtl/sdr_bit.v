// Q1 samples on k+2.5 and transfers on k+3 inside the input cell.
// Q0 is the earlier k+2 control, also transferred on k+3.
module sdr_bit(input clk, input wr, input oe, input [2:0] tap, inout dq, output rd);
    reg drive, data;
    wire di, delayed, early, normal;
    always @(posedge clk) begin
        data <= wr;
        drive <= oe;
    end
    IOBUF pad(.I(data),.OEN(~drive),.O(di),.IO(dq));
    IODELAY #(.C_STATIC_DLY(0)) delay_cell(.DI(di),.DO(delayed),.DF(),
        .SDTAP(tap[1]),.SETN(1'b0),.VALUE(tap[0]));
    IDDR capture(.D(delayed),.CLK(clk),.Q0(early),.Q1(normal));
    assign rd=tap[2]?early:normal;
endmodule
