`timescale 1ns/1ps
module rf_tb;
GSR GSR(.GSRI(1'b1));
reg clk=0, advance, we;
reg [31:0] fetch, wd, refmem[0:31];

reg [4:0] a,b;
integer n=0, held=0, seed=1001;
VexRiscv dut(.clk48(clk),.systemCd_logic_outputReset(1'b0));
`include "rf.svh"
task step(input take,input [4:0] x,y,input write_en,input [4:0] dst,input [31:0] data);
begin
 advance=take; fetch={7'b0,y,x,15'b0}; we=write_en; wb=0;wb[11:7]=dst; wd=data;
 #10;
 if(dut.lastStageRegFileWrite_valid!==we || (we && (dut.lastStageRegFileWrite_payload_address!==dst || dut.lastStageRegFileWrite_payload_data!==data)))
   $fatal(1,"stimulus %d we=%b dst=%h data=%h vs %h",n,dut.lastStageRegFileWrite_valid,dut.lastStageRegFileWrite_payload_address,dut.lastStageRegFileWrite_payload_data,data);
 if(take)begin a=x;b=y;end
 else if(we && (dst==a || dst==b))held=held+1;
 if(we)refmem[dst]=data;
 clk=1; #10;
 if(n>=32 && (rs1!==refmem[a] || rs2!==refmem[b] || dut.IBusCachedPlugin_cache_io_cpu_decode_data[24:15]!=={b,a}))
   $fatal(1,"cycle %d take=%b decoded=%h rs1 x%d %h expected %h rs2 x%d %h expected %h",n,take,dut.IBusCachedPlugin_cache_io_cpu_decode_data[24:15],a,rs1,refmem[a],b,rs2,refmem[b]);
 clk=0; n=n+1;
end endtask
initial begin
 force dut.IBusCachedPlugin_cache.IBusCachedPlugin_cache_io_cpu_fetch_data=fetch;
 force dut.IBusCachedPlugin_iBusRsp_stages_3_input_ready=advance;
 force dut.switch_Fetcher_l365=0;
 force dut._zz_2=0;
 force dut.memory_to_writeBack_INSTRUCTION=wb;
 force dut.memory_to_writeBack_REGFILE_WRITE_DATA=wd;
 force dut.memory_to_writeBack_REGFILE_WRITE_VALID=we;
 force dut.memory_to_writeBack_MEMORY_ENABLE=0;
 force dut.memory_to_writeBack_IS_MUL=0;
 force dut.writeBack_arbitration_isValid=1;
 force dut.writeBack_arbitration_isFiring=1;
 for(integer i=0;i<32;i++)step(1,2,2,1,i,i);
 for(integer j=1;j<=8;j++)begin
   step(1,2,2,1,2,'hc01a9e40);
   repeat(j-1)step(0,3,4,1,7,42);
   step(0,1,9,1,2,'hc01a9e20);
   repeat(4)step(0,5,6,0,2,0);
 end
 repeat(10000)step($random(seed),$random(seed),$random(seed),$random(seed),$random(seed),$random(seed));
 $display("PASS %d two-port checks, %d writes to held sources",n-32,held);
 $finish;
end
endmodule
