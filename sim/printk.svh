// Trace early kernel format arguments in the pinned checkpoint 10 kernel.
`define GPR(n) `CPU.RegFilePlugin_regFile[n]
integer console_bytes=0;
always @(posedge clk) begin
 if(guest_rst) console_bytes<=0;
 else if(txv)console_bytes<=console_bytes+1;
 if(`CPU.lastStageIsFiring && console_bytes==1566)
 case(`CPU.lastStagePc)
 32'hc011397c,32'hc0113d84,32'hc00037e8,32'hc0113db8,32'hc0113dbc,32'hc0113dd0,32'hc0001dbc,
 32'hc0026d14,32'hc002879c,32'hc00283ec,32'hc0026a04,32'hc0026adc,32'hc0108a64,32'hc0108ad0:
 begin
  $display("TRACE n=%0d pc=%h ra=%h sp=%h a0=%h a2=%h a3=%h s2=%h s8=%h s9=%h traps=%0d",console_bytes,`CPU.lastStagePc,`GPR(1),`GPR(2),`GPR(10),`GPR(12),`GPR(13),`GPR(18),`GPR(24),`GPR(25),`CPU.entries);
  $fflush();
 end
 endcase
 if(console_bytes==1566 && `CPU.trap_entry) $display("EVENT trap at %h target=%h",`CPU.writeBack_PC,`CPU.CsrPlugin_jumpInterface_payload);
end
`undef GPR
