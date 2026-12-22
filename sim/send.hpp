// Drive the same byte and core register interface as tl_shell. Use full
// sectors and the earliest possible release after the last handshake.
struct Sender {
    std::string file;
    unsigned begin=64, pos=0, round=0, released=0, bytes=0, stalled=0;
    bool sent=false, committed=false;
    Sender(){
        std::ifstream f("linux.tlx",std::ios::binary);
        file.assign(std::istreambuf_iterator<char>(f),{});
        bytes=file.size();
        if(!bytes) throw std::runtime_error("empty bundle");
        file.resize((bytes+511)&~511u,0x77);
    }
    void start(unsigned t){
        begin=t+8;pos=0;released=0;committed=false;stalled=0;round++;
    }
    void drive(Vbench &c, unsigned t){
        c.wr=c.req=c.we=0;
        if(t<begin){c.hold=0;return;}
        unsigned n=t-begin;
        c.hold=!released;
        if(n>=16 && n<48 && n%4==0){
            unsigned i=(n-16)/4;
            c.ca=0xb04+(i%4);c.req=1;c.we=i<4;c.wd=bytes>>(8*(i%4));
        }
        if(n>=64 && pos<file.size()){
            c.wr=1;c.offset=pos;c.byte_in=file[pos];
        }
    }
    void sample(Vbench &c,unsigned t){
        if(c.ack && !c.we && t>=begin+33 && t<begin+48){
            unsigned lane=(t-begin-33)/4;
            if(c.rd!=uint8_t(bytes>>(8*lane)))throw std::runtime_error("length readback");
        }
        if(c.status==2 && t>begin+10){
            std::cerr<<"rejected pos="<<pos<<" t="<<t<<"\n";
            throw std::runtime_error("bundle rejected");
        }
        if(c.wr){
            if(!c.ready){stalled++;return;}
            pos++;
            if(round==1 && pos==bytes/2){
                std::cerr<<"abort second stream at "<<pos<<" bytes\n";
                start(t);return;
            }
            if(pos==file.size())released=t+1;
        }
        if(released && !committed){
            if(t>released+48000)throw std::runtime_error("status deadline");
            if(c.status==1){
                committed=true;
                std::cerr<<"load "<<round<<" bytes="<<bytes<<" cycles="<<released-begin
                         <<" status_delay="<<t-released<<" stalls="<<stalled<<"\n";
            }
        }
    }
};
