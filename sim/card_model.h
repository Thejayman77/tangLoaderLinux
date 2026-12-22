#include "Vcard.h"
#include <cstring>
// Preinitialized SPI card. Legacy fixture or native 16 GiB partition at the 8 GiB boundary.
struct Card {
    Vcard p;
    unsigned begin=0, step=0, requests=0, bits=0, start=0, clocks=0;
    uint64_t cmd=0;
    unsigned char reply[517];
    bool native=std::getenv("TL_NATIVE")!=nullptr;
    std::ifstream disk;
    unsigned delay=0;
    bool inject=std::getenv("FAULT");
    Card(){
        p.write_seal=0;p.base=native?16777216u:1234u;
        p.sectors=native?33554432u:2048u;
        disk.open(native?"../native/simulation.ext2":"../kernel/result/test.ext2",std::ios::binary|std::ios::ate);
        if(!disk || disk.tellg()!=std::streamoff(p.sectors)*512)
            throw std::runtime_error("fixture");
        p.shell_idle=p.shell_cs_n=p.shell_mosi=p.high_capacity=p.cid_verified=p.miso=1;
        p.shell_sck=0;p.cid[0]=123;
    }
    void tick(unsigned t, bool req, Vcpu &c, uint32_t a){
        p.reset=t<32;p.hold=t<40;p.configure=t==35;p.committed=t>=40;
        p.cyc=p.stb=req;p.addr=(a>>2)&255;p.sel=c.peripheral_SEL;
        p.we=c.peripheral_WE;p.wdata=c.peripheral_DAT_MOSI;
        p.clk=0;p.eval();
        if(req){
            c.peripheral_ACK=p.ack;
            c.peripheral_DAT_MISO=p.rdata;
        }
        bool old=p.sck;
        p.clk=1;p.eval();
        if(p.cs_n){bits=0;p.miso=1;return;}
        if(!old && p.sck){
            if(!bits)start=t;
            if(bits<48)cmd=(cmd<<1)|p.mosi;
            else if(!p.mosi)throw std::runtime_error("host payload");
            if(++bits==48){
                unsigned lba=uint32_t(cmd>>8);
                if(((cmd>>40)&255)!=0x51 || lba<p.base || lba-p.base>=p.sectors)
                    throw std::runtime_error("unexpected command");
                ++requests;
                delay=std::getenv("SLOW") && requests==1 ? 600000 : 0;
                reply[0]=255;reply[1]=0;reply[2]=0xfe;
                if(!disk.seekg(std::streamoff(lba-p.base)*512).read((char*)reply+3,512))
                    throw std::runtime_error("short sector");
                // Distinct physical address per sector even where the sparse fixture is blank.
                if(std::getenv("TL_TAGGED"))
                    for(int i=0;i<4;i++)reply[3+i]=uint8_t(lba>>(8*i));
                uint16_t crc=0;
                for(int i=3;i<515;i++){
                    crc^=uint16_t(reply[i])<<8;
                    for(int b=0;b<8;b++)crc=(crc<<1)^((crc&32768)?0x1021:0);
                }
                reply[515]=crc>>8;reply[516]=crc^(inject || (std::getenv("RETRY") && requests==1));
            }
            if(bits==48+delay+517*8)clocks+=t-start+8;
        }
        if(old && !p.sck && bits>=48 && bits<48+delay+517*8){
            unsigned i=bits-48;
            if(i>=16 && i<16+delay)p.miso=1;
            else p.miso=(reply[(i>=16?i-delay:i)/8]>>(7-bits%8))&1;
        }
    }
};
