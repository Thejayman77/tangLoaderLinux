// The host stages 16 consecutive bytes before the A5 seal. A token is
// immutable until a new held launch. Release evidence survives that hold
// only until the next setup begins. A pre-grant hold is never a receipt.
module card_identity(
 input wire clk,reset,hold,host_owns,configure,write_seal,released,
 input wire req,we,input wire [15:0] ca,input wire [7:0] wd,
 input wire [127:0] pinned_cid,output wire accept,
 output reg ack,output reg [7:0] rd
);
 reg [127:0] token;
 reg [4:0] count;
 reg locked,receipt,armed;
 wire nonce=ca[15:4]==12'h0b4;
 wire card=ca[15:4]==12'h0b5;
 wire start=req && we && ca==16'h0b10 && hold && host_owns && !locked;
 wire complete=count==16 && |token && !(&token);
 assign accept=!write_seal || (complete && !locked && armed);
 always @(posedge clk)begin
    ack<=req && (nonce || card || ca==16'h0b18 || ca==16'h0b19);
    if(nonce)rd<=token[127-ca[3:0]*8-:8];
    else if(card)rd<=pinned_cid[127-ca[3:0]*8-:8];
    else if(ca==16'h0b19)rd<=8'h37;
    else rd<={5'd0,receipt,complete,hold};
    if(reset)begin
       token<=0;count<=0;locked<=0;receipt<=0;armed<=0;
    end else begin
       if(!hold)begin locked<=0;armed<=0;receipt<=0;end
       else if(released)receipt<=1;
       else if(start)begin count<=0;token<=0;receipt<=0;armed<=1;end
       else if(configure)begin locked<=1;armed<=0;end
       else if(req && we && nonce && host_owns && armed && !locked)begin
          if(count<16 && ca[3:0]==count[3:0])begin
             token<={token[119:0],wd};
             count<=count+1'b1;
          end else count<=17;
       end
    end
 end
endmodule
