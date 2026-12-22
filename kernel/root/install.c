// SPDX-License-Identifier: GPL-3.0-or-later
// One-shot supervisor program. OpenSBI enters at 0x40000000. No filesystem
// or write cache. All LBAs are relative to the FPGA's sealed partition.
#include <stdint.h>
typedef uint32_t u32;
#ifndef HOST_TEST
asm(".section .start,\"ax\"\n.global _start\n_start:\n"
    "li sp,0x40780000\nj install\n.previous");
#define CARD ((volatile u32 *)0xf0008000)
#define UART ((volatile u32 *)0xf0001000)
static void show(const char *s){
    while(*s){while(UART[1]){} UART[0]=*s++;}
}
static void stop(const char *why){
    show("\r\nInstallation stopped. "); show(why); show("\r\n");
    for(;;){}
}
#define need(x) do {if(!(x)) stop(#x);} while(0)
static void sector(u32 lba, u32 *buf, int write){
    need(lba < (1u<<25) && CARD[6]==1 && (CARD[2]&13)==9);
    CARD[4]=1;
    if(write) for(unsigned i=0;i<128;i++) CARD[128+i]=buf[i];
    asm volatile("fence iorw,iorw" ::: "memory");
    CARD[write?6:3]=lba;
    // Hardware signals completion after CMD13. Never retry uncertain writes.
    unsigned limit=24000000;
    while(!(CARD[4]&1)) need(--limit);
    need(CARD[2]==(write?9:11) && !CARD[5]);
    if(!write) for(unsigned i=0;i<128;i++) buf[i]=CARD[128+i];
}
static void restart(void){
    CARD[9]=1;
    u32 req=CARD[7];
    need((req&0x700)==0x500);
    CARD[8]=req;
    asm volatile("fence iorw,iorw" ::: "memory");
    *(volatile u32 *)0xf0000000=1;
    for(;;){}
}
#endif
static u32 crc(const u32 *p,unsigned words,u32 poly){
    u32 c=~0u;
    while(words--){
        c^=*p++;
        for(int j=0;j<32;j++) c=(c>>1)^((c&1)?poly:0);
    }
    return c;
}
static void number(unsigned n){
    char text[12], *p=text+sizeof text;
    *--p=0;
    do {*--p='0'+n%10;n/=10;}while(n);
    show(p);
}
static void run(const u32 *stream,const u32 *end,u32 checksum){
    u32 sb[256],readback[128],zero[128];
    for(unsigned i=0;i<128;i++) zero[i]=0;
    need(CARD[0]==0x544c524f && CARD[1]==(1u<<25) && CARD[6]==1);
    show("\r\nChecking Linux installer...\r\n");
    need(end>stream && (~crc(stream,end-stream,0xedb88320u))==checksum);
    unsigned count=*stream++,prev=0;
    need(count && count<32768);
    const u32 *p=stream;
    for(unsigned i=0;i<count;i++){
        need(p<end);
        u32 id=*p++,block=id&0x7fffffff;
        need(block<(1u<<22) && (i+1==count ? id==0 : block>prev));
        prev=block;
        if(!(id>>31)){need(end-p>=1024);p+=1024;}
    }
    need(p==end);
    // Only retry a torn superblock with our UUID. Never replace a valid one.
    const u32 *target=end-1024+256;
    need((target[14]&65535)==0xef53 && crc(target,255,0x82f63b78)==target[255]);
    sector(2,sb,0);sector(3,sb+128,0);
    if((sb[14]&65535)==0xef53){
        for(int i=26;i<30;i++) need(sb[i]==target[i]);
        need(crc(sb,255,0x82f63b78)!=sb[255]);
    }
    show("Installing Linux on SD. Keep power connected.\r\n");
    for(unsigned i=0;i<count;i++){
        u32 id=*stream++,base=(id&0x7fffffff)*8;
        // Publish the ext4 magic only after every other sector is complete.
        for(unsigned slot=0;slot<8;slot++){
            unsigned j=base ? slot : slot==2 ? 7 : slot==7 ? 2 : slot;
            u32 *src=id>>31 ? zero : (u32 *)stream + j*128;
            sector(base+j,src,1);
            if(!(id>>31) || i%128==127 || i+1==count){
                sector(base+j,readback,0);
                for(unsigned k=0;k<128;k++) need(src[k]==readback[k]);
            }
        }
        if(!(id>>31))stream+=1024;
        if(i%128==127 || i+1==count){
            show("Installing Linux on SD  ");number(i+1);show("/");number(count);show(" blocks\r\n");
        }
    }
    show("Installation complete. Restarting Linux.\r\n");
    restart();
}
#ifndef HOST_TEST
extern const u32 blocks[], blocks_end[];
void install(void){run(blocks,blocks_end,BLOCK_CRC);}
#endif
