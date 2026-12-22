"""Add passive taps to a private history source copy."""
import sys,shutil
from pathlib import Path
src=Path('.work/history-3/gateware').resolve()
place=int(sys.argv[1])
out=Path(f'.work/bytes-{place}/gateware').resolve()
out.mkdir(parents=True,exist_ok=True)
for f in [*src.glob('*.init'),src/'defines.v']:shutil.copy(f,out)
bus='input watch_bus,watch_wr,input [29:0] watch_addr,input [3:0] watch_sel,input [31:0] watch_data,'
io='output watch_hit,output [7:0] watch_rd,'
names='bus wr addr sel data hit rd'.split()
conn=','.join(f'.watch_{n}(watch_{n})' for n in names)+','
wb='soc_probe_wb_sdram_'
actual=f'''.watch_bus({wb}cyc && {wb}stb && {wb}ack),.watch_wr({wb}we),
.watch_addr({wb}adr),.watch_sel({wb}sel),.watch_data({wb}we ? {wb}dat_w : {wb}dat_r),
.watch_hit(watch_hit),.watch_rd(watch_rd),'''
for f in [*src.glob('Vex*.v'),src/'sipeed_tang_nano_20k.v',src/'top.v']:
    s=f.read_text()
    if f.name=='top.v':
        s=s.replace('wire hist_hit;', 'wire watch_hit;wire [7:0] watch_rd;wire hist_hit;')
        s=s.replace('rd = hist_hit ?', 'rd = watch_hit ? watch_rd : hist_hit ?').replace('.hist_req(req),','.watch_hit(watch_hit),.watch_rd(watch_rd),.hist_req(req),')
    elif f.name.startswith('Vex'):
        s=s.replace('input wire hist_req,',bus+io+'input wire hist_req,').replace('.hist_req(hist_req),',conn+'.hist_req(hist_req),')
        s=s.replace('module DataCache (','module DataCache ('+bus+io+'''
 input watch_stop,watch_reset,watch_ex_fire,input [31:0] watch_pc,input [7:0] watch_rs2,
 input hist_req,hist_we,input [15:0] hist_ca,input [7:0] hist_wd,''')
        s=s.replace('  DataCache dataCache_1 (','  DataCache dataCache_1 ('+conn+'''
 .watch_stop(when_CsrPlugin_l1315 && when_CsrPlugin_l1323 && CsrPlugin_hadException && CsrPlugin_targetPrivilege==1 && CsrPlugin_trapCause==13),
 .watch_pc(writeBack_PC),.watch_reset(systemCd_logic_outputReset),
 .watch_rs2(execute_RS2[7:0]),.watch_ex_fire(execute_arbitration_isFiring),
 .hist_req(hist_req),.hist_we(hist_we),.hist_ca(hist_ca),.hist_wd(hist_wd),''')
        i=s.index('endmodule',s.index('module DataCache ('))
        s=s[:i]+'''
 cache_watch watch(.clk(debugCd_external_clk),.reset(watch_reset),.stop(watch_stop),
 .pc(watch_pc),.eff(io_cpu_writeBack_address),.phys(stageB_mmuRsp_physicalAddress),
 .store(io_cpu_writeBack_storeData),.ex_addr(io_cpu_execute_address),.rs2(watch_rs2),
 .ex(io_cpu_execute_isValid),.ex_wr(io_cpu_execute_args_wr),.ex_fire(watch_ex_fire),
 .wb(io_cpu_writeBack_isValid),.wb_wr(stageB_request_wr),.fire(io_cpu_writeBack_isFiring),
 .hit(stageB_waysHits[0]),.mask(stageB_mask),.ram_we(ways_0_data_wr_en),
 .fill(when_DataCache_l1092),.wa(dataWriteCmd_payload_address),.di(dataWriteCmd_payload_data),
 .be(dataWriteCmd_payload_mask),.re(ways_0_data_rd_en),.transfer(when_DataCache_l821_1),
 .ra(dataReadCmd_payload),.raw(ways_0_data_rd_data),.b(stageB_dataReadRsp_0),
 .bus(watch_bus),.bus_wr(watch_wr),.addr(watch_addr),.sel(watch_sel),.bus_data(watch_data),
 .req(hist_req),.we(hist_we),.ca(hist_ca),.wd(hist_wd),.selected(watch_hit),.rd(watch_rd));
''' +s[i:]
    else:s=s.replace('input wire hist_req,',io+'input wire hist_req,').replace('.hist_req(hist_req),',actual+'.hist_req(hist_req),')
    if f.name.startswith('sipeed') and 'boot_sram boot_bytes' not in s:
        from split import split
        assert not (src/'sipeed_tang_nano_20k_sram.init').read_bytes()
        s=split(s)
    assert 'watch_hit' in s
    (out/f.name).write_text(s)
tcl=(src/'combined.tcl').read_text().replace(str(src),str(out))
(out/'combined.tcl').write_text(tcl.replace('set_option -place_option 3',f'add_file ../../../rtl/shadow.v\nset_option -place_option {place}'))
