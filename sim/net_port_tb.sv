module net_port_tb;
 reg clk=0,enable=0,access=0,write=0,stream=0,req=0,we=0;
 reg [2:0] regno;
 reg [31:0] value;
 reg [23:0] addr;
 reg [15:0] ca;
 reg [7:0] data,wd;
 wire [7:0] rd;
 wire hit;
 wire [31:0] result;
 net_port dut(.*);
 task tick;
 begin #2;clk=1;#2;clk=0;#2;end
 endtask
 task guest(input [2:0] r,input [31:0] v);
 begin access=1;regno=r;write=1;value=v;tick();access=0;write=0;regno=0;#1;end
 endtask
 task put(input integer i);
 begin stream=1;addr='h700000+i;data=i^'ha5;tick();stream=0;end
 endtask
 task check(input [15:0] a,input [7:0] expected);
 begin ca=a;req=1;tick();req=0;if(!hit || rd!==expected)$fatal(1,"host %h %h != %h",a,rd,expected);end
 endtask
 task packet(input integer n);
 integer i;
 begin
   for(i=0;i<n;i=i+1)begin put(i);guest(1,i);end
   check('h7800,0);
   if(result!=='h4e310000)$fatal;
   put(2048+n);guest(2,n);
   if(result!==('h4e310800+n))$fatal;
   put(0);guest(1,0);
   check('h7800,n);check('h7801,n>>8);check('h7802,1);
   for(i=0;i<n;i=i+1)begin
     ca='h7000+i;req=1;regno=1;access=1;#1;
     if(result!==((i^'ha5)&255))$fatal(1,"guest %d",i);
     tick();if(!hit || rd!==i[7:0])$fatal;
   end
   access=0;req=0;regno=0;
   check('h7000+n,0);
   ca='h7802;req=1;we=1;wd=1;guest(3,1);we=0;req=0;
   if(result!=='h4e310000)$fatal;
 end
 endtask
 integer j;
 initial begin
   tick();enable=1;regno=0;
   packet(20);packet(511);packet(512);packet(513);packet(1500);
   for(j=0;j<32;j=j+1)begin if(j!=9)put(j);guest(1,j);end
   put(2080);guest(2,31);
   if(result!=='h4e310000)$fatal;
   for(j=0;j<1501;j=j+1)begin put(j);guest(1,j);end
   put(3548);guest(2,1500);
   if(result!=='h4e310000)$fatal;
   for(j=0;j<32;j=j+1)begin put(j);guest(1,j);end
   put(2080);guest(2,32);enable=0;tick();enable=1;#1;
   if(result!=='h4e310000)$fatal;
   stream=1;addr='h800000;ca='hb12;req=1;tick();if(hit)$fatal;
   stream=0;req=0;packet(128);
   $display("PASS duplex payloads 20/511/512/513/1500, locked packets, gaps, wrong length, overflow, reset and reuse");
   $finish;
 end
endmodule
