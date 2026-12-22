"""Instrument a private copy of the pinned trap build. Keep D600 unchanged."""
from pathlib import Path
import shutil,sys
src=Path('.work/stream/gateware').resolve()
place=int(sys.argv[1])
out=Path(f'.work/history-{place}/gateware').resolve()
out.mkdir(parents=True,exist_ok=True)
for path in [*src.glob('*.init'),src/'defines.v']:shutil.copy(path,out)
port='input wire hist_req,hist_we, input wire [15:0] hist_ca, input wire [7:0] hist_wd, output wire hist_hit, output wire [7:0] hist_rd,'
names='req we ca wd hit rd'.split()
def connect(prefix):
    return ','.join(f'.hist_{n}({prefix if n in names[:4] else "hist_"}{n})' for n in names)+','
for f in [*src.glob('Vex*.v'),src/'sipeed_tang_nano_20k.v',src/'top.v']:
    s=f.read_text()
    if f.name=='top.v':
        s=s.replace('wire [7:0] trace_byte,receipt;', 'wire hist_hit;wire [7:0] hist_rd,trace_byte,receipt;')
        s=s.replace('rd = debug_hit ?', 'rd = hist_hit ? hist_rd : debug_hit ?').replace('.trace_byte(trace_byte),',connect('')+'.trace_byte(trace_byte),')
    else:
        s=s.replace('output wire [7:0] trace_byte,',port+'output wire [7:0] trace_byte,').replace('.trace_byte(trace_byte),',connect('hist_')+'.trace_byte(trace_byte),')
    if f.name.startswith('Vex'):
        token='assign trace_byte=view_data[trace_index*8+:8];'
        assert s.count(token)==1
        s=s.replace(token,token+'''
boot_history history(.clk(debugCd_external_clk),.reset(systemCd_logic_outputReset),
 .retire(writeBack_arbitration_isFiring),.wr(lastStageRegFileWrite_valid),
 .trap(trap_entry),.exception(CsrPlugin_hadException),.priv(CsrPlugin_targetPrivilege),
 .cause(CsrPlugin_trapCause),.pc(writeBack_PC),.insn(writeBack_INSTRUCTION),
 .value(lastStageRegFileWrite_payload_data),.bad(CsrPlugin_exceptionPortCtrl_exceptionContext_badAddr),
 .req(hist_req),.we(hist_we),.ca(hist_ca),.wd(hist_wd),.hit(hist_hit),.rd(hist_rd));''')
    assert 'hist_hit' in s
    (out/f.name).write_text(s)
tcl=(src/'combined.tcl').read_text().replace(str(src),str(out))
(out/'combined.tcl').write_text(tcl.replace('run all',f'add_file ../../../rtl/history.v\nset_option -place_option {place}\nrun all'))
