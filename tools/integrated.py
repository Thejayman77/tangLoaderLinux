"""Fit only. Substitute platform clocks and a byte-wide LiteUART interface."""
from pathlib import Path
import random, sys, os
bypass = "--no-l2" in sys.argv
from l2_reset import ResetTags
from sdr_capture import FallingCapture
from loader_regs import LoaderRegs
from migen import ClockDomain
from litex.gen import LiteXModule
from litex.build.generic_platform import Pins
from litex.soc.cores.cpu.vexriscv_smp import VexRiscvSMP
from litex.soc.cores.uart import UART
from litex.soc.integration.builder import Builder
from litex_boards.targets import sipeed_tang_nano_20k as board

class ExternalClock(LiteXModule):
    def __init__(self, platform, sys_clk_freq, with_hdmi):
        assert sys_clk_freq == 48e6 and not with_hdmi
        self.cd_sys = ClockDomain("sys")
        platform.add_extension([(name, 0, Pins(width)) for name, width in [
            ("soc_reset",1), ("tx_data",8), ("tx_valid",1), ("tx_ready",1),
            ("rx_data",8), ("rx_valid",1), ("rx_ready",1)]])
        # Board backend expects this port name. Wrapper drives it at 48 MHz.
        self.comb += [self.cd_sys.clk.eq(platform.request("clk27")),
                      self.cd_sys.rst.eq(platform.request("soc_reset"))]

class Probe(board.BaseSoC):
    def expose_reboot(self):
        self.platform.add_extension([("guest_reboot", 0, Pins(1))])
        self.comb += self.platform.request("guest_reboot").eq(self.ctrl.soc_rst)

    def add_sdram(self, *args, **kwargs):
        if bypass:
            kwargs["l2_cache_size"] = 0
        # Falling sample at k+2.5, rising transfer at k+3. Keep CL=2.
        # Change only controller scheduling after construction of the PHY.
        if "--stock-read" not in sys.argv:
            phy = kwargs["phy"]
            assert phy.settings.cl == 2 and phy.settings.read_latency == 3
            tap = 0
            if "--stream" in sys.argv:
                self.platform.add_extension([("tap",0,Pins(3))])
                tap = self.platform.request("tap")
            FallingCapture(tap)(phy)
            phy.settings.read_latency = 4
        super().add_sdram(*args, **kwargs)
        if not bypass:
            region = self.bus.regions["main_ram"]
            if (region.origin, region.size) != (0x40000000, 0x800000):
                raise ValueError("Check the invalid tag against the new SDRAM window")
            ResetTags()(self.l2_cache)

    def add_uart(self, **kwargs):
        self.uart = UART()
        self.irq.add("uart", use_loc_if_exists=True)
        io = self.platform.request
        tx, rx = self.uart.source, self.uart.sink
        self.comb += [io("tx_data").eq(tx.data), io("tx_valid").eq(tx.valid),
                      tx.ready.eq(io("tx_ready")), rx.data.eq(io("rx_data")),
                      rx.valid.eq(io("rx_valid")), io("rx_ready").eq(rx.ready)]

board._CRG = ExternalClock
VexRiscvSMP.wishbone_memory = True
rng = random.Random(42)
soc = Probe(cpu_type="vexriscv_smp", cpu_variant="linux", integrated_rom_size=4096,
            integrated_rom_init=[rng.getrandbits(32) for _ in range(1024)],
            integrated_sram_size=6144, with_led_chaser=False, with_buttons=False)
out = Path(".work/stock" if "--stock-read" in sys.argv else (".work/bypass" if bypass else ".work/scrubbed"))
if "--stream" in sys.argv:
    out=Path(".work/stream")
    if os.getenv("BOOT_TRACE"):
        from ram_reader import install
        install(soc)
    soc.expose_reboot()
    soc.loader = LoaderRegs(soc.platform)
    soc.csr.add("loader", n=5)
Builder(soc, output_dir=str(out), compile_software=False).build(run=False)
gate = out / "gateware"
fabric = Path(".work/platform/fabric").resolve()
menu = (fabric / "menu/menu_top.v").read_text()
# Reuse the pinned platform's exact board shell and PLL declarations.
header = menu[menu.index("module menu_top"):menu.index("// ----" + "-"*60 + " buttons")]
(gate / "top.v").write_text(header.replace("module menu_top", "module linux_fit") +
                                Path("rtl/probe_body.vh").read_text())
(gate / "defines.v").write_text(f'`define TL_FONT_HEX "{fabric}/osd/font8x16.hex"\n')
if "--stream" in sys.argv:
    with (gate/"defines.v").open("a") as defs:
        defs.write("`define STREAM 1\n")
sources = ["reset/tl_reset", "shell/tl_shell", "hotkeys/tl_hotkeys", "osd/tl_osd",
           "usb/vendor/usbh_crc5", "usb/vendor/usbh_crc16", "usb/vendor/usbh_sie",
           "usb/vendor/usb_fs_phy", "usb/tl_usb", "usb/tl_usb_port"]
lines = (gate / "run.tcl").read_text().splitlines()
cmds = [lines[0], f"add_file {fabric}/menu/menu.cst", "add_file ../../../rtl/fit.sdc",
        "add_file defines.v", *[f"add_file {fabric}/{unit}.v" for unit in sources],
        f"source {fabric}/video/hdmi_audio.tcl", *lines[3:-1], "add_file ../../../rtl/diagnostic.v", "add_file ../../../rtl/boot_stream.v", "add_file ../../../rtl/sdr_bit.v", "add_file ../../../rtl/guest_reset.v", "add_file top.v",
        "set_option -top_module linux_fit", "set_option -verilog_std sysv2017", "run all"]
bindings=[i for i,line in enumerate(cmds) if line.endswith("/Ram_1w_1rs_Generic.v")]
if len(bindings)!=1: raise ValueError("Expected one pinned Vex RAM binding")
cmds[bindings[0]]="add_file ../../../rtl/l1_data.v"
(gate / "combined.tcl").write_text("\n".join(cmds)+"\n")
