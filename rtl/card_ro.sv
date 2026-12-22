// Fenced SDHC handoff. The original A3 grant remains read-only. System clock domain, independent of guest
// pause/reset. Trusted host supplies a validated SDHC extent during hold.
// Only relative sector numbers cross from the guest. No raw SPI interface.
module card_ro #(parameter integer WAIT_BYTES=131072, BUSY_BYTES=450000)(
 input wire clk, reset, hold, committed, configure, high_capacity,
 input wire [31:0] base, sectors,
 input wire [127:0] cid, input wire cid_verified,
 output wire [31:0] capacity, output wire failed, output reg rejected,
 input wire shell_idle, shell_cs_n, shell_sck, shell_mosi,
 output wire block_shell, closing, granted,
 input wire request, input wire [31:0] index,
 output wire ready, output reg done, valid, output reg [2:0] error,
 input wire [8:0] offset, output wire [7:0] data,
 output wire cs_n, sck, mosi, input wire miso,
 input wire write_seal,write_request,full_sector,stage,
 input wire [7:0] stage_data, output wire [127:0] pinned_cid,output wire writable,engine_idle,draining
);
 localparam HOST=0, GUEST=1, RETURNING=2, HANDOFF=3;
 localparam IDLE=0, GAP=1, CMD=2, R1=3, TOKEN=4, PAYLOAD=5, CHECK_H=6, CHECK_L=7, TRAIL=8, DESELECT=9,
    WRITE_GAP=10, WRITE_TOKEN=11, SEND=12, SEND_H=13, SEND_L=14,
    DATA_RESPONSE=15, BUSY=16, STATUS_GAP=17, STATUS_R1=18, STATUS_R2=19;
 localparam RANGE=1, TIMEOUT=2, RESPONSE=3, CRC=4, CANCEL=5, DENIED=6, PROGRAM=7;
 reg [1:0] owner;
 reg [4:0] state;
 reg allow_write,writing,status_cmd,timed_out;
 assign writable=granted && allow_write;
 assign draining=writing && state==BUSY;
 assign engine_idle=state==IDLE;
 reg armed, fault, guest_cs, guest_clk;
 reg [31:0] first, count, argument;
 reg prior_hold, pinned;
 reg [127:0] identity, candidate;
 assign pinned_cid=identity;
 wire [32:0] limit={1'b0,base}+sectors;
 wire descriptor_ok=high_capacity && sectors!=0 && limit<=33'h100000000 &&
     cid_verified && |cid && !(&cid) && (!pinned || cid==identity);

 assign block_shell=owner!=HOST;
 assign closing=owner==HOST && armed && !hold && committed;
 assign granted=owner==GUEST && !hold && !fault;
 assign capacity=granted ? count : 0;
 assign failed=fault;
 assign ready=granted && state==IDLE && !fault;
 assign sck=block_shell ? guest_clk : shell_sck;
 assign cs_n=block_shell ? guest_cs : shell_cs_n;
 reg [47:0] tx;
 assign mosi=block_shell ? tx[47] : shell_mosi;
 reg [7:0] ram[0:511];
 reg [7:0] q, rx;
 reg [8:0] cursor;
 reg [15:0] crc;
 reg [7:0] crc_hi;
 reg [2:0] bits;
 reg [2:0] cmd_left;
 reg [1:0] div;
 // Read the same card at the loader's 12 MHz. Preserve the wall-time
 // timeout and leave CMD24, CMD13 and busy drain at the proven 6 MHz.
`ifdef TL_FAST_READ
 localparam integer READ_WAIT=2*WAIT_BYTES;
 wire fast_read=!writing && state!=DESELECT;
`else
 localparam integer READ_WAIT=WAIT_BYTES;
 wire fast_read=1'b0;
`endif
 wire edge_due=div==(fast_read ? 2'd1 : 2'd3);
 localparam integer MAX_WAIT=BUSY_BYTES>READ_WAIT ? BUSY_BYTES : READ_WAIT;
 localparam integer WAIT_BITS=$clog2((MAX_WAIT>512 ? MAX_WAIT : 512)+1);
 reg [WAIT_BITS-1:0] remaining;
 assign data=(valid && granted) ? q : 0;
 function automatic [15:0] crc_bit(input [15:0] c,input b);
   crc_bit={c[14:0],1'b0} ^ ((c[15]^b)?16'h1021:16'h0000);
 endfunction
 // The same byte-wide RAM serves both directions. During CMD24 its
 // read address is private. A hold cannot alter the buffered payload.
 always @(posedge clk) begin
   if(!reset && state==PAYLOAD && edge_due && guest_clk && bits==7)
     ram[cursor]<=rx;
   else if(stage && ready && writable)ram[offset]<=stage_data;
   else q<=ram[writing && !engine_idle ? cursor : offset];
 end
 task automatic finish(input [2:0] reason);
   begin
     error<=reason; tx<='1;
     if(reason!=0 && reason!=CRC)begin fault<=1;first<=0;count<=0;end
     guest_cs<=1; state<=TRAIL;
   end
 endtask
 always @(posedge clk) begin
   done<=0;prior_hold<=hold;
   if(reset)begin
     allow_write<=0;writing<=0;status_cmd<=0;timed_out<=0;pinned<=0;identity<=0;candidate<=0;rejected<=0;owner<=HOST; state<=IDLE; armed<=0; fault<=0;
     guest_cs<=1;guest_clk<=0;tx<='1;valid<=0;error<=0;
     first<=0;count<=0;bits<=0;div<=0;
   end else begin
     if(owner==HOST)begin
       valid<=0;
       if(hold && !prior_hold)armed<=0;
       if(hold && configure)begin
         armed<=descriptor_ok;allow_write<=descriptor_ok && write_seal;
         rejected<=!descriptor_ok;
         first<=descriptor_ok ? base : 0;
         count<=descriptor_ok ? sectors : 0;
         candidate<=cid;
       end
       if(closing && shell_idle)begin
         owner<=HANDOFF;armed<=0;state<=DESELECT;
         guest_cs<=1;guest_clk<=0;bits<=0;div<=0;tx<='1;
         identity<=candidate;pinned<=1;
       end
     end else if(hold || owner==RETURNING)begin
       // Latch even a one-cycle hold. Drain the transaction including the
       // trailing clocks before reconnecting the loader to an idle bus.
       owner<=state==IDLE ? HOST : RETURNING;
       first<=0;count<=0;
       valid<=0;
     end
     if(state==IDLE)begin
       if(stage && writable)valid<=0;
       if(ready && request)begin
         valid<=0;
         if(write_request && (!writable || !full_sector))begin
           done<=1;error<=DENIED;fault<=1;first<=0;count<=0;
         end else if(index>=count)begin done<=1;error<=RANGE;fault<=1;first<=0;count<=0;end
         else begin
           tx<='1;guest_cs<=1;guest_clk<=0;bits<=0;div<=0;error<=0;
           writing<=write_request;cursor<=0;status_cmd<=0;timed_out<=0;
           argument<=first+index;
           state<=GAP;
         end
       end
     end else begin
       // Mode 0. CMD17 and CMD24 use only the latched checked address.
       div<=edge_due ? 2'd0 : div+1'b1;
       if(edge_due)begin
         guest_clk<=!guest_clk;
         if(!guest_clk)begin
           rx<={rx[6:0],miso};
           if(state==PAYLOAD)crc<=crc_bit(crc,miso);
           if(state==SEND)begin
             crc<=crc_bit(crc,tx[47]);
             // Four system clocks before the next byte is shifted out.
             if(bits==7 && cursor!=511)cursor<=cursor+1'b1;
           end
         end else begin
           tx<={tx[46:0],1'b1};
           bits<=bits+1'b1;
           if(bits==7)case(state)
             DESELECT:begin
               state<=IDLE;
               if(owner==HANDOFF && !hold)begin owner<=GUEST;fault<=0;error<=0;end
             end
             GAP:begin guest_cs<=0;tx<={writing ? 8'h58 : 8'h51,argument,8'hff};cmd_left<=6;state<=CMD;end
             CMD:if(cmd_left==1)begin state<=status_cmd ? STATUS_R1 : R1;remaining<=writing ? WAIT_BITS'(WAIT_BYTES) : WAIT_BITS'(READ_WAIT);end
                 else cmd_left<=cmd_left-1'b1;
             R1,TOKEN:begin
               if(rx==8'hff)begin
                 if(remaining==1)finish(TIMEOUT);
                 else remaining<=remaining-1'b1;
               end else if(state==R1 && rx==0)begin state<=writing ? WRITE_GAP : TOKEN;remaining<=writing ? WAIT_BITS'(WAIT_BYTES) : WAIT_BITS'(READ_WAIT);end
               else if(state==TOKEN && rx==8'hfe)begin state<=PAYLOAD;crc<=0;cursor<=0;end
               else finish(RESPONSE);
             end
             PAYLOAD:if(cursor==511)state<=CHECK_H;else cursor<=cursor+1'b1;
             CHECK_H:begin crc_hi<=rx;state<=CHECK_L;end
             CHECK_L:finish({crc_hi,rx}==crc ? 3'd0 : CRC);
             WRITE_GAP:begin tx<={8'hfe,40'hffffffffff};state<=WRITE_TOKEN;end
             WRITE_TOKEN:begin
               tx<={q,40'hffffffffff};state<=SEND;crc<=0;remaining<=WAIT_BITS'(512);
             end
             SEND:begin
               if(remaining==1)begin tx<={crc,32'hffffffff};state<=SEND_H;end
               else begin tx<={q,40'hffffffffff};remaining<=remaining-1'b1;end
             end
             SEND_H:state<=SEND_L;
             SEND_L:begin state<=DATA_RESPONSE;remaining<=writing ? WAIT_BITS'(WAIT_BYTES) : WAIT_BITS'(READ_WAIT);end
             DATA_RESPONSE:begin
               if(rx==8'hff && remaining!=1)remaining<=remaining-1'b1;
               else begin
                 if(rx[4:0]!=5'h05)begin
                   error<=rx==8'hff ? TIMEOUT : PROGRAM;
                   fault<=1;first<=0;count<=0;
                 end
                 state<=BUSY;remaining<=WAIT_BITS'(BUSY_BYTES);
               end
             end
             BUSY:begin
               if(rx==8'hff)begin guest_cs<=1;state<=STATUS_GAP;end
               else if(!timed_out)begin
                 if(remaining==1)begin
                   // Fail the request once, but keep clocking in quarantine.
                   // Even a pending hold cannot return a still-busy card.
                   timed_out<=1;done<=1;error<=TIMEOUT;fault<=1;first<=0;count<=0;
                 end else remaining<=remaining-1'b1;
               end
             end
             STATUS_GAP:begin
               guest_cs<=0;status_cmd<=1;tx<=48'h4d00000000ff;cmd_left<=6;state<=CMD;
             end
             STATUS_R1:begin
               if(rx==8'hff)begin
                 if(remaining==1)finish(TIMEOUT);
                 else remaining<=remaining-1'b1;
               end else begin
                 if(rx!=0)error<=PROGRAM;
                 state<=STATUS_R2;
               end
             end
             STATUS_R2:finish(rx!=0 ? PROGRAM : error);
             TRAIL:begin
               state<=IDLE;done<=!timed_out;writing<=0;
               valid<=granted && !writing && error==0;
               if(hold || owner==RETURNING)error<=CANCEL;
             end
             default:finish(RESPONSE);
           endcase
         end
       end
     end
   end
 end
endmodule
