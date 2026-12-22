// All inputs synchronous to clk48. A new hold restarts the guest once,
// allowing the ROM stub to run while the MCU keeps hold asserted.
module guest_reset(input clk48, input platform_reset, input hold, output reset);
    reg previous = 0;
    reg [3:0] remaining = 8;
    always @(posedge clk48) begin
        previous <= hold;
        if (platform_reset || (hold && !previous))
            remaining <= 8;
        else if (remaining != 0)
            remaining <= remaining - 1'b1;
    end
    assign reset = remaining != 0;
endmodule
