"""Compare CP17 system PLL parameters and connectivity against the new netlist."""
import re,sys
from pathlib import Path
def read(mode):
    return Path(f'.work/{mode}/gateware/impl/gwsynthesis/project.vg').read_text()
def params(s,name):
    return dict(re.findall(r'^defparam '+name+r'\.(\w+)=([^;]+);',s,re.M))
def pins(s,name):
    block,=re.findall(r'  rPLL '+name+r' \((.*?)\);',s,re.S)
    return dict(re.findall(r'\.(\w+)\((\w+)\)',block))
base=read('term-3')
s=read('term-dual-'+sys.argv[1])
a=params(base,'pll')
b=params(s,'pll')
assert a and a==b
for net in [base,s]:
    assert pins(net,'pll')['CLKOUTD']=='clk48'
assert pins(s,'vpll')['CLKOUTD']=='sclk'
assert pins(s,'pll')['CLKIN']==pins(s,'vpll')['CLKIN']
assert s.count('  CLKDIV ')==1 and 'DIV_MODE="3.5"' not in s
print('PASS',len(a),'identical system PLL settings and same direct CLKOUTD(clk48)')
print('PASS dedicated video PLL and no fractional divider')
