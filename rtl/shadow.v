// Diagnostic only. Capture concurrent CPU, RAM and L2 requests in one record.
// The shadow reflects all prior writes to 3fd, including other tags.
module cache_watch(
 input clk,reset,stop,input [31:0] pc,eff,phys,store,ex_addr,
 input [7:0] rs2,input ex,ex_wr,ex_fire,wb,wb_wr,fire,hit,
 input [3:0] mask,input ram_we,fill,input [9:0] wa,input [31:0] di,
 input [3:0] be,input re,transfer,input [9:0] ra,input [31:0] raw,b,
 input bus,bus_wr,input [29:0] addr,input [3:0] sel,input [31:0] bus_data,
 input req,we,input [15:0] ca,input [7:0] wd,output reg selected,output [7:0] rd);
 reg [31:0] shadow;
 reg [9:0] prev_ra;
 reg [8:0] ptr,page;
 reg [5:0] lane;
 reg full,frozen,armed;
 wire update=ram_we && wa==10'h3fd;
 wire sample=update || (ram_we && fill && wa[9:4]==6'h3f) ||
      (bus && addr[29:4]==26'h101f73f) || (wb && eff[11:2]==10'h3fd) ||
      (ex && ex_addr[11:2]==10'h3fd) || (transfer && prev_ra==10'h3fd) ||
      (pc==32'h407c0708 && wb);
 wire [31:0] flags={rs2,ex_fire,ex_wr,ex,fire,wb_wr,wb,hit,transfer,
                     bus,bus_wr,ram_we,fill,sel,mask,be};
 wire [415:0] packet={{12'd0,prev_ra,wa},flags,ex_addr,{addr,2'b00},bus_data,b,raw,shadow,di,store,phys,eff,pc};
 reg [415:0] stage;
 reg push,freeze_next;
 wire [415:0] q;
 wire [31:0] meta={8'hd3,4'd0,full,frozen,ptr,page};
 wire [511:0] view={meta,64'd0,q};
 assign rd=view[8*lane+:8];
 always @(posedge clk)begin
   if(re)prev_ra<=ra;
   if(update)for(integer k=0;k<4;k=k+1)
     if(be[k])shadow[k*8+:8]<=di[k*8+:8];
   stage<=packet;
   push<=sample;
   freeze_next<=stop;
   lane<=ca[5:0];
   selected<=req && !we && ((armed && ca[15:6]==10'h30) || ca[15:2]==14'h323);
   if(ca[15:2]==14'h323)lane<={4'hf,ca[1:0]};
   if(reset)begin
     ptr<=0;page<=0;full<=0;frozen<=0;armed<=0;push<=0;freeze_next<=0;selected<=0;shadow<=0;
   end else begin
     if(push && !frozen)begin ptr<=ptr+1'b1;if(&ptr)full<=1;end
     if(freeze_next)frozen<=1;
     if(frozen && req && we && ca==16'hc81)begin
       armed<=wd[7:1]==7'h08;page[8]<=wd[0];
     end
     if(frozen && req && we && ca==16'hc80)page[7:0]<=wd;
   end
 end
 for(genvar i=0;i<13;i=i+1)begin: probe
    SDPB #(.BIT_WIDTH_0(32),.BIT_WIDTH_1(32),.READ_MODE(1'b0)) event_ram (
       .CLKA(clk),.CEA(push && !frozen && !reset),.ADA({ptr,5'b01111}),
       .DI(stage[32*i+:32]),.BLKSELA(3'd0),.RESETA(1'b0),
       .CLKB(clk),.CEB(req && armed),.ADB({page,5'b0}),
       .DO(q[32*i+:32]),.BLKSELB(3'd0),.RESETB(1'b0),.OCE(1'b1));
 end
endmodule
