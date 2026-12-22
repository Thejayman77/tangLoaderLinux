module dev_console_tb;
reg clk=0,reset=1,enable=0,strobe=0,physical_valid=0,ready=0,valid=0,req=0,we=0;
reg [63:0] keys=0;
reg [7:0] physical=65,tx=0,wd=0;
reg [15:0] ca=0;
wire physical_ready,rx_valid,ack;
wire [7:0] rx,rd;
dev_console d(.*);
always #5 clk=!clk;
task tick;begin @(negedge clk);end endtask
task key(input [7:0] v);begin keys={v,56'd0};strobe=1;tick;strobe=0;tick;end endtask
task wr(input [7:0] v);begin wd=v;ca='h7901;req=1;we=1;tick;if(!ack)$fatal;we=0;req=0;tick;end endtask
task check(input [15:0] a,input [7:0] v);begin ca=a;req=1;tick;if(!ack || rd!==v)$fatal(1,"addr %h observed %h want %h",a,rd,v);req=0;tick;end endtask
initial begin
 tick;reset=0;enable=1;key(0);check('h7900,'hd0);wr(42);if(rx_valid)$fatal;
 ca='h8000;req=1;tick;if(ack)$fatal;req=0;
 key(68);key(68);check('h7900,'hd3);check('h7902,1);key(0);
 wr(42);wr(43);check('h7900,'hd2);if(!rx_valid||rx!=42)$fatal;
 physical_valid=1;ready=1;tick;if(rx!=65||!physical_ready)$fatal;
 physical_valid=0;#1;if(rx!=42||!rx_valid)$fatal;tick;if(rx_valid)$fatal;
 valid=1;for(integer i=0;i<2050;i++)begin tx=i>>4;tick;end valid=0;
 check('h7904,2);check('h7905,8);check('h8000,128);check('h87ff,127);
 ready=0;wr(55);enable=0;#1;if(rx_valid)$fatal;tick;enable=1;check('h7900,'hd0);
 key(68);key(0);check('h7902,2);check('h7904,0);if(rx_valid)$fatal;
 key(68);check('h7900,'hd0);key(0);key(68);check('h7900,'hd3);
 reset=1;tick;reset=0;key(68);check('h7900,'hd0);
 $display("PASS default off, physical toggle, held F11, local priority, stalls, wrap, pause, restart");$finish;
end
endmodule
