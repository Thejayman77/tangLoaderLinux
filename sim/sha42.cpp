#include "Vboot_stream.h"
#include <cstdio>
#include <cassert>
#include <vector>
#include <fstream>
#include <iterator>
#include <iostream>
Vboot_stream s;
void tick(){s.clk=0;s.eval();s.clk=1;s.eval();}
int reg(int a){s.ca=a;s.req=1;tick();assert(s.ack);s.req=0;return s.rd;}
void load(const std::vector<unsigned char>& b,bool abort=false){
 s.hold=0;s.wr=0;s.we=0;s.req=0;tick();s.hold=1;tick();
 for(int i=0;i<4;i++){s.we=1;s.wd=b.size()>>(8*i);reg(0xb04+i);}
 s.we=0;assert(!reg(0xb1a));s.pop=1;
 for(unsigned i=0;i<b.size();i++){
  if(abort && i==70)return;
  s.addr=i;s.data=b[i];s.wr=1;s.eval();
  int stall=0;
  while(!s.ready){tick();assert(++stall<500);}
  tick();
 }
 s.addr=b.size();s.data=255;tick();s.wr=0;
 for(int t=0;t<800;t++)tick();
 assert(reg(0xb1a)==reg(0xb1b));
 if(reg(0xb1a))for(int i=0;i<32;i++)printf("%02x",reg(0xb80+i));
 else printf("denied");
 puts("");
}
int main(){
 s.reset=1;tick();s.reset=0;
 std::ifstream f("vectors",std::ios::binary);unsigned n;
 while(f.read((char*)&n,4)){std::vector<unsigned char>b(n);assert(f.read((char*)b.data(),n));if(n==121)load(b,true);load(b);}
}
