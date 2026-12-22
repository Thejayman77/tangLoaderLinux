"""Replace the board's 32 inferred pad cells before LiteX lowers them."""
from migen import Instance
from migen.fhdl.decorators import ModuleTransformer
from litex.build.io import SDRTristate


class FallingCapture(ModuleTransformer):
    def __init__(self, tap=0):
        self.tap = tap

    def transform_fragment(self, phy, fragment):
        pads = sorted((x for x in fragment.specials if isinstance(x, SDRTristate)),
                      key=lambda x: x.duid)
        if len(pads) != 32:
            raise ValueError("Unexpected SDR bus geometry")
        for pin in pads:
            fragment.specials.remove(pin)
            fragment.specials.add(Instance("sdr_bit", i_tap=self.tap, i_clk=pin.clk, i_wr=pin.o,
                                            i_oe=pin.oe, io_dq=pin.io, o_rd=pin.i))
