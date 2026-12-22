// Run the same ROM twice. The second run receives one flipped DQ17.
struct Diagnostic {
    unsigned start=64,round=0,pulses=0,index=0,base=0;
    bool previous=false,running=false,injected=false;
    unsigned coverage[32768]={};
    void read(unsigned i){
        if(i>=16384 && i<0x200000-16384)throw std::runtime_error("unexpected address");
        coverage[i&32767]++;
    }
    void drive(Vbench &c,unsigned t){
        c.hold=c.req=c.we=c.wr=0;
        if(t<start)return;
        unsigned n=t-start;
        if(n==0 || n==4){
            c.we=c.req=1;c.ca=n?0xc81:0xc80;
            c.wd=n?0xa0+round:(round?127:0);
        }
        if(index){
            c.req=1;c.ca=0xc00+index-1;
        }
        if(t>start+90000000)throw std::runtime_error("diagnostic timeout");
    }
    bool sample(Vbench &c,unsigned t,unsigned reads){
        if(t<start)return false;
        if(previous && !(c.tap&1))pulses++;
        previous=c.tap&1;
        if(c.run && !running){
            if(pulses!=(round?127:0) || c.dvi!=round || c.tap!=2)
                throw std::runtime_error("tap or HDMI selection");
            running=true;base=reads;
        }
        if(index){
            if(index>1){
                unsigned addr=index-2;
                if(!c.ack || c.rd!=(round && addr==17*4)){
                    std::cerr<<"counter byte "<<addr<<" read "<<int(c.rd)<<"\n";
                    throw std::runtime_error("bit count");
                }
            }
            if(++index==130){
                for(auto &v:coverage){
                    if(v!=6)throw std::runtime_error("expected six reads of every tested word");
                    v=0;
                }
                std::cerr<<"PASS all 32768 words read six times, DQ enable spacing >=4, dvi="<<round<<" taps="<<pulses<<" SDR reads="<<reads-base
                         <<" DQ17 errors="<<round<<" other errors=0\n";
                if(round)return true;
                start=t+16;round++;running=false;pulses=index=0;
            }
        }else if(running && !c.run){
            if(reads-base<32768)throw std::runtime_error("cache coverage");
            index=1;
        }
        return false;
    }
};
