`timescale 1ns/1ps
module shadow_tb;
GSR GSR(.GSRI(1'b1));
reg clk=0,reset=1,stop=0,req=0,we=0;
reg [15:0] ca=0;
reg [7:0] wd=0;
wire selected;
wire [7:0] rd;
reg [31:0] payload=0;
reg [511:0] expected[0:511];
cache_watch dut(.clk(clk),.reset(reset),.stop(stop),.pc(payload),.eff(payload),.phys(payload),.store(payload),
 .ex_addr(payload),.rs2(payload[7:0]),.ex(1'b0),.ex_wr(1'b0),.ex_fire(1'b0),.wb(1'b0),.wb_wr(1'b0),.fire(1'b0),.hit(1'b0),
 .mask(4'hf),.ram_we(1'b1),.fill(1'b0),.wa(10'h3fd),.di(payload),.be(4'hf),.re(1'b1),.transfer(1'b0),.ra(10'h3fd),
 .raw(payload),.b(payload),.bus(1'b0),.bus_wr(1'b0),.addr(payload[31:2]),.sel(4'hf),.bus_data(payload),
 .req(req),.we(we),.ca(ca),.wd(wd),.selected(selected),.rd(rd));
task tick;
begin #10;clk=1;#10;clk=0;end
endtask
initial begin
 tick();reset=0;
 for(integer n=1;n<=600;n++)begin
   payload=n*4;stop=n==600;
   expected[(n-1)%512]={8'hd3,4'd0,2'b11,9'd88,9'(n-1),64'b0,12'b0,10'h3fd,10'h3fd,
      payload[7:0],24'h002fff,payload,payload,payload,payload,payload,payload-32'd4,payload,payload,payload,payload,payload};
   tick();
 end
 stop=0;repeat(10)tick();req=1;
 for(integer p=0;p<512;p++)begin
    if(p%256==0)begin ca='hc81;we=1;wd=16+p[8];tick();end
    ca='hc80;we=1;wd=p;tick();we=0;
    for(integer j=0;j<64;j++)begin
       ca='hc00+j;tick();
       if(!selected || rd!==expected[p][8*j+:8])$fatal(1,"page %d byte %d got %h want %h",p,j,rd,expected[p][8*j+:8]);
    end
 end
 ca='hc81;we=1;wd=0;tick();we=0;ca='hc00;tick();if(selected)$fatal;
 ca='hc8e;tick();if(!selected || rd!==8'h0c)$fatal;
 reset=1;tick();reset=0;tick();if(rd!==0)$fatal;
 $display("PASS 32768 bytes, 512 pages, wrap, freeze, restore, reset");$finish;
end
endmodule
