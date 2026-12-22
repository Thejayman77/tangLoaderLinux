"""Bind the pinned empty LiteX SRAM to independent byte memories."""
from pathlib import Path
import sys

def split(s, keep_model=False):
    start=s.index('reg [31:0] sram[0:1535];')
    end=s.index('\n',s.index('assign soc_probe_ram_dat_r = sram[sram_adr0];',start))
    instance='''boot_sram boot_bytes(.clk(sys_clk),.addr(soc_probe_ram_adr),
    .we(soc_probe_ram_we),.data(soc_probe_ram_dat_w),.result(soc_probe_ram_dat_r));
'''
    if keep_model:
        instance='`ifdef VERILATOR\n'+s[start:end]+'\n`else\n'+instance+'`endif'
    return s[:start]+instance+s[end:]

if __name__=='__main__':
    root=Path(sys.argv[1])
    path=root/'sipeed_tang_nano_20k.v'
    assert not (root/'sipeed_tang_nano_20k_sram.init').read_bytes()
    path.write_text(split(path.read_text(),keep_model=True))
