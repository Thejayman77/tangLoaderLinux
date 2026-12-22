`timescale 1ns/1ps
module l1_tb; GSR GSR(.GSRI(1'b1));
 reg clk=0,wr=0,rd=0,ce=0;
 reg [31:0] data;
 reg [9:0] ra,wa;
 reg [3:0] mask;
 wire [31:0] generic,mapped;
 reg [31:0] gold;
 wire [31:0] actual;
 integer checks=0;
 gold_ram #(.wordCount(1024),.wordWidth(32),.wrAddressWidth(10),.wrDataWidth(32),
 .wrMaskWidth(4),.wrMaskEnable(1),.rdAddressWidth(10),.rdDataWidth(32)) refmem
 (clk,wr,mask,wa,data,clk,rd,1'b1,ra,generic);
 reg refill=0;
 // Drives the synthesis boundary including shared comparator and read qualifiers.
 Ram_1w_1rs mapped_ram(
   .clk48(clk), .when_DataCache_l664(rd), .n615_6(wa!=ra),
   .dataCache_1_io_cpu_execute_refilling(refill), .dBus_rsp_regNext_valid(refill),
`ifdef COMPACT
   .`STORE_PORT(`STORE_PIN),
`ifdef SPLIT_READ
   // Exercise every input combination of the parent read LUT.
   .when_DataCache_l664_5(`READ_PIN0), .execute_to_memory_IS_DBUS_SHARING_8(`READ_PIN1),
`endif
`else
   .dataWriteCmd_valid(wr), .when_DataCache_l664_9(1'b0),
   .execute_to_memory_IS_DBUS_SHARING_8(rd),
`endif
   .dataWriteCmd_payload_data(data), .dataWriteCmd_payload_address(wa[3:0]),
   .dataCache_1_io_mem_cmd_payload_address(wa[9:4]), .dataCache_1_io_cpu_execute_address(ra),
   .dataCache_1_io_mem_cmd_payload_mask(refill ? 4'd0 : mask),
   .ways_0_data_rd_data(mapped));
 reg [31:0] overlay;
 reg [3:0] bypass;
 wire [31:0] expected;
 always @(posedge clk) if(rd)begin
   overlay<=data;
   bypass<=wr && wa==ra ? mask : 0;
 end
 for(genvar i=0;i<4;i++)begin
   // Generic model is read-first. Only simultaneous written bytes use new data.
   assign expected[i*8+:8]=bypass[i]?overlay[i*8+:8]:generic[i*8+:8];
 end
 always @(posedge clk) if(mapped_ram.\lane[0].l1_byte .CEA && mapped_ram.\lane[0].l1_byte .CEB && wa==ra)$fatal(1,"collision");
 always @(posedge clk) if(mapped_ram.\lane[1].l1_byte .CEA && mapped_ram.\lane[1].l1_byte .CEB && wa==ra)$fatal(1,"collision");
 always @(posedge clk) if(mapped_ram.\lane[2].l1_byte .CEA && mapped_ram.\lane[2].l1_byte .CEB && wa==ra)$fatal(1,"collision");
 always @(posedge clk) if(mapped_ram.\lane[3].l1_byte .CEA && mapped_ram.\lane[3].l1_byte .CEB && wa==ra)$fatal(1,"collision");
 always @(posedge clk)if(ce)gold<=expected;
 for(genvar j=0;j<32;j++) DFFE stage(.Q(actual[j]),.D(mapped[j]),.CLK(clk),.CE(ce));
 task tick;begin #10 clk=1;#10 clk=0;end endtask
 task compare;begin
    tick();
    if(mapped!==expected || actual!==gold || ^actual===1'bx)$fatal(1,"read=%h/%h stageB=%h/%h",mapped,expected,actual,gold);
    checks++;
 end endtask
 initial begin
    wr=1;mask=15;
    for(integer i=0;i<1024;i++)begin wa=i;data=32'h407c9b58^i;tick();end
    wr=0;rd=1;ra=8;tick();ce=1;ra=520;compare();
    for(integer i=0;i<1024;i++)begin ra={i[0],i[9:1]};ce=i%3!=0;compare();end
    for(integer i=0;i<16384;i++)begin
      wr=1;rd=1;wa=i;mask=i>>10;ra=wa^512;data=$random;ce=i%4!=1;compare();
      wr=0;ra=wa;ce=1;compare();
      rd=0;ra=~wa;ce=i%2;compare();
    end
    for(integer i=0;i<1024;i++)begin
      wa=i;ra=i;rd=1;wr=1;mask=1<<(i%4);ce=0;data=$random;compare();
      // Overwrite both the forwarded lane and ordinary read lanes during hold.
      rd=0;mask=15;data=$random;compare();ce=1;data=$random;compare();
      rd=1;refill=1;data=$random;compare();
      refill=0;wr=0;compare();
      // Read followed by same-word write as in AMO / LR-SC.
      rd=0;wr=1;data=$random;compare();wr=0;rd=1;compare();
    end
    $display("PASS %d comparisons, all addresses and masks, refills, collisions, atomic sequences, read holds and stage B stalls",checks);
    $finish;
 end
endmodule
