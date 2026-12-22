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

port='\n  output wire [31:0] trace_pc,'
conn='\n  .trace_pc(trace_pc),'
edit(cpu,[(f'module {cluster} (',f'module {cluster} ('+port),
          ('VexRiscv cores_0_cpu_logic_cpu (','VexRiscv cores_0_cpu_logic_cpu ('+conn),
          ('module VexRiscv (','module VexRiscv (\n  output reg [31:0] trace_pc,'),
          ('  assign lastStagePc = writeBack_PC;', '''  always @(posedge debugCd_external_clk)
    if(writeBack_arbitration_isFiring) trace_pc <= writeBack_PC;
  assign lastStagePc = writeBack_PC;''')])
soc='sipeed_tang_nano_20k'
edit(gate/(soc+'.v'),[(f'module {soc} (',f'module {soc} ('+port),
                      (f'{cluster} {cluster}(',f'{cluster} {cluster}('+conn)])
edit(gate/'top.v',[(f'{soc} soc (',f'wire [31:0] trace_pc;\n{soc} soc ('+conn),
                    ("{16'h4c58,tx_count}",'trace_pc')])
