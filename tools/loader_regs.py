from litex.gen import LiteXModule
from litex.soc.interconnect.csr import CSR, CSRStatus
from litex.build.generic_platform import Pins

class LoaderRegs(LiteXModule):
    def __init__(self, platform):
        platform.add_extension([(name, 0, Pins(width)) for name, width in
            [('boot_report',32), ('boot_report_we',1), ('boot_word',32), ('boot_flags',32), ('boot_pop',1),
             ('boot_commit',1), ('boot_reject',1)]])
        io = platform.request
        self.flags = CSRStatus(32, name='flags')
        self.word = CSRStatus(32, name='word')
        self.result = CSR(2, name='result')
        self.report = CSR(32, name='report')
        self.comb += [
            io('boot_report').eq(self.report.wr_data),
            io('boot_report_we').eq(self.report.wr_stb),
            self.flags.status.eq(io('boot_flags')),
            self.word.status.eq(io('boot_word')),
            io('boot_pop').eq(self.word.rd_stb),
            io('boot_commit').eq(self.result.wr_stb & self.result.wr_data[0]),
            io('boot_reject').eq(self.result.wr_stb & self.result.wr_data[1])]
