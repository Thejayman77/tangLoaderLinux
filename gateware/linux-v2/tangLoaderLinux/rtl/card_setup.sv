// Controller sends 24 bytes (base, length, CID, each MSB first) during hold.
// Seal once per hold. Partial or overlong descriptors cannot arm a grant.
module card_setup #(parameter bit ENABLE_RW=0)(
 input wire clk,reset,hold,host_owns,granted,rejected,
 input wire req,we,input wire [15:0] ca,input wire [7:0] wd,
 output reg ack,output reg [7:0] rd,
 output wire configure,high_capacity,cid_verified,
 output wire [31:0] base,sectors,output wire [127:0] cid,output wire write_seal,input wire draining
);
 wire hit=req && ca[15:2]==14'h2c4;
 reg [191:0] descriptor;
 reg [4:0] count;
 reg sealed;
 wire accept=hit && we && hold && host_owns && !sealed && !reset;
 assign configure=accept && ca[1:0]==2 && count==24;
 assign write_seal=ENABLE_RW && wd==8'ha5;
 assign high_capacity=wd==8'ha3 || write_seal;
 assign cid_verified=high_capacity || wd==8'ha2;
 assign {base,sectors,cid}=descriptor;
 always @(posedge clk)begin
    ack<=hit;
    case(ca[1:0])
      0:rd<=8'h53;
      1:rd<={3'b0,count};
      2:rd<={3'd0,ENABLE_RW && draining,sealed && !rejected,rejected,granted,host_owns};
      3:rd<=ENABLE_RW ? 8'h02 : 8'h01;
    endcase
    if(reset || !hold)begin count<=0;sealed<=0;end
    else if(accept)case(ca[1:0])
      0:count<=0;
      1:begin
        descriptor<={descriptor[183:0],wd};
        if(count<25)count<=count+1'b1;
      end
      2:sealed<=configure;
      default:;
    endcase
 end
endmodule
