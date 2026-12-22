// File loader in internal ROM. Only SDRAM payload addresses are writable.
#include <generated/soc.h>
#include <generated/sdram_phy.h>
asm(".section .start,\"ax\"\n.global _start\n_start:\n"
    "li sp,0x10001800\nj boot\n.previous");
static void fail(void) __attribute__((noreturn));
static void fail(void) {
    loader_result_write(2);
    for(;;);
}
static uint32_t next(void) {
    while(!(loader_flags_read() & 1)) {}
    return loader_word_read();
}
static void copy(uint32_t to, uint32_t len) {
    while (len>=4) {
        *(volatile uint32_t *)to=next();
        to+=4;
        len-=4;
    }
    if(len) {
        uint32_t f;
        do f=loader_flags_read(); while(!(f&1));
        if(((f>>3)&7)!=len) fail();
        uint32_t tail=loader_word_read();
        while(len--) {
            *(volatile uint8_t *)to++=tail;
            tail>>=8;
        }
    }
}
#ifdef BOOT_TRACE
#include "full_ram.h"
#else
// Each 64 KiB pass exceeds both caches. Use opposite data at both
// ends of RAM. Code and the per-bit totals stay in internal memories.
static uint32_t pattern(unsigned pass, unsigned i) {
    if(pass<2) return (pass?0x55555555u:0xaaaaaaaau)+i*0x9e3779b9u;
    if(pass<4) return 0u-((i^pass)&1);
    return 1u<<((i+pass)&31);
}
static void diagnose(void) {
    volatile uint32_t errors[32];
    for(unsigned b=0;b<32;b++) errors[b]=0;
    for(unsigned pass=0;pass<6;pass++) {
        volatile uint32_t *ram=(volatile uint32_t *)((pass&1)?0x407f0000:0x40000000);
        for(unsigned i=0;i<16384;i++) ram[i]=pattern(pass,i);
        asm volatile("fence rw,rw" ::: "memory");
        for(unsigned i=0;i<16384;i++) {
            uint32_t diff=ram[i]^(pattern(pass,i));
            if(diff) for(unsigned b=0;b<32;b++) errors[b]+=(diff>>b)&1;
        }
    }
    for(unsigned b=0;b<32;b++) loader_report_write((b<<17)|errors[b]);
    loader_report_write(0x80000000);
    while(loader_flags_read()&128) {}
}
#endif
static void show(const char *s) {
    while (*s) {
        while (uart_txfull_read()) {}
        uart_rxtx_write(*s++);
    }
}
void boot(void) {
    sdram_dfii_control_write(0);
    init_sequence();
    sdram_dfii_control_write(DFII_CONTROL_SEL);
    while(!(loader_flags_read()&1)) if(loader_flags_read()&128) diagnose();
    if(next()!=0x31584c54) fail();
    uint32_t kernel=next(), dt=next(), sbi=next();
    if(!kernel || kernel>0x780000 || !dt || dt>0x40000 || !sbi || sbi>0x20000 ||
       ((kernel|dt)&3) || kernel+dt+sbi+20 != (loader_flags_read()>>8)) fail();
    copy(0x40000000,kernel);
    copy(0x40780000,dt);
    // Compare the streamed SBI with a readback before jumping.
    uint32_t expected=0;
    for(unsigned i=0;i<(sbi&~3u);i+=4) {
        uint32_t v=next();
        *(volatile uint32_t *)(0x407c0000+i)=v;
        expected=((expected<<5)|(expected>>27))^v;
    }
    copy(0x407c0000+(sbi&~3u),sbi&3);
    asm volatile("fence rw,rw" ::: "memory");
    loader_result_write(1);
    while(!(loader_flags_read()&2)) {}
    show("Loaded. ");
    uint32_t got=0;
    for(unsigned i=0;i<(sbi&~3u);i+=4)
        got=((got<<5)|(got>>27))^*(volatile uint32_t *)(0x407c0000+i);
    if(got!=expected){
        show("SBI readback failed.");
        for(;;) {}
    }
    show("Starting OpenSBI. ");
    asm volatile("csrci mstatus,8\ncsrw mie,zero\ncsrw satp,zero\nfence rw,rw\nfence.i\n"
                 "li a0,0\nli a1,0x40780000\nli t0,0x407c0000\njr t0" ::: "memory");
    __builtin_unreachable();
}
