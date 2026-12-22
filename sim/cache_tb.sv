// Exercise a domain reset in the middle of an eviction or a refill.
// Memory answers A with a different value after reset.
module tb;
  reg clk=0, rst=1, req=0, we=0, allow=1;
  always #5 clk=~clk;
  localparam [29:0] A=30'h10000000, B=A+32;
  reg [29:0] addr=A;
  wire [31:0] rd;
  wire [127:0] wd;
  reg [31:0] backing=32'h11111111;
  wire ack, cyc, sw;
  l2 dut(.sys_clk(clk),.sys_rst(rst),.m_adr(addr),.m_dat_w(32'hfeedbeef),
    .m_dat_r(rd),.m_sel(4'hf),.m_cyc(req),.m_stb(req),.m_ack(ack),.m_we(we),
    .m_cti(3'b0),.s_dat_r({4{backing}}),.s_cyc(cyc),.s_ack(cyc && allow),
    .s_we(sw),.s_dat_w(wd));
  task access_word(input [29:0] a,input w);
    begin
      addr=a; we=w; req=1;
      do @(negedge clk); while(!ack);
      $display("word=%h write=%b data=%h",a,w,rd);
      @(negedge clk); req=0;
    end
  endtask
  initial begin #5000; $fatal(1,"timeout"); end
  initial begin
    repeat(8) @(negedge clk); rst=0;
    access_word(A,1);
    allow=0; addr=B; we=0; req=1;
    wait(cyc && sw); @(negedge clk);
    if(wd[31:0]!==32'hfeedbeef) $fatal(1,"bad eviction");
    if($test$plusargs("refill")) begin
      allow=1; @(negedge clk); allow=0;
      wait(cyc && !sw); @(negedge clk);
    end
    $display("reset with slave write=%b active",sw);
    req=0; rst=1; backing=32'h22222222;
    repeat(8) @(negedge clk);
    rst=0; allow=1;
    access_word($test$plusargs("refill") ? B : A,0);
    if ($test$plusargs("fixed")) begin
      if(rd!==32'h22222222) $fatal(1,"stale word after reset");
      $display("PASS: fresh backing word after reset");
    end else if(rd!==32'hfeedbeef) $fatal(1,"retention no longer reproduced");
    if (!$test$plusargs("fixed")) $display("REPRODUCED: stale cached word after reset, backing=%h",backing);
    $finish;
  end
endmodule
