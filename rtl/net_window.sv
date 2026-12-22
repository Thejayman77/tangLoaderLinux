// A separate Wishbone subwindow, 0xf0008100..11f. Never select both slaves.
// Only the network-enabled Linux driver arms the endpoint. Normal boot SHA,
// SD and the unmodified maintenance image have no dependency on packets.
module net_window(
 input wire clk,reset,normal,cyc,stb,we,input wire [3:0] sel,
 input wire [9:2] addr,input wire [31:0] wdata,output wire disk_cyc,
 input wire disk_ack,input wire [31:0] disk_data,
 output wire ack,output wire [31:0] rdata,
 input wire stream,input wire [23:0] stream_addr,input wire [7:0] data,
 input wire req,cwe,input wire [15:0] ca,input wire [7:0] wd,
 output wire hit,output wire [7:0] rd
);
 wire selected=addr[9:5]==5'b01000;
 wire active=cyc && stb && selected;
 wire word_access=active && sel==4'hf;
 wire [31:0] result;
 reg armed;
 always @(posedge clk)begin
   if(reset || !normal)armed<=0;
   else if(word_access && we && addr[4:2]==5)armed<=wdata==32'h4e31;
 end
 assign disk_cyc=cyc && !selected;
 assign ack=selected ? active : disk_ack;
 assign rdata=selected ? result : disk_data;
 net_port packets(clk,armed && !reset && normal,word_access,we,addr[4:2],wdata,
                  result,stream,stream_addr,data,req,cwe,ca,wd,hit,rd);
endmodule
