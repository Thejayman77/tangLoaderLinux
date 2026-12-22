"""Probe both mapped read muxes before pipeline bypass. Fail on a changed mapping."""
import os, re, subprocess, sys
from pathlib import Path
net=Path(sys.argv[1])
s=net.read_text().split('module VexRiscv (')[1].split('endmodule')[0]
lut=re.compile(r"  LUT3 decode_RS([12])_(\d+)_\w+ \(\s+\.F\((.*?)\),\s+\.I0\((.*?)\),\s+\.I1\((.*?)\),\s+\.I2\((.*?)\)\s+\);\ndefparam \w+.INIT=8'h(..);")
taps={}
for p,i,out,a,b,sel,h in lut.findall(s):
    i=int(i)
    if p=='1' and re.fullmatch(r'RegFilePlugin_regFile_\d+_REDUCAREG_G',sel):
        lo=f'_zz_RegFilePlugin_regFile_port0[{i}]'
        hi=sel.replace('REDUCAREG','DIAREG')+f'[{i}]'
    elif p=='2' and sel=='IBusCachedPlugin_cache_io_cpu_decode_data[24]':
        lo,hi=(f'RegFilePlugin_regFile_{j+i}' for j in (84,116))
    else: continue
    assert {a,b}=={lo,hi} and (p,i) not in taps
    mux=0xca if a==lo else 0xac
    assert int(h,16) in (mux,mux^255)
    taps[p,i]=('~' if int(h,16)!=mux else '')+'dut.'+out
with open('.work/rf.svh','w') as f:
    width=re.search(r'wire (\[\d+:\d+\]) memory_to_writeBack_INSTRUCTION;',s)[1]
    print('reg '+width+' wb;',file=f)
    for p in '12':
        print('wire [31:0] rs'+p+'={'+','.join(taps[p,i] for i in reversed(range(32)))+'};',file=f)
prim=Path(os.getenv('GOWIN_EDA','/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA'))/'IDE/simlib/gw2a/prim_sim.v'
subprocess.run(['iverilog','-g2012','-I.work','-s','rf_tb','-o','.work/rf',net,prim,'sim/rf_tb.sv'],check=True)
subprocess.run(['vvp','.work/rf'],check=True)
