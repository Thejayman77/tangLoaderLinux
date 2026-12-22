#include "Vcard.h"
#include <cstring>
#include <array>
struct Card {
    Vcard p;
    unsigned step=0, bits=0, writes=0, checks=0, index=0, stage=0, since=0;
    uint64_t cmd=0;
    std::array<unsigned char,1048576> image{};
    unsigned char reply[520], payload[517], op=0;
    bool save=false,cancel=false;
    Card(){
        p.write_seal=1;p.base=16777216;p.sectors=2048;
        std::ifstream f("../kernel/result/test.ext2",std::ios::binary);
        if(!f.read((char*)image.data(),image.size()))throw std::runtime_error("fixture");
        p.shell_idle=p.shell_cs_n=p.shell_mosi=p.high_capacity=p.cid_verified=p.miso=1;
        p.shell_sck=0;p.cid[0]=123;
    }
    static uint16_t crc(const unsigned char *d){
        uint16_t c=0;
        for(int i=0;i<512;i++){
            c^=uint16_t(d[i])<<8;
            for(int b=0;b<8;b++)c=(c<<1)^((c&32768)?0x1021:0);
        }
        return c;
    }
    void snapshot(const char *path){
        std::ofstream f(path,std::ios::binary);
        if(!f.write((char*)image.data(),image.size()))throw std::runtime_error("snapshot");
    }
    void tick(unsigned t, bool req, Vcpu &c, uint32_t a){
        p.reset=t<32;p.hold=t<40;p.configure=t==35;p.committed=t>=40;
        p.save=save;p.cancel=cancel;p.guest_reset_request=0;save=cancel=false;
        p.cyc=p.stb=req;p.addr=(a>>2)&255;p.sel=c.peripheral_SEL;
        p.we=c.peripheral_WE;p.wdata=c.peripheral_DAT_MOSI;
        p.clk=0;p.eval();
        if(req){
            c.peripheral_ACK=p.ack;c.peripheral_DAT_MISO=p.rdata;
            if(p.addr==7 || (p.we && (p.addr==8 || p.addr==9)))
                std::cerr<<t<<" control "<<int(p.addr)<<" value "<<std::hex<<(p.we?p.wdata:p.rdata)<<std::dec<<" writes "<<writes<<" checks "<<checks<<"\n";
        }
        bool old=p.sck;
        p.clk=1;p.eval();
        if(p.cs_n){bits=0;p.miso=1;return;}
        if(!old && p.sck){
            if(bits<48)cmd=(cmd<<1)|p.mosi;
            else if(op==0x58 && bits>=64 && bits<48+517*8){
                auto &v=payload[(bits-48)/8];
                v=(v<<1)|p.mosi;
            }else if(!p.mosi)throw std::runtime_error("unexpected MOSI");
            if(++bits==48){
                unsigned lba=uint32_t(cmd>>8);
                op=cmd>>40;
                memset(reply,255,sizeof reply);memset(payload,0,sizeof payload);
                reply[0]=0;
                if(op==0x4d){
                    if(lba || writes!=checks+1)throw std::runtime_error("CMD13 order");
                    checks++;reply[1]=0;
                }else{
                    if((op!=0x51 && op!=0x58) || lba<p.base || lba-p.base>=p.sectors || writes!=checks)
                        throw std::runtime_error("unexpected command or sector");
                    index=(lba-p.base)*512;
                    if(op==0x51){
                        reply[2]=0xfe;
                        memcpy(reply+3,image.data()+index,512);
                        auto sum=crc(reply+3);
                        reply[515]=sum>>8;reply[516]=sum;
                    }
                }
            }
            if(op==0x58 && bits==48+517*8){
                if(payload[2]!=0xfe || crc(payload+3)!=(payload[515]*256+payload[516]))
                    throw std::runtime_error("bad write token/CRC");
                memcpy(image.data()+index,payload+3,512);writes++;
                reply[517]=5;reply[518]=0;
            }
        }
        if(old && !p.sck && bits>=48 && bits<48+520*8)
            p.miso=(reply[(bits-48)/8]>>(7-bits%8))&1;
    }
};
