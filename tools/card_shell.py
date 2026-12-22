"""Build the isolated test shell. Leave the pinned tree and controller alone."""
from pathlib import Path
p=Path('.work/platform/fabric/shell/tl_shell.v')
s=p.read_text()
assert s.count('if (!SD) err <= 1;')==4
s=s.replace('// SD card, SPI mode','''input sd_block,
    input sd_closing,
    output sd_idle,
    // SD card, SPI mode''')
s=s.replace('if (!SD) err <= 1;', 'if (!SD || sd_block || sd_closing) err <= 1;')
# Reset the shell's latched select before it is ever reconnected.
s=s.replace('sp_start <= 0;', 'sp_start <= 0; if (sd_block) r_sd_cs_n <= 1;')
# Exclude an incoming command in the exact clock of the grant.
s=s.replace('wire menu_reset =','''assign sd_idle = !cmd_stb && !busy && !sp_start && !sp_run &&
                     !r_sd_clk;
    wire menu_reset =''')
assert s.count('assign sd_idle')==1 and s.count('sd_block ||')==4
out=Path('.work/card-ro')
out.mkdir(exist_ok=True)
(out/'tl_shell.v').write_text(s)
