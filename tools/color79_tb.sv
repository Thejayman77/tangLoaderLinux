module color79_tb;
reg clk=0, reset=1, valid=0;
reg [7:0] ch;
wire ready,write;
wire [11:0] addr;
wire [7:0] value,attr;
wire [17:0] view;
wire [15:0] stalls;
terminal dut(.*);
always #1 clk=~clk;
task send(input string s);
 integer i;
 begin
    for(i=0;i<s.len();i=i+1)begin
      while(!ready)@(negedge clk);
      valid=1;ch=s[i];@(negedge clk);valid=0;
    end
 end
endtask
task want(input [7:0] a);
 begin if(attr!==a) $fatal(1,"expected %h got %h",a,attr); end
endtask
integer k;
initial begin
 repeat(2)@(negedge clk);reset=0;
 send("x");want('h07);
 for(k=0;k<8;k=k+1)begin
   send($sformatf("\033[%0d;%0dm",30+k,47-k));want((7-k)*16+k);
   send($sformatf("\033[%0d;%0dm",90+k,107-k));want((15-k)*16+8+k);
 end
 send("\033[0;1;34;43m");want('h3c);
 send("\033[31;42H");want('h3c);
 send("\033[7m");want('hc3);
 send("\033[27;22m");want('h34);
 send("\033[39;49m");want('h07);
 send("\033[1;32m");want('h0a);
 send("\033[0m");want('h07);
 send("\033[44m\033[2K");want('h47);
 if(!write || value!=32)$fatal(1,"erase failed");
 send("\033[m");want('h07);
 $display("PASS ANSI 16 foreground/background, combined styles, positioning, reverse, erase, reset");$finish;
end
endmodule
