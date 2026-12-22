#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sd.h"
#include "sdplan.h"

typedef int esp_err_t, httpd_req_t;
enum {SH_STATUS, SH_SPI_CFG};
static sd_snapshot card;
static uint8_t boot[4][512];
static int reads, ids, selects, mode, gpt;
static bool locked, detailed;
enum { OK, BUSY, JOURNAL, LIVE, GAME, INIT, SDSC, SWAP, FAIL, UNSTABLE, CHANGED, IDENTITY, LAST, RELEASE };
static void put(uint8_t *p,uint32_t v){for(int i=0;i<4;i++)p[i]=v>>(8*i);}
static void part(int i,uint32_t start,uint32_t size,int type){
    uint8_t *e=card.mbr+446+16*i,*b=boot[i];
    e[4]=type;put(e+8,start);put(e+12,size);
    memset(b,0,512);
    b[510]=85;b[511]=170;b[12]=2;b[13]=64;b[14]=32;b[16]=2;
    put(b+28,start);put(b+32,size);put(b+36,(size/64+129)/128);b[44]=2;
}
static void reset(uint32_t sectors){
    card=(sd_snapshot){.sectors=sectors,.cid={1}};
    card.mbr[510]=85;card.mbr[511]=170;
    part(0,63,16771797,12);
    mode=gpt=0;
}
bool journal_pending(void){return mode==JOURNAL;}
bool lease_active(void){return mode==LIVE;}
bool ops_session_begin(char *msg,size_t n){
    assert(!locked);
    if(mode==BUSY){snprintf(msg,n,"busy");return false;}
    return locked=true;
}
void ops_session_end(void){assert(locked);locked=false;}
void shell_reset_state(void){assert(locked);}
bool shell_present(void *p){return true;}
bool shell_cmd(int op,int arg,uint32_t *v){
    assert(locked);
    if(op==SH_STATUS){*v=mode==GAME?0:1<<24;return true;}
    assert(op==SH_SPI_CFG && arg==65281);selects++;return mode!=RELEASE;
}
bool sd_init(sd_info_t *s){
    assert(locked);*s=(sd_info_t){.ccs=mode!=SDSC,.sectors=card.sectors};return mode!=INIT;
}
bool sd_extent_identity(uint8_t cid[16]){
    assert(locked);if(mode==IDENTITY)return false;memcpy(cid,card.cid,16);if(++ids==2 && mode==SWAP)cid[0]++;return true;
}
const char *sd_identity_error(uint8_t cid[16]){
    detailed=true;
    if(mode==IDENTITY)return "SD identity failed";
    return sd_extent_identity(cid)?NULL:"SD identity failed";
}
bool sd_native_read(uint32_t lba,uint8_t *b){
    assert(locked && lba<card.sectors);reads++;
    if(mode==LAST && lba==card.sectors-1)return false;
    if(!lba){
        memcpy(b,card.mbr,512);
        if((mode==UNSTABLE && reads==2)||(mode==CHANGED && reads>2))b[0]++;
    }else if(lba==1 || lba==card.sectors-1){
        memset(b,0,512);if(gpt==(lba==1?1:2))memcpy(b,"EFI PART",8);
    }else{
        sd_layout a=sd_plan(&card);
        for(int i=0;i<4;i++)if(a.start[i]==lba){memcpy(b,boot[i],512);return mode!=FAIL;}
        abort();
    }
    return true;
}
static char json[768];
void httpd_resp_set_hdr(void *req,const char *key,const char *value){assert(!strcmp(value,"no-store"));}
int send_result(void *req,bool ok,const char *msg,int id){assert(!locked && !ok);
    if(!detailed)return -1; /* legacy profiles */
    if(mode==IDENTITY){
        assert(strstr(msg,"identity"));
        if(card.sectors==30468750)assert(strstr(msg,"15.6 GB") && strstr(msg,"Too small"));
    }
    if(mode==LAST)assert(strstr(msg,"64.0 GB") && strstr(msg,"last SD sector"));
    if(mode==SWAP)assert(strstr(msg,"identity changed"));
    if(mode==UNSTABLE)assert(strstr(msg,"partition table"));
    return -1;}
int send_json(void *req,const char *body){assert(!locked && strlen(body)<sizeof json);strcpy(json,body);return 0;}
#include "inspect.inc"

static void expect(int result){
    reads=ids=selects=0;
    int status=h_linux_layout(NULL);
    assert(!locked && selects==(mode==OK || mode>=INIT));
    if(result<0){assert(status==-1);return;}
    assert(!status && ids==2);
    char key[64];snprintf(key,sizeof key,"\"start\":%d,",result);
    assert(strstr(json,key));
}
static void oracle(void){
    sd_snapshot s=card;
    locked=true;
    linux_layout p=layout_find(&s,false,layout_sector);
    locked=false;
    assert(!memcmp(s.mbr,card.mbr,512));
    sd_layout a=sd_plan(&card);
    assert(a.valid);
    uint32_t want=0,largest=0;
    for(uint64_t k=0;k<card.sectors;k+=8192){
        if(k<(uint64_t)a.start[0]+a.length[0])continue;
        uint64_t stop=card.sectors;
        for(int i=0;i<4;i++){
            if(k>=a.start[i]+(uint64_t)a.length[i])continue;
            if(k>=a.start[i]){stop=k;break;}
            if(a.start[i]<stop)stop=a.start[i];
        }
        if(stop-k>largest)largest=stop-k;
        if(!want && stop-k>=SD_LINUX_LENGTH)want=k;
    }
    assert(want==p.start && largest==p.largest);
}
int main(void){
    reset(125042688);
    memcpy(card.mbr+446,(uint8_t[]){128,1,1,0,12,254,255,255},8);
    expect(16777216);assert(reads==10);puts(json);
    for(mode=BUSY;mode<=RELEASE;mode++)expect(mode==FAIL?0:-1);
    mode=IDENTITY;card.sectors=30468750;expect(-1);card.sectors=125042688;
    mode=OK;gpt=1;expect(0);gpt=2;expect(0);
    reset(125042688);part(2,16777216,33554432,131);expect(0);puts(json);
    reset(125042688);part(1,16000000,9000000,12);expect(0);
    reset(125042688);part(1,17000000,9000000,5);expect(0);
    reset(125042688);part(1,17000000,9000000,11);expect(26001408);
    put(boot[1]+32,9000001);expect(0);
    reset(50331648);expect(16777216);card.sectors--;expect(0);
    reset(80000000);part(1,45000000,10000000,12);expect(0);puts(json);
    reset(UINT32_MAX);part(3,UINT32_MAX-10000000,10000000,12);oracle();
    part(3,UINT32_MAX-10000000,10000001,12);expect(0);
    srand(65);
    for(int i=0;i<1000;i++){
        reset(100000000+rand()%150000000);
        part(3,17000000+rand()%40000000,5000000+rand()%9000000,12);
        part(1,72000000+rand()%10000000,5000000+rand()%9000000,11);
        oracle();
    }
    fprintf(stderr,"Layout and inspection checks passed, including 1000 shuffled layouts\n");
}
