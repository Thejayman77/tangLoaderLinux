"""Disposable zero-delay simulation library for accelerated trace cross-checks."""
from pathlib import Path
import sys,re
s=Path(sys.argv[1]).read_text()
# GSR is tied high. Remove procedural assign/deassign on GSR, unsupported by Verilator.
s=re.sub(r'(?ms)^always\s*@\(gsrt\)\s*begin(?:(?!^endmodule).)*?^end\s*$', '',s)
s=s.replace('GSR.GSRO',"1'b1")
for name in ['IODELAY','rPLL','CLKDIV','OSER10']:
    m=re.search(r'(?ms)^module '+name+r'\b.*?^endmodule',s)
    header=m[0].split(';')[0]+';\n'
    body='\n'.join(re.findall(r'(?m)^\s*(?:input|output|parameter)\s+[^;]*;',m[0]))
    s=s[:m.start()]+header+body+('\nassign DO=DI;assign DF=0;' if name=='IODELAY' else '')+'\nendmodule'+s[m.end():]
for width in range(1,5):
    inputs=','.join('I'+str(i) for i in range(width))
    ix=','.join(reversed(inputs.split(',')))
    model=f'module LUT{width} #(parameter [{2**width-1}:0] INIT=0)(output F,input {inputs}); assign F=INIT[{{{ix}}}]; endmodule'
    s=re.sub(r'(?ms)^module LUT'+str(width)+r'\b.*?^endmodule',model,s)
for pin,bit in [('PRESET',1),('CLEAR',0)]:
    s=re.sub(r'(?ms)^always @\(gsrt or '+pin+r'\)\s*begin(?:(?!^endmodule).)*?^end\s+always @\(posedge CLK\) begin',
             f'always @(posedge CLK or posedge {pin}) begin\n if ({pin}) Q_reg <= {bit}; else',s)
Path('fast.v').write_text(s)
