// Optional v2 interface adjacent to B10..B13. Host must serialize its requests.
// B14 reads flags, B15 reads the generation. Write the sampled generation
// to B14 to begin, or to B15 to cancel. Stale commands have no effect.
module card_mailbox(
 input wire clk,reset,req,we,input wire [15:0] ca,input wire [7:0] wd,
 input wire [7:0] flags,generation,input wire [15:0] completed,read_completed,input wire [18:0] report,output reg ack,output reg [7:0] rd,
 output wire save,cancel
);
 wire hit=!reset && req && ca[15:2]==14'h2c5;
 wire count_hit=!reset && req && ca[15:1]==15'h5b0;
 wire result_hit=!reset && req && ca[15:2]==14'h2d9;
 wire command=hit && !ca[1] && we && wd==generation;
 assign save=command && !ca[0];
 assign cancel=command && ca[0];
 always @(posedge clk)begin
   ack<=hit || count_hit || result_hit;
   if(result_hit)case(ca[1:0])
     0:rd<=report[7:0];
     1:rd<={5'd0,report[10:8]};
     2:rd<=report[18:11];
     3:rd<=8'h40;
   endcase
   else
   if(count_hit)rd<=ca[0]?read_completed[15:8]:read_completed[7:0];
   else
   case(ca[1:0])
     0:rd<=flags;
     1:rd<=generation;
     2:rd<=completed[7:0];
     3:rd<=completed[15:8];
   endcase
 end
endmodule
