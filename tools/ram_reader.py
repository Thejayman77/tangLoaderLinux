"""Diagnostic-only, fixed addresses. Arbitrate one read between Wishbone cycles."""
from migen import If, Signal, Mux, Cat, Constant
from litex.soc.interconnect import wishbone
from litex.build.generic_platform import Pins

def install(soc):
    bus=soc.bus
    cache=bus.slaves['main_ram']
    assert cache is soc.l2_cache.master and len(cache.adr)==30
    cpu=wishbone.Interface(data_width=32,address_width=32,addressing='word')
    bus.slaves['main_ram']=cpu
    io=soc.platform
    io.add_extension([(name,0,Pins(n)) for name,n in [('inspect',1),('item',4),('answer',32),('receipt',8)]])
    request,item,data,status=[io.request(n) for n in ('inspect','item','answer','receipt')]
    pending,grant,valid=[Signal(name="inspect_"+n) for n in ("pending","grant","valid")]
    index=Signal(4)
    address=Signal(30)
    soc.sync += [
        If(request & ~pending & ~grant & (item<=12),
            pending.eq(1), valid.eq(0), index.eq(item),
            address.eq(Mux(item==0,0x407cc020//4,0x407c9b58//4-1+item))),
        If(pending & ~cpu.cyc, grant.eq(1),pending.eq(0)),
        If(grant & cache.ack, data.eq(cache.dat_r),valid.eq(1),grant.eq(0))]
    soc.comb += [
        status.eq(Cat(index,valid,pending,grant,Constant(1,1))),
        cache.adr.eq(Mux(grant,address,cpu.adr)),
        cache.cyc.eq(cpu.cyc|grant), cache.stb.eq(cpu.stb|grant),
        cache.we.eq(cpu.we & ~grant), cache.sel.eq(Mux(grant,15,cpu.sel)),
        cache.dat_w.eq(cpu.dat_w),cache.cti.eq(Mux(grant,0,cpu.cti)),cache.bte.eq(cpu.bte),
        cpu.dat_r.eq(cache.dat_r),cpu.ack.eq(cache.ack & ~grant),cpu.err.eq(cache.err & ~grant)]
