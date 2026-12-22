// F11 is a local-only latch. No shell operation can arm it.
// One pending input byte. A slow guest never blocks the physical keyboard.
module dev_console(input clk,reset,enable,input [63:0] keys,input strobe,
 input [7:0] physical,input physical_valid,output physical_ready,
 input ready,output [7:0] rx,output rx_valid,input valid,input [7:0] tx,
 input req,we,input [15:0] ca,input [7:0] wd,output reg ack,output [7:0] rd);
 reg armed,down,pending;
 reg [15:0] epoch=0;
 reg [23:0] count;
 reg [7:0] inject,meta,byte_out;
 reg ring_read;
 reg [7:0] ring [0:2047];
 wire f11=keys[23:16]==68 || keys[31:24]==68 || keys[39:32]==68 ||
          keys[47:40]==68 || keys[55:48]==68 || keys[63:56]==68;
 wire toggle=strobe && f11 && !down;
 wire active=enable && armed && !reset && !toggle;
 wire page=ca[15:3]==13'hf20; // 7900
 wire send=active && pending && !physical_valid;
 assign rx=physical_valid?physical:inject;
 assign rx_valid=physical_valid || send;
 assign physical_ready=ready;
 assign rd=ring_read?byte_out:meta;
 always @(posedge clk) begin
    if(reset)down<=1;
    else if(strobe)down<=f11;
    if(reset || !enable)armed<=0;
    else if(toggle)begin
        armed<=!armed;
        if(!armed)epoch<=epoch+1'b1;
    end
    if(!active)begin count<=0;pending<=0;end
    else begin
        if(valid)count<=count+1'b1;
        if(send && ready)pending<=0;
        if(req && we && ca==16'h7901 && !pending)begin inject<=wd;pending<=1;end
    end
    if(active && valid)ring[count[10:0]]<=tx;
    byte_out<=ring[ca[10:0]];
    ring_read<=active && ca[15:11]==5'h10;
    ack<=req && (page || (!we && active && ca[15:11]==5'h10));
    case(ca[2:0])
     0:meta<={6'b110100,active,active && !pending};
     1:meta<=0;
     2:meta<=epoch[7:0];
     3:meta<=epoch[15:8];
     4:meta<=count[7:0];
     5:meta<=count[15:8];
     6:meta<=count[23:16];
     default:meta<=8'h49;
    endcase
 end
endmodule
