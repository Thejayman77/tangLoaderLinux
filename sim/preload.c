// Simulation ROM only. SDRAM is externally preloaded by the testbench.
#include <generated/soc.h>
#include <generated/sdram_phy.h>
asm(".section .start,\"ax\"\n.global _start\n_start:\n"
    "li sp,0x10001800\nj boot\n.previous");
void boot(void) {
    sdram_dfii_control_write(0);
    init_sequence();
    sdram_dfii_control_write(DFII_CONTROL_SEL);
    volatile uint32_t *mem=(void *)0x40400000;
    for (int i=0;i<128;i++) mem[i]=0xabcd0000u+i;
    for (int i=0;i<128;i++) if(mem[i]!=0xabcd0000u+i) {
        uart_rxtx_write('!');
        for(;;);
    }
    uart_rxtx_write('>');
    asm volatile("csrci mstatus,8\ncsrw mie,zero\ncsrw satp,zero\nfence rw,rw\nfence.i\n"
                 "li a0,0\nli a1,0x40780000\nli t0,0x407c0000\njr t0" ::: "memory");
    __builtin_unreachable();
}
