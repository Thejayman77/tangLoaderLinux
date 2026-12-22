`timescale 1ns/1ps
module history_tb;
GSR GSR(.GSRI(1'b1));
reg clk=0,reset=1,retire=0,wr=0,trap=0,exception=1,req=0,we=0;
reg [1:0] priv=1;
reg [3:0] cause=13;
reg [31:0] pc=0,insn=0,value=0,bad='hffffffd0;
reg [15:0] ca=0;
reg [7:0] wd=0;
wire [7:0] rd;
wire hit;
boot_history dut(.*);
reg [95:0] mem[0:1023];
reg [127:0] want;
task tick;
begin #10;clk=1;#10;clk=0;end
endtask
initial begin
 tick();reset=0;
 retire=1;
 for(integer i=0;i<1755;i++)begin
    wr=i%2;pc=i*4;value=~i;insn=i*37;
    mem[i%1024]={value,insn,pc[31:2],1'b0,wr};
    tick();
 end
 trap=1;retire=0;pc='hc0108ad0;tick();
 mem[731]=96'hffffffd00000001dc0108ad2;
 trap=0;retire=1;repeat(20)tick();
 req=1;ca='hc40;tick();if(hit!==0)$fatal;
 for(integer i=0;i<256;i++)begin
    ca='hc80;we=1;wd=i;tick();we=0;
    for(integer j=0;j<64;j++)begin
       ca='hc40+j;tick();
       want={8'hb4,4'd0,2'b11,10'd732,i[7:0],mem[i*4+j/16]};
       if(hit!==1 || rd!==want[(j%16)*8+:8])$fatal(1,"page %d offset %d got %h",i,j,rd);
    end
 end
 ca='hc81;we=1;tick();we=0;ca='hc40;tick();if(hit!==0)$fatal;
 reset=1;tick();reset=0;ca='hc8a;tick();if(hit!==1 || rd!==0)$fatal;
 $display("PASS wrap, freeze, 16384 byte reads, UART restore, guest reset");$finish;
end
endmodule
