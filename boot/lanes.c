// Diagnostic TLX. Entered in M mode by the unchanged ROM at 407c0000.
// Keep stack and 208 word counters in internal SRAM. No byte writes to counters.
typedef unsigned u32;
asm(".section .start,\"ax\"\n.global _start\n_start:\nli sp,0x10001800\nj main\n.previous");
#define COUNTS ((volatile u32 *)0x10000000)
#define REG(x) (*(volatile u32 *)(x))
#define GAP "nop; nop; nop; nop; "
#define ALIGNED ".balign 64; "
#define LABEL(n) ".global " #n "; " #n ": "
#define STORES(a,b,c,d) "sb %[e],0(%[p]); " a "sb %[m],1(%[p]); " b "sb %[z],2(%[p]); " c "sb %[h],3(%[p]); " d
#define PARAM [p]"r"(p),[e]"r"(want),[m]"r"(want>>8),[h]"r"(want>>24),[z]"r"(inv)
static void __attribute__((noinline)) count(unsigned start,u32 diff,unsigned width){
 for(unsigned i=0;i<width;i++)COUNTS[start+i]+=(diff>>i)&1;
}
static void emit(u32 v){while(REG(0xf0001004)){} REG(0xf0001000)=v&255;}
static void word(u32 v){for(unsigned i=0;i<4;i++)emit(v>>(8*i));}
#include "atomic.h"
void main(void){
 u32 a,b,fail=0,errors=0;
 for(unsigned i=0;i<208;i++)COUNTS[i]=0;
 for(unsigned trial=0;trial<12;trial++){
   u32 inv=0u-(trial&1);
   u32 offset=trial%6<2 ? 0xff4 : trial%6<4 ? 0x7f4 : 0xca4;
   volatile u32 *p=(volatile u32*)((trial<6?0x407dc000:0x10000000)+offset);
   volatile u32 *alias=(volatile u32*)(0x40010000+offset);
   const u32 old=0xc00037e4^inv,want=0xc00037e8^inv,base=0xc00000e8^inv;
   // Evict the cache line via a different tag before checking backing memory.
   #define CHECK(n) do { u32 diff=a^want; (void)*alias; count(n,diff|(*p^want),32); } while(0)
   // Prime with a read allocation. Confirm full-word initialization independently.
   (void)*p;
   *p=old;asm volatile(GAP ::: "memory");fail+=*p!=old;
   asm volatile(ALIGNED LABEL(t1) STORES("","","",GAP) "lw %0,0(%[p])":"=&r"(a):PARAM:"memory");
   CHECK(0);
   *p=old;asm volatile(GAP ::: "memory");fail+=*p!=old;
   asm volatile(ALIGNED LABEL(t2) STORES(GAP,GAP,GAP,GAP) "lw %0,0(%[p])":"=&r"(a):PARAM:"memory");
   CHECK(32);
   // Only the 1->2 transition. Both words are resident in the same cache line.
   *p=old;asm volatile(GAP ::: "memory");p[-1]=base;asm volatile(GAP ::: "memory");
   fail+=*p!=old;fail+=p[-1]!=base;
   asm volatile(ALIGNED LABEL(t3) "sb %[e],0(%[p]); sb %[m],-3(%[p]); " GAP "lw %0,0(%[p]); lw %1,-4(%[p])":"=&r"(a),"=&r"(b):PARAM:"memory");
   CHECK(64);count(96,(b^want)|(p[-1]^want),32);
   // Byte 1 changes, byte 0 must retain E8. Test both instruction distances.
   *p=base;asm volatile(GAP ::: "memory");fail+=*p!=base;
   asm volatile(ALIGNED LABEL(t4a) "sb %[m],1(%[p]); lbu %1,0(%[p]); " GAP "lw %0,0(%[p])":"=&r"(a),"=&r"(b):PARAM:"memory");
   CHECK(128);count(192,b^(want&255),8);
   *p=base;asm volatile(GAP ::: "memory");fail+=*p!=base;
   asm volatile(ALIGNED LABEL(t4b) "sb %[m],1(%[p]); nop; lbu %1,0(%[p]); " GAP "lw %0,0(%[p])":"=&r"(a),"=&r"(b):PARAM:"memory");
   CHECK(160);count(200,b^(want&255),8);
   errors|=atomic_case(p,p,want);
   errors|=atomic_case(p,p-1,want)<<8;
   errors|=atomic_case(p,alias,want)<<16;
 }
 // 128-byte framed report. Low nibble is first bit. Complement checks transport.
 word(0x36314354);word(12);word(fail|(errors<<8));u32 sum=0;
 for(unsigned i=0;i<208;i+=2){
   u32 v=COUNTS[i]|(COUNTS[i+1]<<4);emit(v);sum=sum*33+v;
 }
 word(sum);word(~sum);word(0x444e4534);
 // Freeze both existing rings after the report via one intentional S-mode
 // load from an unmapped page. Only the diagnostic's 4 MiB region is mapped.
 REG(0x40000000)=0;REG(0x40000404)=0x101000cf;
 asm volatile("fence rw,rw; li t0,0x80040000; csrw satp,t0; sfence.vma;"
  "li t0,8192; csrs medeleg,t0; la t0,2f; csrw stvec,t0;"
  "la t0,1f; csrw mepc,t0; li t0,0x1800; csrc mstatus,t0; li t0,0x800; csrs mstatus,t0;"
  "mret; 1: lw t1,0(zero); 2: j 2b" ::: "memory","t0","t1");
 __builtin_unreachable();
}
