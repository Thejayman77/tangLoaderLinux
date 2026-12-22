// CP77. Boot keyboard report from the DOSPGA USB core, as the Linux core and the
// S3 previously received it from tl_usb.
//  - keys/strobe for keyboard.v: the report is registered first, and the strobe
//    follows on the next clock, so keyboard.v samples the new report.
//    Rollover reports (key codes 0x01) are dropped, as tl_usb drops them.
//  - pad (six clocks after the report): the S3's fixed keyboard map (build_keyboard_map): arrows, Enter A,
//    Esc B, X X, Z Y, Space Start, Tab Select, Q L, E R, Home, F12 Spare.
//  - S3 core registers 0x020..0x029 with tl_usb semantics: held pad, presses
//    latched since the last 0x024 read (0x025 high byte), and 2-bit press counts
//    taken at that read. No other address is acknowledged. Leaving 0x000
//    unacknowledged makes the S3 treat the core as having no tangLoader USB block.
module usb_keys(
 input wire clk,reset,report_valid,input wire [63:0] report,
 output reg [63:0] keys,output reg strobe,output reg [15:0] pad,
 input wire req,we,input wire [15:0] ca,output reg ack,output reg [7:0] rd
);
 // One key byte per clock against the 14 mapped codes (the S3 keyboard map).
 function automatic [15:0] bits(input [7:0] k);
   bits={k==8'h45,k==8'h4a,2'b00,k==8'h2c,k==8'h2b,k==8'h08,k==8'h14,
         k==8'h1d,k==8'h1b,k==8'h29,k==8'h28,k==8'h4f,k==8'h50,k==8'h51,k==8'h52};
 endfunction
 function automatic [31:0] count(input [31:0] c,input [15:0] rise);
   integer b;
   for(b=0;b<16;b=b+1)
     count[2*b+:2]=(rise[b] && c[2*b+:2]!=2'd3) ? c[2*b+:2]+2'd1 : c[2*b+:2];
 endfunction
 reg take,changed;
 reg [2:0] scan;
 reg [15:0] acc,presses,prev;
 reg [7:0] high;
 reg [31:0] counts,counts_q;
 wire [15:0] rise=pad & ~prev;
 wire hit=req && !we && ca[15:4]==12'h002 && ca[3:0]<=4'h9;
 always @(posedge clk)begin
   strobe<=take;
   take<=0;
   changed<=0;
   ack<=hit;
   if(reset)begin
     keys<=0;pad<=0;prev<=0;presses<=0;high<=0;counts<=0;counts_q<=0;strobe<=0;scan<=0;acc<=0;
   end else begin
     if(report_valid && report[23:16]!=8'h01)begin
       keys<=report;take<=1;scan<=1;acc<=0;
     end else if(scan!=0)begin
       // bytes 2..7 over six clocks; pad and changed together on the last
       if(scan==6)begin pad<=acc|bits(keys[63:56]);changed<=1;scan<=0;end
       else begin acc<=acc|bits(keys[8*(scan+1)+:8]);scan<=scan+1'b1;end
     end
     // presses use the pad of the clock after it is updated
     if(hit && ca[3:0]==4'h4)begin
       rd<=presses[7:0];high<=presses[15:8];counts_q<=counts;
       presses<=changed ? rise : 16'h0;
       counts<=changed ? count(32'd0,rise) : 32'd0;
     end else if(changed)begin
       presses<=presses|rise;
       counts<=count(counts,rise);
     end
     if(changed)prev<=pad;
     if(hit)case(ca[3:0])
       4'h0:rd<=pad[7:0];
       4'h1:rd<=pad[15:8];
       4'h2,4'h3:rd<=8'h00;
       4'h5:rd<=high;
       4'h6:rd<=counts_q[7:0];
       4'h7:rd<=counts_q[15:8];
       4'h8:rd<=counts_q[23:16];
       4'h9:rd<=counts_q[31:24];
       default:;
     endcase
   end
 end
endmodule
