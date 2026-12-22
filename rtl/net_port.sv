// Point-to-point IP, one packet each way. All signals synchronous to clk48.
// Guest word offsets 0 status, 1 FIFO, 2 publish TX, 3 consume RX, 4 abort TX.
// Host 700000 + offset = RX byte, 700800 + length = commit strobe.
// Host 7000..75db = TX data, 7800/1 = TX size, 7802 = drop TX.
// A disabled port drops both packets. Never enable during loading or maintenance.
module net_port(
 input wire clk,enable,
 input wire access,write,input wire [2:0] regno,input wire [31:0] value,
 output wire [31:0] result,
 input wire stream,input wire [23:0] addr,input wire [7:0] data,
 input wire req,we,input wire [15:0] ca,input wire [7:0] wd,
 output reg hit,output wire [7:0] rd
);
 localparam [10:0] MTU=1500;
 reg [7:0] tx[0:2047],rx[0:2047];
 reg [10:0] txlen,rxlen,pos;
 reg sent,ready,bad,overflow;
 reg [7:0] rxbyte,txbyte,status;
 reg payload;
 wire add=enable && access && write && regno==1 && !sent;
 wire pop=enable && access && !write && regno==1 && ready && pos<rxlen;
 wire [10:0] nextpos=pop ? pos+1'b1 : pos;
 wire incoming=enable && stream && addr[23:12]==12'h700 && !ready;
 wire [10:0] index=addr[10:0];
 wire [10:0] published=sent ? txlen : 0;
 wire [10:0] available=ready ? rxlen : 0;
 assign result=!enable ? 0 : regno==0 ? {16'h4e31,4'd0,sent,available} :
     regno==1 && ready && pos<rxlen ? {24'd0,rxbyte} : 0;
 assign rd=payload ? txbyte : status;
 always @(posedge clk) begin
    // Synchronous prefetch. Each RAM writes whole bytes only.
    if(add && txlen<MTU)tx[txlen]<=value[7:0];
    if(incoming && !addr[11] && index<MTU)rx[index]<=data;
    if(sent)txbyte<=tx[ca[10:0]];
    if(ready || (incoming && addr[11]))rxbyte<=rx[nextpos];
    hit<=enable && req && (ca[15:11]==5'he || ca[15:2]==14'h1e00);
    payload<=sent && ca[15:11]==5'he && ca[10:0]<txlen;
    case(ca)
      16'h7800: status<=published[7:0];
      16'h7801: status<={5'd0,published[10:8]};
      16'h7802: status<={7'd0,ready};
      default: status<=0;
    endcase
    if(!enable)begin
       txlen<=0;rxlen<=0;pos<=0;sent<=0;ready<=0;bad<=0;overflow<=0;
    end else begin
       if(sent)begin
          if(req && we && ca==16'h7802 && wd==1)begin sent<=0;txlen<=0;end
       end else if(add)begin
          if(txlen<MTU)txlen<=txlen+1'b1;
          else overflow<=1;
       end else if(access && write && (regno==2 || regno==4))begin
          if(regno==2 && !overflow && txlen>=20 && value=={21'd0,txlen})sent<=1;
          else begin txlen<=0;overflow<=0;end
       end
       if(ready)begin
          pos<=nextpos;
          if(access && write && regno==3)begin ready<=0;rxlen<=0;pos<=0;end
       end else if(incoming)begin
          if(addr[11])begin
             if(!bad && index==rxlen && index>=20)ready<=1;
             else begin rxlen<=0;bad<=0;end
          end else if(index==0)begin rxlen<=1;bad<=0;end
          else if(index==rxlen && index<MTU)rxlen<=rxlen+1'b1;
          else bad<=1;
       end
    end
 end
endmodule
