#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#include "lease.h"
struct extent {uint32_t base,count;};
static uint8_t regs[4096],expected[32];
static int fail=-1,reads;
static int shell_creg_r8(int a){return reads++==fail?-1:regs[a];}
static bool shell_creg_read(int a,void *dst,int n){
 if(reads++==fail)return false;
 memcpy(dst,regs+a,n);return true;
}
bool pin_TLRW(const check_image *p){
 return p->length==3240760 && p->body==303218254 && !memcmp(p->digest,expected,32);
}
bool check_expected(const check_image *p){return false;}
#include "stream_proof.inc"
int main(void){
 struct extent e={16777216,33554432};
 check_image p;
 for(int i=0;i<32;i++)expected[i]=regs[0xb80+i]=i+1;
 regs[0xb1a]=regs[0xb1b]=1;
 for(int i=0;i<4;i++)regs[0xb1c+i]=303218254u>>(8*i);
 assert(stream_proof(&e,3240760,0,&p));
 int n=reads;
 for(fail=0;fail<n;fail++){reads=0;assert(!stream_proof(&e,3240760,0,&p));}
 fail=-1;
 for(int i=0;i<32;i++){
  regs[0xb80+i]^=1;assert(!stream_proof(&e,3240760,0,&p));regs[0xb80+i]^=1;
 }
 assert(!stream_proof(&e,3240761,0,&p));
 assert(!stream_proof(&e,3240760,1,&p));
 regs[0xb1b]=0;assert(!stream_proof(&e,3240760,0,&p));
 puts("PASS digest, size, mode, incomplete stream and every failed register transfer");
}
