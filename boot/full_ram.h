// Temporary diagnostic image only. No stack or code in external RAM.
// The shell exposes each 16-bit field in a four-byte counter slot.
static void field(unsigned index,uint32_t value) {
    loader_report_write((index<<17)|(value&65535));
    loader_report_write(((index+1)<<17)|(value>>16));
}
static void diagnose(void) {
    volatile uint32_t *base=(volatile uint32_t *)0x40000000;
    unsigned stage=1,addr=0,want=0,got=0;
    for(;stage<=2;stage++){
        unsigned mask=stage==1?0:~0u;
        for(unsigned i=0;i<0x200000;i++) base[i]=((unsigned)&base[i])^mask;
        asm volatile("fence rw,rw" ::: "memory");
        for(unsigned i=0;i<0x200000;i++){
            addr=(unsigned)&base[i];
            want=addr^mask;
            got=base[i];
            if(got!=want) goto report;
        }
    }
    // Force both direct-mapped caches off this line before each check.
    volatile uint32_t *p=(volatile uint32_t *)0x407cc020;
    *p=0x76543210;
    want=0x76543210;
    for(;stage<=8;stage++){
        unsigned half=stage>=7;
        unsigned lane=half?(stage-7)*2:stage-3;
        unsigned shift=lane*8;
        unsigned val=half?0xcde0+lane:0xa0+lane;
        addr=(unsigned)p+lane;
        if(half) *(volatile uint16_t *)addr=val;
        else *(volatile uint8_t *)addr=val;
        want=(want & ~((half?65535u:255u)<<shift)) | (val<<shift);
        asm volatile("fence rw,rw" ::: "memory");
        for(unsigned i=0;i<4096;i++) (void)base[i];
        got=*p;
        if(got!=want) goto report;
    }
    stage=0;
report:
    field(0,stage); field(2,addr); field(4,want); field(6,got);
    field(8,0x52414d39);
    loader_report_write(0x80000000);
    while(loader_flags_read()&128) {}
}
