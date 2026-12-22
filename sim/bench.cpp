#include <algorithm>
#include "Vbench.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <cstdint>
#ifdef STREAM
#include "send.hpp"
#include "diagnose.hpp"
#endif
static uint32_t mem[0x800000/4];
static void load(const char *file, unsigned offset, unsigned limit){
    std::ifstream f(file, std::ios::binary|std::ios::ate);
    auto bytes=f.tellg();
    if(bytes<=0 || bytes>limit-offset || !f.seekg(0).read((char*)mem+offset,bytes))
        throw std::runtime_error(file);
}
static void preload(){
    load("../Image",0,0x780000);
    load("probe.dtb",0x780000,0x7c0000);
    load("../opensbi.bin.tangnano20k",0x7c0000,0x800000);
}
int main(int argc,char **argv){
#ifdef STREAM
    Sender sender;
    bool handoff=getenv("HANDOFF");
    if(handoff){
        std::ifstream input("preload.hex");
        unsigned index=0;
        for(std::string word;input>>word;){
            if(word[0]=='@')index=std::stoul(word.substr(1),nullptr,16);
            else if(index<0x200000)mem[index++]=std::stoul(word,nullptr,16);
            else throw std::runtime_error("preload overflow");
        }
        if(!index)throw std::runtime_error("empty preload");
        sender.begin=900000000;
    }
    Diagnostic test;
    const bool read_trace=getenv("READ_TRACE"),alias_fault=getenv("ALIAS");
    bool full=argc==2 && std::string(argv[1])=="full";
    unsigned scan=0; uint32_t fields[10]={};
    bool diag=argc==2 && std::string(argv[1])=="diag";
    bool reboot=argc==2 && std::string(argv[1])=="reboot";
    unsigned reset_at=0;
#else
    preload();
#endif
    if(const char *seed=getenv("SIM_SEED")){
        Verilated::randSeed(std::stoi(seed));
        Verilated::randReset(2);
        std::cerr<<"random seed "<<seed<<"\n";
    }
#ifdef STREAM
    if(const char *delay=getenv("HOLD_AT")){
        sender.begin=std::stoul(delay);
        std::cerr<<"hold at "<<sender.begin<<"\n";
    }
#endif
    Vbench c;
    c.drive=0; c.clk=0;
    bool warm=argc==2 && std::string(argv[1])=="warm";
    unsigned last_read=0,min_gap=~0u;
    unsigned start=32, resets=0, checked=0;
    unsigned rows[4]={}, reads=0,writes=0,refresh=0, due[2]={}, prompt=0;
    std::string log,rx;
    for(unsigned t=0;t<950000000;t++){
        if(Verilated::gotFinish())return 0;
        c.rst=t<start;
#ifdef STREAM
        if(full){
            c.hold=c.wr=0; c.req=1; c.we=t==64; c.wd=0xa4;
            c.ca=c.we?0xc81:scan?0xc00+scan-1:0xc82;
        }else if(diag)test.drive(c,t); else sender.drive(c,t);
        unsigned q=sender.released && t>sender.released+1000000?t-sender.released-1000000:0;
        if(read_trace && q && q<=64+13*256){
            unsigned k=q-65;
            c.we=0;c.req=1;
            if(q<=64)c.ca=0xcc0+q-1;
            else if(k%256==0)c.ca=0xca0+k/256;
            else if(k%256>=250)c.ca=0xc90+k%256-250;
            else c.req=0;
        }
        if(reboot && prompt){
            c.req=1;c.ca=(reset_at && t>=reset_at+250)?0xb0b:0xb04;c.we=0;
        }
#endif
        if(t==start && resets){
            // Keep all on-chip state. Poison off-chip RAM then replace the images.
            std::fill_n(mem,0x800000/4,0x5a5a5a5au);
            preload();
            log.clear(); rx.clear(); prompt=0;
            std::cerr<<"warm restart "<<resets<<" released at "<<t<<"\n";
        }
        // At the modeled delay only k+2.5 is guaranteed. Establish data
        // before that edge, remove it before the next rising capture.
        bool expected=c.drive;
        if(expected)c.eval();
        c.clk=0;
        c.rxv=!rx.empty();c.rx=rx.empty()?0:rx.front();
        c.eval();
#ifdef STREAM
        if(read_trace && q>1 && q<=65+13*256 && c.ack)
            std::cerr<<"trace "<<q-1<<" "<<unsigned(c.rd)<<"\n";
        if(full){
            if(t>70 && c.ack && !scan && c.rd==4)scan=1;
            else if(scan){
                if(!c.ack)return 13;
                if(scan>=2)fields[(scan-2)/4]|=unsigned(c.rd)<<(8*((scan-2)%4));
                if(++scan==42){
                    std::cerr<<"RAM cycles "<<t<<" reads "<<reads<<" writes "<<writes<<" fields ";
                    for(auto x:fields)std::cerr<<std::hex<<x<<" ";
                    std::cerr<<"\n";
                    if(fields[8]!=0x4d39 || fields[9]!=0x5241)return 14;
                    if(alias_fault)return fields[0]==1 && !fields[2] && fields[3]==0x4000 && fields[7]==0x4040?0:15;
                    return fields[0]==0 && fields[6]==0xcde0 && fields[7]==0xcde2?0:16;
                }
            }
        }else if(diag){
            if(test.sample(c,t,reads))return 0;
        }else sender.sample(c,t);
        if(reboot && prompt && t>prompt+sender.begin+2){
            if(!c.ack || c.rd!=((reset_at && t>=reset_at+251)?1:(sender.bytes&255)) || c.status!=1)return 7;
            if(c.guest_reboot && !reset_at){
                reset_at=t;
                std::cerr<<"Guest reboot during length reads, cycle "<<t<<"\n";
            }
            if(reset_at && t>reset_at){
                if(bool(c.guest_active_reset)!=(t<=reset_at+8))return 8;
                if(t==reset_at+256){
                    std::cerr<<"PASS: eight guest reset edges and continuous responses including reload register\n";
                    if(!c.reboot_pending)return 10;
                    sender.start(t); sender.round=2;
                    reboot=false; log.clear(); rx.clear(); prompt=0;
                }
            }
            if(t>prompt+sender.begin+100000000)return 9;
        }
#endif
        if(c.rxr && c.rxv)rx.erase(0,1);
        if(c.txv && !c.rst){
            std::cout.put(char(c.tx)).flush();
            if(!prompt && log.empty() && c.tx=='!')return 2;
            log+=char(c.tx);
#ifdef STREAM
            if(handoff && log.ends_with("SBI specifi")){
                std::cerr<<"past initmem at "<<t<<" cycles\n";
                Verilated::runFlushCallbacks();
                return 0;
            }
#endif
            if(log.size()>200)log.erase(0,100);
            if(log.find("Kernel panic")!=std::string::npos)return 3;
            if(!prompt && log.ends_with("/ # ")){
#ifdef STREAM
                if(c.reboot_pending || !sender.committed) return 6;
                prompt=t-sender.begin;
#else
                prompt=t-start;
#endif
                std::cerr<<"prompt_cycles="<<prompt<<" reads="<<reads<<" writes="<<writes<<" min_read_write_gap="<<min_gap<<" checked="<<checked<<" refresh="<<refresh<<"\n";
                rx="echo boot-ok-$$\r";
#ifdef STREAM
                if(reboot)rx="reboot -f\r";
#endif
            }
            if((!warm || resets==2) && prompt && log.find("\nboot-ok-")!=std::string::npos && log.ends_with("\r\n")){
#ifdef STREAM
                if(sender.round==0 && std::string(argv[1])=="twice"){
                    sender.start(t); log.clear(); rx.clear(); prompt=0;
                } else
#endif
                return 0;
            }
        }
        c.drive=0;
        c.clk=1;c.eval();
#ifdef STREAM
        if(c.fpga_drive && last_read && t-last_read<4)
            throw std::runtime_error("early DQ output enable");
#endif
        // SDR, 4 banks, 2048 rows, 256 columns, CL=2, BL=1.
        unsigned i=rows[c.bank]*1024+c.bank*256+(c.addr&255);
#ifdef STREAM
        if(full && alias_fault)i&=0xfffff;
        if(diag && c.run && c.cmd==5)test.read(i);
#endif
        if(!c.rst && (c.rdr!=c.sample_valid || c.rdr!=expected ||
                      (c.rdr && c.sampled!=c.din))){
            std::cerr<<"read mismatch cycle "<<t<<" native="<<int(c.rdr)
                     <<" phy="<<int(c.sample_valid)<<" driven="<<int(expected)<<"\n";
            return 5;
        }
        checked+=c.rdr && !c.rst;
        if(warm && !c.rst && t-start>12000000 && ((resets==0 && c.cmd==4) ||
                                                    (resets==1 && c.cmd==5))){
            std::cerr<<"reset following command "<<int(c.cmd)<<" cycle "<<t<<"\n";
            start=t+9; resets++;
        }
        c.drive=due[t%2]!=0;
        if(c.drive)c.din=mem[due[t%2]-1];
#ifdef STREAM
        if(diag && test.round && c.run && c.drive && !test.injected && reads-test.base>20000){
            c.din^=1u<<17;test.injected=true;
        }
#endif
        due[t%2]=0;
        switch(c.cmd){
            case 1:refresh++;break;
            case 3:rows[c.bank]=c.addr;break;
            case 4:
                if(last_read){
                    min_gap=std::min(min_gap,t-last_read);
                    if(min_gap<4)throw std::runtime_error("READ to WRITE spacing");
                }
                writes++;
                for(int j=0;j<4;j++)if(!(c.mask&(1<<j))){
                    uint32_t mask=255u<<(8*j);
                    mem[i]=(mem[i]&~mask)|(c.dout&mask);
                }
                break;
            case 5:last_read=t;reads++;due[t%2]=i+1;break;
        }
#ifndef STREAM
        if(t==1000000 && log.empty()){std::cerr<<"no output reads="<<reads<<" writes="<<writes<<"\n";return 4;}
#endif
    }
    return 1;
}
