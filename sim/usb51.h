// Stand-in for physical USB transactions. Everything above BOT uses the trial code.
#include <cassert>
#include <cstring>
#include <cstdint>
#include <cstdio>
enum {USB_SPEED_FULL=1, X_IN=2,X_OUT=1,RC_OK=0};
static struct {int speed;} s={1};
static struct {bool used,reseat;int addr;} s_dev[]={{true,false,6}};
static uint8_t s_cur_addr=3;
static int pid51,remaining51,fail51,count51;
static uint32_t tag51,lba51;
static bool to51,ti51;
static uint32_t esp_random(){static unsigned seed=42;return ++seed;}
static int shell_creg_r8(int reg){assert(reg==11);return pid51;}
static int xact(int,bool,int,const uint8_t*,int,uint8_t*,int*,int);
#include "../controller/usb51/drive.inc"
static int xact(int kind,bool toggle,int ep,const uint8_t *cmd,int n,uint8_t *buf,int *len,int){
    assert(s_cur_addr==6);
    if(kind==X_OUT){
        assert(ep==2 && toggle==to51 && n==31 && !memcmp(cmd,"USBC",4));
        to51=!to51;tag51=le51(cmd+4);remaining51=le51(cmd+8);
        assert(!cmd[13] && cmd[12]==(remaining51?128:0));
        switch(cmd[15]){
            case 0x12:assert(remaining51==36);break;
            case 0:assert(!remaining51);break;
            case 3:assert(remaining51==18);break;
            case 0x25:assert(remaining51==8);break;
            case 0x28:assert(remaining51==512 && !cmd[22] && cmd[23]==1);
                lba51=be51(cmd+17);assert(lba51<131072);break;
            default:abort();
        }
        count51++;
    }else{
        assert(kind==X_IN && ep==1 && toggle==ti51);
        pid51=ti51?0x4b:0xc3;
        if(fail51==1){fail51=0;pid51^=0x88;return RC_OK;}
        ti51=!ti51;
        memset(buf,0,64);
        if(!remaining51){
            memcpy(buf,"USBS",4);put51(buf+4,tag51+(fail51==2));*len=13;
        }else{
            *len=remaining51>64?64:remaining51;
            if(*len==8){buf[1]=1;buf[2]=buf[3]=255;buf[6]=fail51==3?4:2;}
            if(*len==64){
                static FILE *fp=fopen("stick.img","rb");
                if(!fp || fseek(fp,lba51*512+512-remaining51,SEEK_SET) || fread(buf,1,64,fp)!=64)abort();
            }
            remaining51-=*len;
        }
    }
    return RC_OK;
}
static uint8_t desc51[]={9,2,32,0,1,1,0,128,50,9,4,0,0,2,8,6,80,0,7,5,129,2,64,0,0,7,5,2,2,64,0,0};
static void insert51(){
    drive_remove(-1);to51=ti51=false;
    if(!drive_config(0,desc51,sizeof(desc51)))abort();
}
