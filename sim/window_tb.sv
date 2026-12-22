`timescale 1ns/1ps
// Use the pinned platform's CL2 model. Offset its DQ window for round-trip
// delay. Sweep isolated and adjacent reads with distinct data each cycle.
module window;
    parameter real PERIOD=20.833333, DELAY=4.0;
    reg clk=0;
    always #(PERIOD/2) clk=~clk;
    reg [3:0] cmd=15;
    reg [10:0] a=0;
    wire [31:0] raw;
    // For adjacent READs the platform model retains the old word until
    // the next arrives. Mark the unguaranteed interval explicitly.
    reg guaranteed=0;
    always @(negedge clk) if(cmd==5) begin
        guaranteed <= #(PERIOD+6.0+DELAY) 1;
        guaranteed <= #(2*PERIOD+2.5+DELAY) 0;
    end
    wire [31:0] dq=guaranteed ? raw : 32'bz;
    sdram_model #(.T_AC(6.0+DELAY),.T_OH(2.5+DELAY)) ram(
        .clk(~clk),.cke(1'b1),.cs_n(cmd[3]),.ras_n(cmd[2]),.cas_n(cmd[1]),.we_n(cmd[0]),
        .a(a),.ba(2'b0),.dqm(4'b0),.dq(raw));
    wire [31:0] cap;
    for(genvar i=0;i<32;i++) begin
        sdr_bit pin(.tap(3'b000),.clk(clk),.wr(1'b0),.oe(1'b0),.dq(dq[i]),.rd(cap[i]));
    end
    reg [31:0] early;
    integer n=0,bad2=0,bad25=0,bad3=0;
    reg [31:0] want[0:2];
    reg [1:0] v=0;
    always @(posedge clk) begin
        early <= dq;

        v <= {v[0],cmd==5};
        want[0]<=ram.mem[a]; want[1]<=want[0]; want[2]<=want[1];
        if(v[1]) begin
            n=n+1;
            if(early!==want[1]) bad2=bad2+1;
            if(dq!==want[1]) bad3=bad3+1;
            #0.1;
            if(cap!==want[2]) bad25=bad25+1;
        end
    end
    task issue(input [3:0] op,input [10:0] addr);
        begin @(posedge clk); cmd<=op; a<=addr; end
    endtask
    // Launch in NBA, so monitor must associate command at the next rising edge.
    initial begin
        for(integer j=0;j<256;j++) ram.mem[j]=32'h6abc0000 ^ (j*32'h1c5b3);
        repeat(4) issue(15,0);
        issue(0,32); repeat(4) issue(15,0); issue(3,0); repeat(3) issue(15,0);
        for(integer j=0;j<64;j++) begin issue(5,j); if(j<32) repeat(5) issue(15,0); end
        repeat(8) issue(15,0);
        $display("period=%0.3f delay=%0.2f reads=%0d errors early=%0d falling=%0d late=%0d",PERIOD,DELAY,n,bad2,bad25,bad3);
        if(ram.errors || n!=64 || bad25!=0 || bad3!=64 || (PERIOD<18 && bad2!=64)) $fatal;
        $finish;
    end
endmodule
