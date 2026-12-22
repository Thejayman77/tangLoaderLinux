// CPU-only simulation. Ideal RAM and simple LiteUART model, real CLINT/PLIC.
#include "Vcpu.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <cstdint>
static uint32_t mem[0x800000/4];
static void load(const char *file, unsigned offset, unsigned limit){
    std::ifstream f(file, std::ios::binary|std::ios::ate);
    auto bytes=f.tellg();
    if(bytes<=0 || bytes>limit-offset || !f.seekg(0).read((char*)mem+offset,bytes))
        throw std::runtime_error(file);
}
int main(){
    load("Image",0,0x780000);
    load("probe.dtb",0x780000,0x7c0000);
    load("opensbi.bin.tangnano20k",0x7c0000,0x800000);
    // a0=hart 0, a1=dtb, jump to OpenSBI
    const uint32_t rom[16]={0x00000513,0x407805b7,0x407c02b7,0x00028067};
    Vcpu c;
    std::string log, rx;
    unsigned enable=0, pending=0, scratch=0x12345678;
    bool sent=false;
    for(unsigned t=0;t<200000000;t++){
        c.debugCd_external_reset=t<32;
        c.debugCd_external_clk=0;
        c.eval();
        uint32_t a=c.peripheral_ADR<<2,d=c.peripheral_DAT_MOSI;
        bool req=c.peripheral_CYC && c.peripheral_STB;
        bool cl=req && (a>>16)==0xf001, pl=req && (a>>22)==0x3c3;
        c.clintWishbone_CYC=c.clintWishbone_STB=cl;
        c.plicWishbone_CYC=c.plicWishbone_STB=pl;
        c.clintWishbone_ADR=c.peripheral_ADR&16383;
        c.plicWishbone_ADR=c.peripheral_ADR&1048575;
        c.clintWishbone_WE=c.plicWishbone_WE=c.peripheral_WE;
        c.clintWishbone_DAT_MOSI=c.plicWishbone_DAT_MOSI=d;
        c.interrupts=(pending&enable)?2:0;
        c.eval();
        c.peripheral_ACK=cl?c.clintWishbone_ACK:pl?c.plicWishbone_ACK:req;
        uint32_t r=0;
        if(cl) r=c.clintWishbone_DAT_MISO;
        else if(pl) r=c.plicWishbone_DAT_MISO;
        else if(req){
            if(a<64) r=rom[a/4];
            else if(a>=0x40000000 && a<0x40800000){
                auto &word=mem[(a-0x40000000)/4];
                r=word;
                if(c.peripheral_WE) for(int i=0;i<4;i++) if(c.peripheral_SEL&(1<<i)){
                    unsigned m=255u<<(8*i);
                    word=(word&~m)|(d&m);
                }
            } else if(a==0xf0000004){
                r=scratch;if(c.peripheral_WE)scratch=d;
            } else if(a>=0xf0001000 && a<0xf0001020){
                switch(a&31){
                case 0:
                    if(c.peripheral_WE){
                        std::cout.put(char(d)).flush();
                        log+=char(d);
                        if(log.size()>200)log.erase(0,100);
                        if(!sent && log.ends_with("# ")){
                            rx="cat /proc/meminfo; echo linux | cat >/tmp/t && read x </tmp/t && rm /tmp/t && echo PASS-$x\r";
                            sent=true; pending|=2;
                        }
                        if(log.ends_with("\nPASS-linux\r\n")) return 0;
                        if(log.find("Kernel panic")!=std::string::npos) return 3;
                    } else if(!rx.empty())r=rx[0];
                    break;
                case 8:r=rx.empty();break;
                case 12:r=rx.empty()?0:2;break;
                case 16:r=pending;if(c.peripheral_WE){
                    pending&=~d;
                    if((d&2)&&!rx.empty())rx.erase(0,1);
                    if(!rx.empty())pending|=2;
                }break;
                case 20:r=enable;if(c.peripheral_WE)enable=d;break;
                case 24:r=1;break;
                }
            } else if(a<0xf0000000 || a>=0xf0010000){
                std::cerr<<"unmapped access "<<std::hex<<a<<" cycle "<<std::dec<<t<<'\n';
                return 2;
            }
        }
        c.peripheral_DAT_MISO=r;
        c.eval();
        c.debugCd_external_clk=1;
        c.eval();
    }
    return 1;
}
