`timescale 1ns/1ps
module card_write_tb;
 reg clk=0,reset=1,hold=0,committed=0,req=0;
 always #5 clk=!clk;
 reg [15:0] ca;
 reg [7:0] wd,addr;
 reg [31:0] wdata;
 reg [3:0] sel=15;
 reg active=0,miso=1;
 wire host,grant,rejected,cfg,hc,verified,seal,blocked,closing,ack,irq,done,cs,sck,mosi,rw,idle,draining;
 wire [31:0] base,count;
 wire [127:0] cid;
 wire [2:0] error;
 card_setup #(.ENABLE_RW(1)) setup(clk,reset,hold,host,grant,rejected,req,req,ca,wd,,,cfg,hc,verified,base,count,cid,seal,draining);
 `ifdef REAL_WAIT
 localparam integer LIMIT=450000;
 card_port dut(
 `else
 localparam integer LIMIT=12;
 card_port #(.WAIT_BYTES(8),.BUSY_BYTES(12)) dut(
 `endif
  .clk(clk),.reset(reset),.cyc(active),.stb(active),.we(1'b1),.sel(sel),.addr(addr),.wdata(wdata),.ack(ack),
  .hold(hold),.committed(committed),.configure(cfg),.high_capacity(hc),.base(base),.sectors(count),.cid(cid),.cid_verified(verified),
  .shell_idle(1'b1),.shell_cs_n(1'b1),.shell_sck(1'b0),.shell_mosi(1'b1),.miso(miso),
  .block_shell(blocked),.closing(closing),.granted(grant),.rejected(rejected),.cs_n(cs),.sck(sck),.mosi(mosi),
  .irq(irq),.host_owns(host),.done(done),.error(error),.write_seal(seal),.writable(rw),.engine_idle(idle),.draining(draining));
 integer completions=0,selects=0;
 always @(posedge clk)if(done)completions++;
 always @(negedge cs)if(!reset)selects++;
 task automatic regwrite(input integer a,input [7:0] v);begin
   ca='hb10+a;wd=v;req=1;@(negedge clk);req=0;@(negedge clk);
 end endtask
 task automatic launch(input [7:0] key,input [31:0] first,input [31:0] size);begin
   hold=1;committed=0;wait(host);repeat(3)@(negedge clk);
   regwrite(0,0);
   for(integer i=3;i>=0;i--)regwrite(1,first>>(i*8));
   for(integer i=3;i>=0;i--)regwrite(1,size>>(i*8));
   for(integer i=0;i<16;i++)regwrite(1,100+i);
   regwrite(2,key);
   hold=0;committed=1;repeat(80)@(negedge clk);
   if(!grant || rw!==(key==8'ha5))$fatal(1,"grant");
   completions=0;selects=0;
 end endtask
 task automatic store(input [7:0] a,input [31:0] v);begin
   addr=a;wdata=v;active=1;#1;
   while(!ack)begin @(negedge clk);#1;end
   @(negedge clk);active=0;
 end endtask
 function automatic [7:0] pattern(input integer n);
    pattern=(n*73)^(n>>3)^8'hd9;
 endfunction
 task automatic fill(input integer n);begin
   for(integer i=0;i<n;i++)store(128+i,{pattern(i*4+3),pattern(i*4+2),pattern(i*4+1),pattern(i*4)});
 end endtask
 // Card changes MISO after falling edges and checks every outgoing bit.
 task automatic octet(input [7:0] reply,input [7:0] expected);begin
   for(integer i=7;i>=0;i--)begin
     miso=reply[i];@(posedge sck);
     if(cs || mosi!==expected[i])$fatal(1,"wire %h bit %d got %b at %t",expected,i,mosi,$time);
     @(negedge sck);
   end
 end endtask
 task automatic cmd(input [7:0] op,input [31:0] arg);begin
   @(negedge cs);
   octet(255,op);
   for(integer i=3;i>=0;i--)octet(255,arg>>(8*i));
   octet(255,255);
 end endtask
 event inject;
 always @(inject)begin @(negedge clk);store(128,32'hdeadbeef);store(6,0);end
 task automatic transaction(input [31:0] index,input [31:0] physical,input [7:0] token,input integer busy,
     input [15:0] status,input integer pause_at,input integer expected);
   reg [15:0] crc;
   begin
     fill(128);store(6,index);
     cmd('h58,physical);octet(255,255);octet(0,255);octet(255,255);octet(255,'hfe);
     crc=0;
     for(integer i=0;i<512;i++)begin
       if(i==13 && pause_at==1)begin hold=1;committed=0;end
       if(i==17 && pause_at==1)hold=0;
       if(i==45) -> inject;
       octet(255,pattern(i));
       crc=crc^(pattern(i)<<8);
       for(integer j=0;j<8;j++)crc=(crc<<1)^((crc&'h8000)?'h1021:0);
       if(host || idle || done)$fatal(1,"early return");
     end
     octet(255,crc[15:8]);octet(255,crc[7:0]);
     if(token==255)repeat(8)octet(255,255);else octet(token,255);
     for(integer i=0;i<busy;i++)begin
       if(i==2 && pause_at==2)begin hold=1;committed=0;end
       octet(0,255);
       if(!draining || host || idle || (i<LIMIT-1 && done))$fatal(1,"busy released early");
       if(i>=LIMIT-1 && (grant || error!=2))$fatal(1,"timeout did not revoke");
     end
     octet(255,255);
     cmd('h4d,0);
     if(host || idle)$fatal(1,"early status");
     if(status==16'hffff)repeat(8)octet(255,255);
     else begin octet(status[15:8],255);octet(status[7:0],255);end
     miso=1;
     repeat(72)@(negedge clk);
     if(!idle || selects!=2 || completions!=1)$fatal(1,"completion count %d selects %d",completions,selects);
     if(pause_at!=0)begin
       if(!host || grant || irq)$fatal(1,"drain");
     end else begin
       if(!irq || error!==expected || grant!==(expected==0))$fatal(1,"error %d expected %d",error,expected);
       store(4,1);if(irq)$fatal(1,"interrupt not cleared");
     end
   end
 endtask
 task automatic denied(input integer reason);begin
    repeat(12)@(negedge clk);
    if(grant || error!==reason || selects || !irq)$fatal(1,"refusal %d",error);
 end endtask
 initial begin
   repeat(4)@(negedge clk);reset=0;
   `ifdef REAL_WAIT
   launch('ha5,1,1);transaction(0,1,5,LIMIT-1,0,0,0);
   launch('ha5,1,1);transaction(0,1,5,LIMIT+2,0,2,0);
   $display("PASS production 450000-byte busy cutoff, success just below and held timeout with late release");
   `else
   launch('ha3,1,1);fill(128);store(6,0);denied(6);
   launch('ha5,1,1);fill(127);store(6,0);denied(6);
   launch('ha5,1,1);fill(128);sel=3;store(128,0);sel=15;store(6,0);denied(6);
   launch('ha5,1,1);fill(128);store(6,1);denied(1);
   $display("PASS read-only seal, incomplete and partial staging, out of range, zero selects");
   launch('ha5,1,1);fill(128);store(6,0);cmd('h58,1);octet(4,255);
   repeat(72)@(negedge clk);
   if(!irq || grant || error!=3 || selects!=1 || !cs)$fatal(1,"CMD24 R1");
   launch('ha5,1,1);fill(128);store(6,0);cmd('h58,1);repeat(8)octet(255,255);
   repeat(72)@(negedge clk);
   if(!irq || grant || error!=2 || selects!=1 || !cs)$fatal(1,"no command response");
   $display("PASS refused command and no response never send payload");
   launch('ha5,'h1000000,'h2000000);transaction('h1ffffff,'h2ffffff,'he5,11,0,0,0);
   selects=0;store(6,0);denied(6);
   launch('ha5,'hffffffff,1);transaction(0,'hffffffff,5,0,0,0,0);
   $display("PASS CMD24 addresses, 512 bytes, CRC, concurrent writes ignored, busy, CMD13, no replay");
   for(integer i=0;i<9;i++)begin
     launch('ha5,1,1);transaction(0,1,5,2,1<<i,0,7);
   end
   launch('ha5,1,1);transaction(0,1,11,2,0,0,7);
   launch('ha5,1,1);transaction(0,1,13,2,0,0,7);
   launch('ha5,1,1);transaction(0,1,255,2,0,0,2);
   $display("PASS both R2 bytes, CRC reject, write reject, missing data response");
   launch('ha5,1,1);transaction(0,1,5,2,'hffff,0,2);
   $display("PASS removal during busy releases MISO but missing CMD13 fails");
   launch('ha5,1,1);transaction(0,1,5,22,0,0,2);
   launch('ha5,1,1);transaction(0,1,5,5,0,1,0);
   launch('ha5,1,1);transaction(0,1,5,22,0,2,0);
   $display("PASS busy timeout quarantine, late ready, one completion, short and sustained holds");
   `endif
   $finish;
 end
 initial #700000000 $fatal(1,"watchdog");
endmodule
