// Diagnostic build only. Capture CSR inputs at the same edge as exception entry.
// A guest reset invalidates the ring. No path back to guest control or memory.
module boot_history(
 input clk,reset,retire,wr,trap,exception,
 input [1:0] priv,input [3:0] cause,
 input [31:0] pc,insn,value,bad,
 input req,we,input [15:0] ca,input [7:0] wd,
 output reg hit,output [7:0] rd);
 reg [9:0] ptr;
 reg frozen,wrapped,armed;
 reg [7:0] page;
 reg [3:0] lane;
 reg [95:0] record_data;
 reg valid,stop;
 wire [95:0] data;
 wire [31:0] meta={8'hb4,4'd0,wrapped,frozen,ptr,page};
 wire [127:0] result={meta,data};
 assign rd=result[8*lane+:8];
 always @(posedge clk) begin
    // bit 1 denotes trap. bit 0 denotes an architectural write.
    record_data<={trap ? bad : value,
                  trap ? {~exception,25'd0,priv,cause} : insn,
                  pc[31:2],trap,!trap && wr};
    valid<=trap || retire;
    stop<=trap && exception && priv==1 && cause==13;
    lane<=ca[3:0];
    hit<=req && !we && (ca[15:2]==14'h322 || (armed && ca[15:6]==10'h31));
    if(ca[15:2]==14'h322)lane<={2'b11,ca[1:0]};
    if(reset) begin
        ptr<=0;frozen<=0;valid<=0;wrapped<=0;armed<=0;page<=0;hit<=0;
    end else begin
        if(valid && !frozen)begin
            ptr<=ptr+1'b1;
            if(&ptr)wrapped<=1;
            if(stop)frozen<=1;
        end
        // C80/C81 already acknowledged by the locked diagnostic. Writes
        // only change the view after a fault. C81 restores the UART view.
        if(frozen && req && we && ca[15:1]==15'h640) begin
            armed<=!ca[0];page<=wd;
        end
    end
 end
 for(genvar h=0;h<6;h=h+1)begin: slice
    wire [31:0] q;
    SDPB #(.BIT_WIDTH_0(16),.BIT_WIDTH_1(16),.READ_MODE(1'b0)) hist_ram (
       .CLKA(clk),.CEA(valid && !frozen && !reset),.ADA({ptr,4'b0011}),
       .DI({16'd0,record_data[16*h+:16]}),.BLKSELA(3'd0),.RESETA(1'b0),
       .CLKB(clk),.CEB(req && armed),.ADB({page,ca[5:4],4'b0}),
       .DO(q),.BLKSELB(3'd0),.RESETB(1'b0),.OCE(1'b1));
    assign data[h*16+:16]=q[15:0];
 end
endmodule
