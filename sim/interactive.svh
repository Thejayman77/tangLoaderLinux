`define CLUSTER dut.soc.VexRiscvLitexSmpCluster_Cc1_Iw32Is4096Iy1_Dw32Ds4096Dy1_ITs4DTs4_Ood_Wm
integer uart_fd,ports_fd;
initial begin uart_fd=$fopen("uart.bin","wb");ports_fd=$fopen("ports.log","w");end
final begin $fclose(uart_fd);$fclose(ports_fd);end
always @(posedge clk)begin
 if(dut.valid)$fwrite(uart_fd,"%c",dut.tx);
 if($test$plusargs("lanes"))begin
    if(dut.frozen)begin $display("PASS diagnostic freeze");$finish;end
    if(cycles>500000)$fatal(1,"diagnostic timeout");
   if(`CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .CEA && `CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .CEB && `CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .ADA==`CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .ADB)$fatal(1,"enabled collision");
   if(`CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .CEA && `CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .CEB && `CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .ADA==`CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .ADB)$fatal(1,"enabled collision");
   if(`CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .CEA && `CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .CEB && `CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .ADA==`CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .ADB)$fatal(1,"enabled collision");
   if(`CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .CEA && `CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .CEB && `CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .ADA==`CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .ADB)$fatal(1,"enabled collision");
   if(|dut.soc.boot_bytes.soc_probe_ram_we)
`ifdef CARD_TEST
     $fdisplay(ports_fd,"S %03x %x %08x",{dut.soc.boot_bytes.soc_probe_pbus_adr,dut.soc.boot_bytes.card_addr},dut.soc.boot_bytes.soc_probe_ram_we,dut.soc.boot_bytes.card_wdata);
`else
     $fdisplay(ports_fd,"S %03x %x %08x",dut.soc.boot_bytes.soc_probe_pbus_adr,dut.soc.boot_bytes.soc_probe_ram_we,dut.soc.boot_bytes.soc_probe_pbus_dat_w);
`endif
   // Measure actual RAM enables independently of synthesis polarity.
   if(|{`CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .CEA})
     $fdisplay(ports_fd,"D %03x %b%b%b%b %08x",`CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .ADA[12:3],
       `CPU.dataCache_1.ways_0_data.\lane[3].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.\lane[2].l1_byte .CEA,
       `CPU.dataCache_1.ways_0_data.\lane[1].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.\lane[0].l1_byte .CEA,`CPU.dataCache_1.ways_0_data.dataWriteCmd_payload_data);
 end
end
reg [63:0] stopped;
initial if($test$plusargs("pause"))begin
 repeat(5)begin
    repeat(29387)@(negedge clk);
    force dut.ctrl=3'b110;
    repeat(256)@(negedge clk);
    stopped=`CLUSTER.clint_logic_io_time;
    repeat(4096)begin
      @(negedge clk);
      if(`CPU.writeBack_arbitration_isFiring || `CLUSTER.clint_logic_io_time!=stopped)$fatal(1,"pause failed");
    end
    force dut.ctrl=0;
    repeat(20)@(negedge clk);
    if(`CLUSTER.clint_logic_io_time==stopped)$fatal(1,"resume failed");
 end
 $display("PASS five pauses, CLINT held, no retirement after drain");
end
`undef CLUSTER
// Exercise the synthesized USB-report to LiteUART path without emulating USB.
integer nkeys=0;
reg [7:0] observed[0:31];
reg seen_f12=0;
always @(posedge clk)if($test$plusargs("io"))begin
 if(dut.soc_probe_uart_rx_fifo_wrport_we)begin
    observed[nkeys]=dut.rx;
    nkeys=nkeys+1;
 end
 if(dut.menu_req_Z)seen_f12=1;
end
task hid(input [63:0] report);
begin
 force dut.keys=report;
 force dut.key_stb=1;
 @(negedge clk);force dut.key_stb=0;
 repeat(16)@(negedge clk);
end
endtask
initial if($test$plusargs("io"))begin
 repeat(10000)@(negedge clk);
 hid(0);
 hid('h450000);hid(0);
 if(!seen_f12 || nkeys!=0)$fatal(1,"F12 interception %b %d",seen_f12,nkeys);
 force dut.ctrl=6;
 hid('h520000);hid('h280000);
 force dut.ctrl=0;
 repeat(128)@(negedge clk);
 hid(0);
 if(nkeys!=0)$fatal(1,"menu input leaked");
 hid('h040000);hid(0);hid('h050002);hid(0);hid('h060001);hid(0);
 hid('h520000);hid(0);hid('h2b0000);hid(0);hid('h2c0000);hid(0);hid('h4a0000);hid(0);
 for(integer j=0;j<nkeys;j++)$display("rx %h",observed[j]);
 if(nkeys!=11 || {observed[0],observed[1],observed[2],observed[3],observed[4],observed[5],
    observed[6],observed[7],observed[8],observed[9],observed[10]}!==88'h6142031b5b4109201b5b48)
    $fatal(1,"mapped keyboard %d",nkeys);
 $display("PASS mapped F12, hidden keys, Resume, Shift, Ctrl-C, arrow, Tab, Space, Home");
 $finish;
end
integer plane;
initial plane=$fopen("plane.log","w");
always @(posedge clk) if(dut.cells_cells_0_0_s.CEA)begin
 if(!dut.cells_cells_0_1_s.CEA || dut.cells_cells_0_0_s.ADA!=dut.cells_cells_0_1_s.ADA)$fatal(1,"plane halves");
 $fdisplay(plane,"%03x %02x",dut.cells_cells_0_0_s.ADA[13:2],{dut.cells_cells_0_1_s.DI[3:0],dut.cells_cells_0_0_s.DI[3:0]});
end
final begin $fdisplay(plane,"view %05x",dut.view);$fclose(plane); end
