// Classic Wishbone, byte offsets within the 1 KiB slave, system clock.
// One 32-bit read assembles four synchronous byte RAM reads.
module card_port #(parameter integer WAIT_BYTES=131072, BUSY_BYTES=450000)(
 input wire clk,reset,cyc,stb,we,
 input wire [3:0] sel, input wire [9:2] addr, input wire [31:0] wdata,
 output wire ack,output reg [31:0] rdata,
 input wire hold,committed,configure,high_capacity,
 input wire [31:0] base,sectors,input wire [127:0] cid,input wire cid_verified,
 input wire shell_idle,shell_cs_n,shell_sck,shell_mosi,miso,
 output wire block_shell,closing,granted,rejected,cs_n,sck,mosi,
 output reg irq,output wire host_owns,output wire done,output wire [2:0] error,
 input wire write_seal,output wire [127:0] pinned_cid,output wire writable,engine_idle,draining
);
 wire ready,valid,failed;
 wire [31:0] capacity;
 wire [7:0] data;
 reg [23:0] partial;
 reg [2:0] phase;
 wire active=cyc && stb;
 wire reading=active && !we && addr[9] && valid && granted;
 // Writes to the sector window must be 128 ordered full words.
 // A store to word zero begins a new sector, even after an aborted transfer.
 wire staging=active && we && addr[9] && ready && writable;
 wire stage=staging && sel==15;
 reg [7:0] words;
 wire [7:0] byte_in=wdata[phase[1:0]*8 +: 8];
 assign ack=active && (reading ? phase==4 : stage ? phase==3 : 1'b1);
 wire request=active && we && sel==15 && (addr==3 || addr==6) && ready;
 always @(posedge clk)begin
   if(reset || !writable || !committed || request || (phase!=0 && !active))words<=0;
   else if(staging)begin
     if(!stage || (phase==0 && addr[8:2]==0))words<=0;
     else if(ack)words<=words=={1'b0,addr[8:2]} ? words+8'd1 : 8'd0;
   end
 end
 assign host_owns=!block_shell && !closing;
 // Sticky level to the PLIC. W1C, with completion taking priority.
 always @(posedge clk)begin
   if(reset || hold || !committed)irq<=0;
   else if(done)irq<=1;
   else if(active && we && addr==4 && sel[0] && wdata[0])irq<=0;
 end
 always @(posedge clk)begin
   if(reset || (!reading && !stage) || ack)phase<=0;
   else begin
     phase<=phase+1'b1;
     partial<={data,partial[23:8]};
   end
 end
 always @* begin
   case(addr)
    0:rdata=32'h544c524f;
    1:rdata=capacity;
    2:rdata={28'd0,granted,failed,valid && granted,ready};
    4:rdata={31'd0,irq};
    6:rdata={31'd0,writable};
    5:rdata={29'd0,error};
    default:rdata=reading && ack ? {data,partial} : 0;
   endcase
 end
 card_ro #(.WAIT_BYTES(WAIT_BYTES),.BUSY_BYTES(BUSY_BYTES)) reader(clk,reset,hold,committed,configure,high_capacity,base,sectors,cid,cid_verified,
   capacity,failed,rejected,shell_idle,shell_cs_n,shell_sck,shell_mosi,block_shell,closing,
   granted,request,wdata,ready,done,valid,error,{addr[8:2],phase[1:0]},data,cs_n,sck,mosi,miso,
   write_seal,addr==6,words==128,stage,byte_in,pinned_cid,writable,engine_idle,draining);
endmodule
