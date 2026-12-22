"""Fail closed if a rebuild loses serializer reset analysis or timing."""
from pathlib import Path
import re
import sys

def check(report,vga=False,dual=False):
    serial="vpll/CLKOUTD" if dual else ("pll/CLKOUTD" if vga else "pll/CLKOUT")
    if dual:
        for name,hz,pin in [('clk48','48.000','pll/CLKOUTD'),('pclk','25.200','pdiv/CLKOUT'),
                            ('vpll/CLKOUTD.default_gen_clk','126.000','vpll/CLKOUTD')]:
            rows=[r.split() for r in report.splitlines() if len(r.split())>=10 and r.split()[1:3]==[name,'Generated']]
            if len(rows)!=1 or rows[0][4]!=hz+'MHz' or rows[0][-1]!=pin:
                raise ValueError((name,rows))
        print('PASS baseline 48 MHz PLL output, VGA 25.2 MHz pixel and 126 MHz serializer clocks')
    for kind in ('Setup','Hold'):
        match = re.search(r'<Numbers of '+kind+r' Violated Endpoints>:(\d+)',report)
        if not match or int(match[1]):
            raise ValueError(kind+' violations or missing summary')
    if re.search(r'^\s*\d+\s+-[\d.]+\s+.*Pulse Width',report,re.M):
        raise ValueError('Pulse width violation')
    for kind,edge in [('recovery','F'),('removal','R')]:
        block = report.split('report_timing -'+kind+' ',1)[1].split('\n\n',1)[0]
        matches = re.findall(r'^\s*\d+\s+([-\d.]+)\s+video/ser_reset_s0/Q\s+video/ch\[(\d)\]\.ser10/RESET\s+pclk:\[R\]\s+'+serial+r'\.default_gen_clk:\['+edge+r'\]',block,re.M)
        if sorted(lane for slack,lane in matches)!=list('0123'):
            raise ValueError('Missing serializer '+kind+' checks')
        worst = min(float(slack) for slack,lane in matches)
        if worst<=0:
            raise ValueError('Insufficient serializer '+kind+' slack')
        print(f'PASS four lanes, minimum {kind} slack {worst:.3f} ns')
    print('PASS zero reported setup and hold violations')

if __name__=='__main__':
    check(Path(sys.argv[1] if len(sys.argv)>1 else '.work/stream/gateware/impl/pnr/project.tr').read_text(), '--vga' in sys.argv, '--dual' in sys.argv)
