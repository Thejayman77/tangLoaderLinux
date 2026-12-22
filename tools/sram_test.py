"""Test mapped LiteX SRAM, including bank flops and both levels of output LUTs."""
from pathlib import Path
import os,re,subprocess,sys
s=Path(sys.argv[1]).read_text()
module=re.search(r'^module boot_sram .*?^endmodule',s,re.M|re.S)[0]
if 'input [9:2] card_addr;' in module:
    assert 'input [10:8] soc_probe_pbus_adr;' in module
    module='`define SPLIT_SRAM_ADDR\n'+module
Path('.work/sram.svh').write_text(module+'\n')
prim=Path(os.getenv('GOWIN_EDA','/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA'))/'IDE/simlib/gw2a/prim_sim.v'
subprocess.run(['iverilog','-g2012','-I.work','-s','sram_tb','-o','.work/sram',prim,'sim/sram_tb.sv'],check=True)
subprocess.run(['vvp','.work/sram'],check=True)
