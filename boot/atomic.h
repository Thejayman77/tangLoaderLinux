// Single hart. No interrupts. Force a failing SC by consuming the reservation.
// A load between LR and SC is a test of this implementation's reservation bit.
static __attribute__((noinline)) u32 atomic_case(volatile u32 *p,volatile u32 *q,u32 seed){
 u32 before,seen,ok,failed,old,err=0;
 *q=~seed; *p=seed;
 u32 expect=q==p?seed:~seed;
 asm volatile("fence rw,rw; lr.w.aq %0,(%4); lw %1,0(%5); sc.w.rl %2,%6,(%4); sc.w %3,%7,(%4); fence rw,rw"
 : "=&r"(before),"=&r"(seen),"=&r"(ok),"=&r"(failed)
 : "r"(p),"r"(q),"r"(seed+1),"r"(seed) : "memory");
 if(before!=seed || seen!=expect)err|=1;
 if(ok)err|=2;
 if(!failed)err|=4;
 if(*p!=seed+1)err|=8;
 if(q!=p && *q!=expect)err|=16;
 asm volatile("amoadd.w.aqrl %0,%2,(%1)":"=&r"(old):"r"(p),"r"(17):"memory");
 if(old!=seed+1 || *p!=seed+18)err|=32;
 (void)*q;
 asm volatile("amoswap.w.aqrl %0,%2,(%1)":"=&r"(old):"r"(p),"r"(seed):"memory");
 if(old!=seed+18 || *p!=seed)err|=64;
 if(q!=p && *q!=expect)err|=128;
 return err;
}
