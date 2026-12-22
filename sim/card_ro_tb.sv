// Decode real shell opcodes and model a preinitialized block-addressed SPI card.
`timescale 1ns/1ps
module card_ro_tb;
 reg clk=0,reset=1,commit=0,cfg=0,hc=1,request=0;
 always #5 clk=!clk;
 reg [31:0] base=1234,count=4,index=0,expected=1234;
 reg [8:0] offset=0;
 reg [127:0] cid=128'hacde1003;
 reg cid_ok=1;
 wire [31:0] capacity;
 wire failed,rejected;
 wire [23:0] ctrl;
 wire idle,block,closing,grant,ready,done,valid,cs,sck,mosi,sc,ss,so;
 wire [7:0] data;
 wire [2:0] error;
 reg miso=1;
 tl_shell #(.CORE_ID(10),.RESETTABLE(1)) shell(.clk(clk),.rst(reset),.core_ctrl(ctrl),
   .sd_block(block),.sd_closing(closing),.sd_idle(idle),.sd_clk(ss),.sd_cs_n(sc),
   .sd_mosi(so),.sd_miso(miso),.rom_ready(1'b1),.menu_req(1'b0));
 card_ro #(.WAIT_BYTES(16)) dut(clk,reset,ctrl[0],commit,cfg,hc,base,count,cid,cid_ok,capacity,failed,rejected,
    idle,sc,ss,so,block,closing,grant,request,index,ready,done,valid,error,
    offset,data,cs,sck,mosi,miso,1'b0,1'b0,1'b0,1'b0,8'b0,,,,);
 reg [7:0] response[0:519];
 reg [47:0] frame;
 integer saved; integer bitnum=0,commands=0,edges=0,missing=0;
 reg badcrc=0,badr1=0;
 reg [15:0] crc;
 always @(negedge cs)begin bitnum=0;frame=0;miso=1;end
 always @(posedge cs)miso=1;
 always @(posedge sck) begin
   edges++;
   if(!cs)begin
     frame={frame[46:0],mosi};bitnum++;
     if(bitnum==48)begin
       if(frame!=={8'h51,expected,8'hff})$fatal(1,"unexpected command %h",frame);
       commands++;
       response[0]=8'hff;response[1]=badr1?8'h04:0;response[2]=8'hff;response[3]=8'hfe;
       crc=0;
       for(integer j=0;j<512;j++)begin
         response[j+4]=(expected>>24)^expected^(j*31)^(j>>8);
         crc=crc^{response[j+4],8'h00};
         repeat(8)crc=crc[15]?(crc<<1)^16'h1021:crc<<1;
       end
       response[516]=crc[15:8];response[517]=crc[7:0]^badcrc;
     end
     if(bitnum>48 && mosi!==1)$fatal(1,"unexpected MOSI payload");
   end
 end
 always @(negedge sck)begin
   miso=1;
   if(!cs && bitnum>=48 && bitnum<48+518*8 && !(missing!=0 && bitnum>=missing))
     miso=response[(bitnum-48)/8][7-bitnum%8];
 end
 always @(posedge clk)if(!reset && block && (ss || (grant && !sc) || !so))$fatal(1,"host driving during grant");
 task send(input [31:0] word,input reject);begin
   @(negedge clk);force shell.cmd=word; force shell.cmd_stb=1;
   @(negedge clk);release shell.cmd;release shell.cmd_stb;shell.cmd_stb=0;
   if(shell.err!==reject)$fatal(1,"shell op %h err %b",word,shell.err);
   while(shell.busy)@(negedge clk);
   repeat(2)@(negedge clk);
 end endtask
 task setup_extent;begin
   commit=0;send(32'h21000001,0);
   cfg=1;@(negedge clk);cfg=0;
   send(32'h21000000,0);commit=1;repeat(72)@(negedge clk);
 end endtask
 task start(input [31:0] n);begin
   if(!ready)$fatal(1,"not ready");
   index=n;request=1;@(negedge clk);request=0;
 end endtask
 task result(input [2:0] e);begin
   while(!done)@(negedge clk);
   if(error!==e || valid!==(e==0))$fatal(1,"result %d expected %d",error,e);
 end endtask
 task compare_sector(input [31:0] n);begin
   expected=base+n;
   // Controller-side reference, same CMD17 and block buffer as sd.c.
   commit=0;send(32'h21000001,0);cfg=1;@(negedge clk);cfg=0;
   send(32'h10000300,0);
   send(32'h11000051,0);
   for(integer j=3;j>=0;j--)send(32'h11000000|((expected>>(8*j))&255),0);
   repeat(3)send(32'h110000ff,0);
   if(shell.rdata[7:0]!==0)$fatal(1,"expected R1");
   send(32'h12000000,0);
   send(32'h21000000,0);
   if(grant)$fatal(1,"grant before commit");
   saved=edges;commit=1;repeat(4)@(negedge clk);
   if(grant || !cs || !mosi)$fatal(1,"automatic deselect");
   send(32'h10000000,1);send(32'h110000ff,1);
   wait(grant);@(negedge clk);
   if(!cs || sck || edges-saved!=8 || capacity!=count)$fatal(1,"idle clock count");
   send(32'h1000ff01,1); // Late cardfs end() must fail harmlessly.
   start(n);index=32'hffffffff;
   result(0);
   for(integer k=0;k<512;k++)begin
     offset=k;@(negedge clk);
     if(data!==shell.buf_mem[k] || data!==response[k+4])$fatal(1,"byte %d mismatch",k);
   end
   $display("PASS shell and guest read port match 512 bytes LBA %h",expected);
 end endtask
 initial begin
   repeat(5)@(negedge clk);reset=0;
   cid=0;setup_extent();if(!rejected || grant)$fatal;
   cid='1;setup_extent();if(!rejected || grant)$fatal;
   cid=128'hacde1003;
   count=0;setup_extent();if(grant)$fatal;
   count=4;hc=0;setup_extent();if(grant)$fatal;
   hc=1;base=32'hfffffffd;setup_extent();if(grant)$fatal;
   // Failed release followed by an unconfigured hold must discard old range.
   base=1234;commit=0;send(32'h21000001,0);cfg=1;@(negedge clk);cfg=0;
   send(32'h21000000,0);send(32'h21000001,0);send(32'h21000000,0);
   commit=1;repeat(4)@(negedge clk);if(grant)$fatal(1,"stale extent");
   // Commit while the last deselected host byte is still clocking.
   commit=0;send(32'h21000001,0);cfg=1;@(negedge clk);cfg=0;
   send(32'h21000000,0);send(32'h10000301,0);
   saved=edges;
   fork
     send(32'h110000ff,0);
     begin wait(shell.sp_run);@(negedge clk);commit=1;
       while(shell.busy)begin if(grant)$fatal;@(negedge clk);end
     end
   join
   wait(grant);if(edges-saved!=16)$fatal;
   // Prohibit range changes from guest phase and ignore pause as a hold.
   @(negedge clk);cfg=1;count=99;@(negedge clk);cfg=0;count=4;
   start(4);result(1);
   send(32'h21000001,0);if(block)$fatal;
   // A new SD request arriving on the grant edge must be rejected.
   commit=0;cfg=1;@(negedge clk);cfg=0;send(32'h21000000,0);
   fork
     send(32'h10000000,1);
     begin @(negedge clk);commit=1;end
   join
   wait(grant);if(!cs || sck)$fatal;
   $display("PASS stale descriptor, busy byte, locked extent, grant-edge arbitration");
   base=1234;compare_sector(0);
   saved=edges;
   send(32'h10000000,1);send(32'h11000000,1);send(32'h12000000,1);send(32'h16000000,1);
   send(32'h21000002,0);send(32'h21000000,0);
   if(!grant)$fatal(1,"pause changed owner");
   start(4);result(1);if(grant || !failed || capacity || edges!=saved)$fatal;
   setup_extent();saved=edges;start(32'hffffffff);result(1);
   if(edges!=saved)$fatal(1,"refused request drove clock");
   $display("PASS all four shell SD commands denied, pause/resume retained guest, range protected");
   setup_extent();expected=base+3;start(3);result(0);
   base=32'hfffffffc;compare_sector(3);
   start(3);wait(bitnum>140 && !cs);send(32'h21000001,0);
   send(32'h11000000,1);send(32'h21000000,0);result(5);
   repeat(3)@(negedge clk);if(block || !cs || sck)$fatal;
   send(32'h110000ff,0);
   $display("PASS hold drains read, revokes result and restores shell");
   setup_extent();badcrc=1;start(3);result(4);badcrc=0;
   if(!ready || valid || data!==0 || !grant || capacity!=4 || failed)$fatal;
   start(3);result(0);
   $display("PASS CRC withheld invalid data and recovered on same-sector retry");
   missing=48;start(3);result(2);missing=0;
   if(grant || capacity!=0 || !failed)$fatal;
   cid=42;setup_extent();if(!rejected || grant || !failed)$fatal;
   cid=128'hacde1003;cid_ok=0;setup_extent();if(!rejected || grant)$fatal;
   cid_ok=1;setup_extent();if(rejected || !ready || failed)$fatal;
   $display("PASS automatic deselect + eight clocks, late host rejection, fault revocation, CID mismatch and same-card recovery");
   badr1=1;start(3);result(3);badr1=0;
   setup_extent();missing=48;start(3);result(2);
   setup_extent();missing=500;start(3);result(4);missing=48;
   if(!ready || valid || data!==0)$fatal;
   start(3);result(2);if(ready || !failed || grant)$fatal;
   send(32'h21000001,0);if(block)$fatal;
   $display("PASS CRC, R1 error, missing card, removal during payload, fail closed until hold");
   commit=0;cfg=1;@(negedge clk);cfg=0;
   send(32'h21000000,0);saved=edges;commit=1;
   wait(sck);send(32'h21000001,0);send(32'h21000000,0);
   repeat(72)begin if(grant)$fatal;@(negedge clk);end
   if(block || capacity || edges-saved!=8 || !cs || sck)$fatal;
   $display("PASS blank identity rejection and short hold during deselect");
   $finish;
 end
 initial #20000000 $fatal(1,"timeout");
endmodule
