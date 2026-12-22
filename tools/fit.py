"""Standalone area probe only. Synthetic ROM is deliberately nonbootable."""
import random, sys
from litex.soc.cores.cpu.vexriscv_smp import VexRiscvSMP
from litex.soc.integration.builder import Builder
from litex_boards.targets.sipeed_tang_nano_20k import BaseSoC
size = int(sys.argv[1])
rng = random.Random(42)
VexRiscvSMP.wishbone_memory = True
soc = BaseSoC(cpu_type="vexriscv_smp", cpu_variant="linux", l2_size=2048,
    integrated_rom_size=size*1024, integrated_sram_size=0x1800,
    integrated_rom_init=[rng.getrandbits(32) for _ in range(size*256)],
    with_led_chaser=False, with_buttons=False)
Builder(soc, output_dir=f".work/fit{size}", compile_software=False).build(run=False)
