integer return_fd;
initial return_fd=$fopen("return.trace","w");
reg in_call=0;
always @(posedge clk)begin
 if(guest_rst)in_call<=0;
 else begin
   if(`CPU.lastStageIsFiring && `CPU.lastStagePc==32'hc011397c)in_call<=1;
   if(in_call)begin
     if(`DC.ways_0_data_wr_en && `DC.dataWriteCmd_payload_address==10'h3fd)
        $fdisplay(return_fd,"L1 pc=%h data=%h mask=%h",`CPU.writeBack_PC,`DC.dataWriteCmd_payload_data,`DC.dataWriteCmd_payload_mask);
     if(`DC.io_mem_cmd_valid && `DC.io_mem_cmd_ready && `DC.io_mem_cmd_payload_address[31:6]==(32'h407dcff4>>6))
        $fdisplay(return_fd,"bus pc=%h addr=%h wr=%b data=%h mask=%h",`CPU.writeBack_PC,`DC.io_mem_cmd_payload_address,`DC.io_mem_cmd_payload_wr,`DC.io_mem_cmd_payload_data,`DC.io_mem_cmd_payload_mask);
     if(`CPU.writeBack_PC==32'h407c0708 && `CPU.lastStageIsFiring)begin
        $fdisplay(return_fd,"load hit=%b address=%h B=%h result=%h",`DC.stageB_waysHits,`DC.stageB_mmuRsp_physicalAddress,`DC.stageB_dataReadRsp_0,`CPU.lastStageRegFileWrite_payload_data);
        $fflush(return_fd);
        in_call<=0;
     end
   end
 end
end
`ifdef SBI_BIT_CONTROL
// Testbench only. Change one bit of the simulated cache after the four stores.
reg flip_once=0;
always @(negedge clk)begin
 if(in_call && !flip_once && `CPU.writeBack_PC==32'h407c6730)begin
   if(`DC.ways_0_data.ram_block[1021]!==32'hc00037e8)$fatal(1,"unexpected return word");
   `DC.ways_0_data.ram_block[1021]=32'hc00037a8;
   flip_once<=1;
   $fdisplay(return_fd,"test-only flip 407dcff4 C00037E8 -> C00037A8");
 end
 if(flip_once && `CPU.CsrPlugin_scause_exceptionCode==13 && `CPU.CsrPlugin_sepc==32'hc0108ad0)begin
   $fdisplay(return_fd,"fault sepc=%h cause=%d stval=%h",`CPU.CsrPlugin_sepc,`CPU.CsrPlugin_scause_exceptionCode,`CPU.CsrPlugin_stval);
   $fflush();
   $finish;
 end
end
`endif
