#include "Vnet.h"
#include <algorithm>
#include <vector>
#include <cassert>
struct Echo {
    Vnet n;
    void tick(){n.clk=0;n.eval();n.clk=1;n.eval();}
    int read(int a){
        n.req=1;n.ca=a;tick();n.req=0;
        if(!n.hit)throw std::runtime_error("no packet register");
        return n.rd;
    }
    void reply(){
        int size=read(0x7800)+256*read(0x7801);
        if(size<28 || size>1500)throw std::runtime_error("TX length");
        std::vector<unsigned char> b(size);
        for(int i=0;i<size;++i)b[i]=read(0x7000+i);
        n.req=n.cwe=n.wd=1;n.ca=0x7802;tick();n.req=n.cwe=0;
        bool dns=(size==32 || size==72) && b[16]==10 && b[17]==77 && b[18]==46 && b[19]==1 &&
                 !memcmp(b.data()+28,"TL4",3);
        if(b[9]!=17 || b[12]!=10 || b[15]!=2 || (!dns && b[16]!=192) || b[19]!=1)
            throw std::runtime_error("unexpected IP");
        // Interchanging addresses and UDP ports preserves both checksums.
        for(int i=0;i<4;++i)std::swap(b[12+i],b[16+i]);
        for(int i=0;i<2;++i)std::swap(b[20+i],b[22+i]);
        if(dns){
            b[26]=b[27]=0;
            if(size==72){
                memcpy(b.data()+28,"OK47",4);
                b[32]=192;b[33]=0;b[34]=2;b[35]=53;
                b[36]=0x6b; // synthetic clock and entropy only inside simulation
                for(int n=40;n<72;n++)b[n]=n;
            }else {b[28]=192;b[29]=0;b[30]=2;b[31]=53;}
        }
        n.stream=1;
        for(int i=0;i<size;++i){n.stream_addr=0x700000+i;n.data=b[i];tick();}
        n.stream_addr=0x700800+size;tick();n.stream=0;
        std::cerr<<"echo "<<size<<" bytes\n";
    }
    bool bus(unsigned t,bool req,Vcpu &c,uint32_t a){
        if(!req && t>42)return false;
        n.reset=t<32;n.normal=t>=40;
        n.cyc=n.stb=req;n.addr=(a>>2)&255;n.sel=c.peripheral_SEL;
        n.we=c.peripheral_WE;n.wdata=c.peripheral_DAT_MOSI;n.clk=0;n.eval();
        if(!req){tick();return false;}
        if(n.disk_cyc){if((a&0x3e0)==0x100)throw std::runtime_error("disk alias");return false;}
        if(!n.ack || (a&0x3e0)!=0x100)throw std::runtime_error("network alias");
        c.peripheral_ACK=n.ack;c.peripheral_DAT_MISO=n.rdata;
        tick();n.cyc=n.stb=0;
        if(n.we && n.addr==66)reply();
        return true;
    }
};
