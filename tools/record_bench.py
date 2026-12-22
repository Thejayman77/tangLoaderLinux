"""Validate completed bench runs before refreshing the review evidence."""
from pathlib import Path
import re
from shutil import copyfile

variants = ['scrubbed-cold', 'bypass-cold', 'scrubbed-warm']
runs = [Path('.work/bench-' + name) for name in variants]
for file in ('probe.dtb', 'rom.bin'):
    assert len({(run / file).read_bytes() for run in runs}) == 1, file
cycles = []
for run in runs:
    output = (run/'boot.log').read_bytes()
    assert re.search(rb'\nboot-ok-[0-9]+\r?\n', output), run
    assert b'Kernel panic' not in output
    stats = (run/'stats.log').read_text()
    assert 'mismatch' not in stats
    if run.name.endswith('warm'):
        assert stats.count('warm restart') == 2 and output.count(b'OpenSBI v') == 3
    metrics = {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',stats)}
    assert metrics['checked'] > 0
    cycles.append(metrics['prompt_cycles'])
    print(run.name, metrics, 'seconds', cycles[-1]/48e6)
print('Boot time reduction, percent',100*(1-cycles[0]/cycles[1]))
stock = Path('.work/bench-stock-cold/stats.log')
assert 'native=1 phy=0 driven=0' in stock.read_text()
copyfile(stock,'evidence/stock-mismatch.log')
for run in runs:
    for file in ('boot', 'stats'):
        copyfile(run/(file+'.log'), 'evidence/'+run.name+'-'+file+'.log')
