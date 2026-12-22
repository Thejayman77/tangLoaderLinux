// Exercise the actual ROM, guest bus, stream and CRC at the shell boundary.
#include "Vbench.h"
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
int main(int argc,char** argv){
    if(argc!=3)return 90;
    std::string name=argv[1];
    std::ifstream f(name,std::ios::binary);
    if(!f)return 91;
    std::string data(std::istreambuf_iterator<char>(f),{});
    unsigned length=data.size(),pos=0,end=0;
    if(name=="oversize")length=0x800001;
    data.resize((data.size()+511)&~511u,0xc3);
    if(name=="truncated")data.resize(80);
    Vbench c;
    unsigned served=0;
    for(unsigned t=0;t<1300000;t++){
        c.rst=t<16;
        c.clk=0;
        c.hold=t>=32 && !end;
        c.req=c.we=0;
        if(t>=48 && t<80 && t%4==0){
            unsigned i=(t-48)/4;
            c.req=1;c.we=i<4;c.ca=0xb04+i%4;c.wd=length>>(8*(i%4));
        }
        c.wr=t>=100 && pos<data.size();
        c.offset=pos+(name=="gap" && pos==25);
        c.byte_in=c.wr?data[pos]:0;
        c.eval();
        if(t>=65 && t<80 && t%4==1){
            if(!c.ack || c.rd!=uint8_t(length>>(8*((t-65)/4))))return 92;
        }
        if(c.wr && c.ready)pos++;
        if(t>=100 && pos==data.size() && !end)end=t+1;
        if(end && t>end && c.status){
            if(c.status!=std::stoi(argv[2]))return 93;
            if(c.status==2){
                c.req=1;c.we=0;c.ca=0xb20+served;
                c.eval();c.clk=1;c.eval();
                if(!c.ack || (served==0 && !c.rd))return 94;
                if(c.rd && ++served<32)continue;
                if(c.rd)return 95;
            }
            std::cout<<"PASS "<<name<<" length="<<length<<" sent="<<pos
                     <<" status="<<int(c.status)<<" cycle="<<t<<"\n";
            return 0;
        }
        c.clk=1;c.eval();
    }
    return 96;
}
