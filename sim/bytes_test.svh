`define DC `CPU.dataCache_1
`define WATCH `DC.watch
`define HALF `DC.ways_0_data.\lane[0].l1_byte 
integer wf,df,lf,uf;
final begin $fclose(lf); $fclose(uf); end
initial begin
 lf=$fopen("ports.log","w");
 uf=$fopen("uart.bin","wb");
end
always @(posedge clk)begin
 if(dut.valid)$fwrite(uf,"%c",dut.tx);
 if($test$plusargs("lanes"))begin
   if(`DC.ways_0_data.\lane[0].l1_byte .CEA && `DC.ways_0_data.\lane[0].l1_byte .CEB && `HALF .ADA==`HALF .ADB)$fatal(1,"enabled collision");
   if(`DC.ways_0_data.\lane[1].l1_byte .CEA && `DC.ways_0_data.\lane[1].l1_byte .CEB && `HALF .ADA==`HALF .ADB)$fatal(1,"enabled collision");
   if(`DC.ways_0_data.\lane[2].l1_byte .CEA && `DC.ways_0_data.\lane[2].l1_byte .CEB && `HALF .ADA==`HALF .ADB)$fatal(1,"enabled collision");
   if(`DC.ways_0_data.\lane[3].l1_byte .CEA && `DC.ways_0_data.\lane[3].l1_byte .CEB && `HALF .ADA==`HALF .ADB)$fatal(1,"enabled collision");
   if(|dut.soc.boot_bytes.soc_probe_ram_we)
     $fdisplay(lf,"S %03x %x %08x",dut.soc.boot_bytes.soc_probe_pbus_adr,dut.soc.boot_bytes.soc_probe_ram_we,dut.soc.boot_bytes.soc_probe_pbus_dat_w);
   if(`DC.ways_0_data.dataWriteCmd_valid)
     $fdisplay(lf,"D %03x %b%b%b%b %08x",`HALF .ADA[12:3],
       `DC.ways_0_data.\lane[3].l1_byte .CEA,`DC.ways_0_data.\lane[2].l1_byte .CEA,
       `DC.ways_0_data.\lane[1].l1_byte .CEA,`HALF .CEA,`DC.ways_0_data.dataWriteCmd_payload_data);
 end
 if($test$plusargs("lanes") && cycles>500000)$fatal(1,"no diagnostic freeze");
end
reg armed_test=0;
initial begin
 wf=$fopen("events.hex","w");
 if($test$plusargs("flip") || $test$plusargs("lanes"))begin
   wait(dut.frozen);
   repeat(20)@(negedge clk);
   if(!`WATCH.frozen)$fatal(1,"missing freeze");
   df=$fopen("pages.hex","w");
   $fdisplay(df,"%h",`WATCH.ptr);
   for(integer p=0;p<512;p++)begin
     force dut.req=1;force dut.we=1;force dut.ca=16'hc81;force dut.wd=8'h10+p[8];
     @(negedge clk);
     force dut.ca=16'hc80;force dut.wd=p[7:0];
     @(negedge clk);
     force dut.we=0;force dut.ca=16'hc00;
     @(negedge clk);
     if(!dut.watch_hit || `WATCH.page!=p)$fatal(1,"page %d",p);
     $fdisplay(df,"%h",dut.q);
   end
   $fclose(df);$display("PASS frozen shadow pages");$finish;
 end
end
always @(posedge clk)begin
 if(`CPU.writeBack_arbitration_isFiring && {`CPU.memory_to_writeBack_PC,2'b0}=='hc011397c)armed_test<=1;
 if(`WATCH.\probe[0].event_ram .CEA)
   $fdisplay(wf,"%h",{
     `WATCH.\probe[12].event_ram .DI,
     `WATCH.\probe[11].event_ram .DI,
     `WATCH.\probe[10].event_ram .DI,
     `WATCH.\probe[9].event_ram .DI,
     `WATCH.\probe[8].event_ram .DI,
     `WATCH.\probe[7].event_ram .DI,
     `WATCH.\probe[6].event_ram .DI,
     `WATCH.\probe[5].event_ram .DI,
     `WATCH.\probe[4].event_ram .DI,
     `WATCH.\probe[3].event_ram .DI,
     `WATCH.\probe[2].event_ram .DI,
     `WATCH.\probe[1].event_ram .DI,
     `WATCH.\probe[0].event_ram .DI
   });
end
reg flipped=0;
always @(negedge clk)if($test$plusargs("flip") && armed_test && !flipped &&
 {`CPU.memory_to_writeBack_PC,2'b0}==32'h407c6730)begin
   if(`HALF .ram_MEM[8168+:8]!==8'he8)$fatal(1,"wrong pre-flip value");
   if($test$plusargs("observed")) `HALF .ram_MEM[8168+:8]<=8'h38;
   else `HALF .ram_MEM[8174]<=0;
   flipped<=1;
   $display("Changed simulated RAM index 3FD");
end
`undef HALF
`undef WATCH
`undef DC
`define OTHER `CPU.dataCache_1.ways_0_data.\lane[0].l1_byte 
reg flipped_other=0;
always @(negedge clk)if($test$plusargs("both") && flipped && !flipped_other &&
 {`CPU.memory_to_writeBack_PC,2'b0}==32'h407c0694)begin
   if(`OTHER .ram_MEM[8000+:8]!==8'h02)$fatal(1,"unexpected saved a1");
   `OTHER .ram_MEM[8001]<=0;
   flipped_other<=1;
   $display("Changed simulated RAM index 3E8");
end
`undef OTHER
