// Targeted generated-top wiring test. Stub SoC, shell, PLLs and display.
// Seed an already streamed file, then exercise the actual reset consumers.
module session_top_tb;
 reg [23:0] hold=1;
 reg clk=0,rst=1,raw=0,req=0,bus=0;
 reg [15:0] ca=0;
 reg [7:0] wd=0;
 always #5 clk=!clk;
 linux_fit d();
 task automatic host(input integer a,input integer data);
   begin
     ca=a;wd=data;req=1;@(negedge clk);req=0;@(negedge clk);
   end
 endtask
 reg writing=1;
 task automatic check(input integer a,input integer val);
   begin
     writing=0;ca=a;req=1;@(negedge clk);
     if(d.rd!==val[7:0])$fatal(1,"reg %h got %h expected %h",a,d.rd,val);
     req=0;writing=1;@(negedge clk);
   end
 endtask
 initial begin
   force d.clk48=clk; force d.rst48=rst; force d.ctrl=hold;
   force d.raw_reset=raw; force d.sh_idle=1; force d.sh_clk=0;
   force d.req=req; force d.we=writing; force d.ca=ca; force d.wd=wd;
   force d.wr=0; force d.pop=0; force d.reject=0; force d.commit=0;
   force d.tx_valid=0; force d.report_we=0;
   force d.card_cyc=bus; force d.card_stb=bus; force d.card_we=bus;
   force d.card_sel=15; force d.card_addr=8; force d.card_wdata='h101;
   repeat(5) @(negedge clk);rst=0;
   repeat(5) @(negedge clk);
   for(integer kind=0;kind<5;kind++)begin
     host('hb10,0);
     for(integer i=1;i<=24;i++)host('hb11,i);
     if(kind==1)host('hb40,42);
     if(kind==2 || kind==3)
       for(integer i=0;i<16;i++)host('hb40+(kind==2?i:15-i),kind==2?0:i);
     host('hb12,kind==4?'ha3:'ha5);
     check('hb12,kind==4?9:5);
     rst=1;repeat(4)@(negedge clk);rst=0;repeat(4)@(negedge clk);
   end
   $display("PASS A5 refused missing, short, zero and reversed tokens, A3 accepted without token");
   host('hb10,0);check('hb19,'h37);check('hb18,1);
   for(integer i=1;i<=24;i++)host('hb11,i);
   for(integer i=0;i<16;i++)host('hb40+i,100+i);
   check('hb18,3);host('hb12,'ha5);check('hb12,9);
   host('hb40,0);check('hb18,3);
   d.loader.committed=1;d.loader.length=200;d.tx_count=55;hold=0;
   repeat(100) @(negedge clk);
   if(d.session_flags!==1 || d.load_status!==1 || d.sys_reset!==0)$fatal;
   host('hb40,1);host('hb50,1);check('hb18,2);
   for(integer i=0;i<16;i++)begin check('hb40+i,100+i);check('hb50+i,9+i);end
   ca='hb20;req=1;writing=0;@(negedge clk);if(d.id_hit!==0 || d.la!==1)$fatal;
   req=0;writing=1;@(negedge clk);
   hold=1;raw=1;repeat(12)@(negedge clk);
   if(d.sys_reset!==0 || d.reboot_pending!==0 || d.load_status!==1 ||
      d.loader.length!==200 || d.tx_count!==55 || d.safe_hold!==0 ||
      d.test_mode.locked!==1)$fatal;
   check('hb14,129);hold=0;raw=0;@(negedge clk);
   host('hb14,0);
   bus=1;@(negedge clk);bus=0;
   if(d.session_flags!==133)$fatal;
   hold=1;@(negedge clk);
   if(d.sys_reset!==1 || d.loader.length!==0 || d.tx_count!==0 ||
      d.load_status!==0 || d.host_owns!==1)$fatal;
   $display("PASS dirty hold and emergency reset blocked, stream, diagnostic and UART preserved, released hold resets and returns pins");
   check('hb18,7);check('hb12,1);check('hb14,0);
   for(integer i=0;i<16;i++)begin check('hb40+i,100+i);check('hb50+i,9+i);end
   host('hb10,0);check('hb18,1);
   $display("PASS immutable nonce and pinned CID, B20 loader, clean receipt survives hold only until new setup");
   $finish;
 end
endmodule
