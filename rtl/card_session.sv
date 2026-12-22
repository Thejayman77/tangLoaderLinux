// Version 2 pilot. All signals synchronous. Save and cancel are one-cycle
// controller strobes. No host action can synthesize a guest acknowledgement.
module card_session(
 input wire clk,reset,cyc,stb,we,
 input wire [3:0] sel,input wire [9:2] addr,input wire [31:0] wdata,
 output wire ack,output wire [31:0] rdata,
 input wire hold,committed,configure,high_capacity,
 input wire [31:0] base,sectors,input wire [127:0] cid,input wire cid_verified,
 input wire shell_idle,shell_cs_n,shell_sck,shell_mosi,miso,
 output wire block_shell,closing,granted,rejected,cs_n,sck,mosi,
 output wire irq,host_owns,done,output wire [2:0] error,
 input wire write_seal,output wire [127:0] pinned_cid,output wire writable,engine_idle,draining,
 input wire save,cancel,guest_reset_request,
 output wire safe_hold,safe_reset,released,
 output reg [18:0] report,output reg [15:0] completed,read_completed,output reg [7:0] generation,output wire [7:0] flags
);
 localparam RUN=0,FREEZE=1,SAVED=2,THAW=3,FAILED=4;
 reg [2:0] phase;
 reg guarded,restarting,blocked,write_pending;
 wire wr=cyc && stb && we && sel==15;
 wire reboot=wr && addr==9 && wdata==1;
 wire [10:0] request={restarting,phase==THAW,phase==FREEZE,generation};
 wire reply=wr && addr==8 && wdata[31:12]==0 && wdata[10:0]==request;
 wire [31:0] data;
 assign released=guarded && phase==SAVED && engine_idle;
 assign safe_hold=hold && (!guarded || released);
 assign safe_reset=guest_reset_request && (!guarded || (released && restarting));
 assign flags={blocked,draining,restarting,phase==FAILED,phase==THAW,released,phase==FREEZE,guarded};
 // Guest-only result. The same session token survives a safe hold.
 // Configure starts a new launch. First terminal result is immutable.
 always @(posedge clk)begin
   if(reset || (safe_hold && configure))report<=0;
   else if(wr && addr==10 && guarded && writable && phase==RUN &&
           !save && !safe_hold && !restarting && report[10:8]!=7 &&
           wdata[31:11]==0 && wdata[10:8]!=0 &&
           (wdata[10:8]==7 || wdata[7:0]<=100))
     report<={generation,wdata[10:0]};
 end
 assign rdata=addr==10 ? {21'b0,report[10:0]} : addr==7 ? {21'b0,request} : data;
 // From ACK through hold, suppress new requests even if guest software
 // misbehaves. Only a controller cancel can reopen for thaw.
 wire port_ack;
 wire permit=phase!=SAVED;
 card_port disk(.hold(safe_hold),.cyc(cyc && permit),.rdata(data),.ack(port_ack),.*);
 assign ack=permit ? port_ack : cyc && stb;
 always @(posedge clk) begin
   if(reset || safe_hold)begin
     blocked<=0;completed<=0;read_completed<=0;write_pending<=0;
   end else begin
     if(guest_reset_request && !safe_reset)blocked<=1;
     if(done && write_pending && error==0)completed<=completed+1'b1;
     if(done && !write_pending && error==0)read_completed<=read_completed+1'b1;
     if(done)write_pending<=0;
     if(wr && permit && engine_idle && writable && (addr==6 || addr==3))
       write_pending<=addr==6;
   end
   if(reset)begin
     generation<=0;phase<=RUN;guarded<=0;restarting<=0;
   end else if(safe_hold)begin
     phase<=RUN;guarded<=0;restarting<=0;
   end else begin
     if(writable)guarded<=1;
     if(guarded)begin
       if(reboot && !restarting)begin
         // A completed freeze also covers reboot. Preserve any release
         // already observed by the host, even if it is about to hold.
         restarting<=1;
         if(phase!=SAVED)begin generation<=generation+1'b1;phase<=FREEZE;end
       end else if(cancel && !restarting && phase!=RUN && phase!=THAW)phase<=THAW;
       else if(save && phase==RUN)begin generation<=generation+1'b1;phase<=FREEZE;end
       else if(reply && (phase==FREEZE || phase==THAW))begin
         if(wdata[11] || !writable || (phase==FREEZE && !engine_idle))phase<=FAILED;
         else phase<=phase==FREEZE ? SAVED : RUN;
       end
     end
   end
 end
endmodule
