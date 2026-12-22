"""Board-specific transform for the pinned LiteX 128-byte Wishbone cache."""
from migen import If, Memory, Mux, ResetSignal, Signal
from migen.fhdl.decorators import ModuleTransformer


class ResetTags(ModuleTransformer):
    """Use the existing tag write port while sys_rst holds the guest for >=8 clocks.

    Zero is a clean, impossible tag for byte addresses 0x40000000..0x407fffff.
    Do not use this on a cache that sees address zero or local offsets.
    """
    def transform_fragment(self, cache, fragment):
        tags, = [mem for mem in fragment.specials
                 if isinstance(mem, Memory) and mem.name_override == 'tag_mem']
        port, = tags.ports
        if (tags.depth, tags.width, len(port.we), len(cache.master.adr)) != (8, 28, 1, 30):
            raise ValueError("L2 geometry changed. Recheck tag encoding and reset duration.")
        # This counter MUST keep running while the rest of sys is reset.
        index = Signal(3, reset_less=True, name="scrub_index")
        fragment.sync['sys'].append(If(ResetSignal(), index.eq(index + 1))
                                   .Else(index.eq(0)))
        # Mux only at the memory boundary. Keep the original combinational
        # FSM and dirty-bit calculation separate from the port drivers.
        for name, value in (("adr", index), ("dat_w", 0), ("we", 1)):
            normal = getattr(port, name)
            actual = Signal.like(normal, name="scrub_" + name)
            setattr(port, name, actual)
            fragment.comb.append(actual.eq(Mux(ResetSignal(), value, normal)))
