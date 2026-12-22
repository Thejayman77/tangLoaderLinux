"""Temporary board probe. Run once on fresh generated stream sources before placement."""
from pathlib import Path

gate=Path('.work/stream/gateware')
cpu,=gate.glob('VexRiscv*.v')
cluster=cpu.stem
def edit(path,changes):
    assert not path.is_symlink()
    s=path.read_text()
    for a,b in changes:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    path.write_text(s)

port='\n  output wire [7:0] trace_byte, input wire [5:0] trace_index, input wire trace_snap,'
conn='\n  .trace_byte(trace_byte), .trace_index(trace_index), .trace_snap(trace_snap),'
trace=Path('rtl/trap_trace.vh').read_text()
edit(cpu,[(f'module {cluster} (',f'module {cluster} ('+port),
          ('VexRiscv cores_0_cpu_logic_cpu (','VexRiscv cores_0_cpu_logic_cpu ('+conn),
          ('module VexRiscv (','module VexRiscv ('+port),
          ('  assign lastStagePc = writeBack_PC;',trace+'\n  assign lastStagePc = writeBack_PC;')])
soc='sipeed_tang_nano_20k'
edit(gate/(soc+'.v'),[(f'module {soc} (',f'module {soc} ('+port),
                      (f'{cluster} {cluster}(',f'{cluster} {cluster}('+conn)])
inspect=Path('rtl/inspect.vh').read_text().replace('TRACE_CLK','clk48')
ports=Path('rtl/inspect_ports.vh').read_text()
edit(gate/'top.v',[('wire [7:0] rd = ua ?',inspect+'wire [7:0] rd = debug_hit ? debug_rd : ua ?'),
                    (f'{soc} soc (',f'{soc} soc (\n'+ports),
                    ("16'h4c58","16'h4c39")])
