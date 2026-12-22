`timescale 1ns/1ps
module terminal_tb;
reg clk=0,pclk=0,rst=1,valid=0;
always #5 clk=!clk;
always #4 pclk=!pclk;
reg [7:0] ch=0;
wire ready,wr;
wire [11:0] addr;
wire [7:0] val;
wire [17:0] view,visible;
wire [15:0] stalls,drops;
reg [7:0] screen[0:4095];
terminal t(clk,rst,valid,ch,ready,wr,addr,val,view,stalls);
term_view bridge(clk,pclk,view,visible);
always @(posedge clk)if(wr)screen[addr]<=val;
task send(input [7:0] b);begin
 ch=b;valid=1;#1;
 while(!ready)@(negedge clk);
 @(negedge clk);valid=0;
end endtask
task text(input string s);begin for(integer i=0;i<s.len();i++)send(s[i]);end endtask
task verify(input integer y,x,v);begin
 if(screen[((view[16:12]+y)%32)*128+x]!==v)$fatal(1,"row %d col %d expected %d",y,x,v);
end endtask
reg [63:0] keys=0;
reg strobe=0,hidden=0,take=0;
wire f12,v;
wire [7:0] rx;
keyboard #(.FIRST(32),.PERIOD(16)) k(clk,rst,hidden,keys,strobe,f12,v,take,rx,drops);
task report(input [63:0] r);begin
 keys=r;strobe=1;@(negedge clk);strobe=0;repeat(8)@(negedge clk);
end endtask
task get(input [7:0] expected);begin
 if(!v || rx!==expected)$fatal(1,"keyboard valid %b value %h expected %h",v,rx,expected);
 take=1;@(negedge clk);take=0;
end endtask
initial begin
 repeat(4)@(negedge clk);rst=0;
 text("Hi");send(8);text("o");send(9);text("!");
 verify(0,1,"o");verify(0,8,"!");
 text("\033[2;3Habc\033[2D\033[K");verify(1,2,"a");
 text("\033[A\033[C\033[BZ");verify(1,3,32);verify(1,4,"Z");
 text("\033[2J\033[H\033[31m");verify(1,4,32);
 for(integer i=0;i<128;i++)send("a");
 send("b");verify(1,0,"b");
 text("\033[H");
 for(integer i=0;i<70;i++)begin send(48+i%10);send(13);send(10);end
 text("done");verify(0,0,"9");verify(30,0,"9");verify(31,0,"d");verify(31,4,32);
 repeat(32)@(negedge clk);
 if(visible!==view || stalls==0)$fatal(1,"snapshot or stalls");
 $display("PASS wrap, 39 scrolls, erase, cursor, SGR, backpressure and pixel snapshot");
 report('h040000);get("a");report('h05040002);get("B");report(0);
 report('h4c0000);get(27);get(91);get("3");repeat(4)@(negedge clk);get("~");report(0);
 report('h2a0000);get(127);report(0);
 report('h200000);get("3");report(0);
 report('h060001);get(3);report(0);
 report('h500000);get(27);get(91);get("D");repeat(28)@(negedge clk);get(27);get(91);get("D");report(0);
 report('h2b0000);get(9);report('h2c0000);get(32);report('h4a0000);get(27);get(91);get("H");
 report('h450000);if(!f12 || v)$fatal(1,"F12");
 hidden=1;report('h520000);report('h280000);hidden=0;
 repeat(80)@(negedge clk);if(v)$fatal(1,"leaked Enter");
 report(0);report('h280000);get(13);report(0);
 report('h040000);repeat(420)@(negedge clk);
 if(drops==0)$fatal(1,"missing drops");
 repeat(16)get(97);
 report(0);
 $display("PASS simultaneous keys, Shift, Ctrl-C, Delete, Backspace, arrows, repeat, Tab, Space, Home, F12, menu release and full FIFO");
 $finish;
end
initial #1000000 $fatal(1,"timeout");
endmodule
