#include <unistd.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "manage.h"
#include "journal.h"
static sd_snapshot orig,card;
static int attempt,reads,fault;
static bool snap(sd_snapshot *s) {
    *s=card;
    reads++;
    if(fault==1 && reads==1) s->cid[0]++;
    if(fault==2 && reads==2) s->boot[3]++;
    if(fault==3 && reads==2) s->mbr[1]++;
    if(fault==4 && reads==3) return false;
    if(fault==5 && reads==3) s->cid[0]++;
    if(fault==6 && reads==3) s->mbr[511]++;
    if(fault==7 && reads==3) s->boot[1]++;
    return true;
}
static bool save(const sd_snapshot *s) { return !memcmp(s,&orig,sizeof orig) && fault!=8; }
static bool apply(const uint8_t *p) {
    attempt++;
    memcpy(card.mbr,p,512);
    return fault!=9;
}
static sd_backend ops={snap,save,apply};
static void le(uint8_t *p,uint32_t v) {for(int i=0;i<4;i++) p[i]=v>>(i*8);}

#define SH_STATUS 2
#define BACKUP_ROOT "."
static int mode,locks,inits,commands,identities;
typedef struct { uint32_t sectors; bool ccs; } sd_info_t;
static sd_info_t s_info;
#define SH_SD_WRBLK 4
static int writes,edge_count,stage;
static uint32_t last_lba;
#include "meta_test.inc"
static uint8_t pending[512];
static bool ops_session_begin(char *m,size_t n){(void)m;(void)n;assert(!locks++);return true;}
static void ops_session_end(void){assert(locks--==1);}
static void shell_reset_state(void){}
static bool shell_present(void *p){return p==NULL;}
static int shell_version(void){return 4;}
static bool shell_cmd(int cmd,int arg,uint32_t *st){
    if(cmd==SH_SD_WRBLK){
        assert(stage==3 && !arg);
        if(last_lba){
            assert(last_lba==96 && meta_mode==6);
            if(mode!=23)assert(repair(last_lba,pending));
        }else memcpy(card.mbr,pending,mode==10?490:512);
        stage=0;
        return true;
    }
    assert(cmd==SH_STATUS && arg==0);
    *st=(mode==1?2u:1u)<<24;
    return true;
}
static bool spi_cfg(int cs,int div){assert(cs==1 && div==255);return mode!=5;}
static bool sd_init(void *p){assert(!p); assert(!stage);inits++;s_info.ccs=true;s_info.sectors=card.sectors;return true;}
static bool sd_extent_identity(uint8_t *out){
    memcpy(out,card.cid,16);
    if(stage==1){ stage=2; if(mode==11)out[0]++; }
    if(++identities==4 && mode==2) out[3]++;
    return true;
}
static uint8_t wire[514];

static int sd_cmd(int cmd,uint32_t sector,int crc){
    last_lba=sector;
    if(cmd==24){
        assert(journal_pending() && journal_id() && !access("./sd-job.v1",F_OK));
        assert((!sector || (sector==96 && meta_mode==6)) && crc==255 && stage==4 && !writes++ && inits==1);
        stage=3;
        return 0;
    }
    assert(cmd==17 && crc==255);
    if(sector==1 || sector==card.sectors-1){
        memset(wire,0,512);
        if(mode==(sector==1?7:8)) memcpy(wire,"EFI PART",8);
    } else if(sector==96){assert(source_sector(sector,wire));} else {
        assert(sector==0 || sector==63);
        memcpy(wire,sector?card.boot:card.mbr,512);
    }
    if(++commands==3 && mode==3) wire[3]++;
    unsigned r=0;
    for(int i=0;i<512;i++) for(int b=7;b>=0;b--){
        r=r*2+((wire[i]>>b)&1);
        if(r>=65536) r^=0x11021;
    }
    for(int i=0;i<16;i++){ r*=2; if(r>=65536) r^=0x11021; }
    wire[512]=r>>8;wire[513]=r;
    if(mode==4) wire[513]^=1;
    return 0;
}
static int xfer(int v){assert(v==255);if(!last_lba && !writes && mode==20)return 4;return mode==6?255:254;}
static bool read_bytes(uint8_t *d,int n){
    assert(n==512 || n==2);memcpy(d,wire+(n==512?0:512),n);return true;
}
#include <unistd.h>
#include <fcntl.h>
static int failure;
static ssize_t fake_write(int fd,const void *d,size_t n){
    return write(fd,d,failure==1?27:n);
}
static int fake_sync(int fd){return failure==2?-1:fsync(fd);}
static int fake_rename(const char *a,const char *b){return failure==3?-1:rename(a,b);}
static ssize_t fake_read(int fd,void *d,size_t n){
    ssize_t count=read(fd,d,n);
    if(failure==4 && count>0) ((char *)d)[0]^=1;
    return count;
}
#define write fake_write
#define fsync fake_sync
#define rename fake_rename
#define read fake_read
#include "manage.inc"
#undef write
#undef read
#undef fsync
#undef rename

static bool shell_buf_write(int offset,const uint8_t *data,int n){
    assert(!offset && n==512 && !stage);
    memcpy(pending,data,512);stage=1;return true;
}
static bool shell_buf_read(int offset,uint8_t *data,int n){
    assert(!offset && n==512 && stage==2);stage=4;memcpy(data,pending,n);
    if(mode==21)data[3]++;
    return true;
}
static void sc_clear(void){assert(stage==4);}
static bool wait_not_busy(int ms){assert(ms==1000);return mode!=12;}
static void vTaskDelay(int t){assert(t==1);}

static bool card_read(uint32_t lba,uint8_t *data){
    if(lba<SD_LINUX_START)return source_sector(lba,data);
    const uint32_t last=SD_LINUX_START+SD_LINUX_LENGTH-1;
    assert(lba==(uint32_t)SD_LINUX_START+(edge_count/2)%width+(edge_count>=2*width?SD_LINUX_LENGTH-width:0));
    edge_count++;
    memset(data,0,512);
    if(mode==9 && lba==last) data[100]=1;
    if(mode==13 && lba==last) memcpy(data+3,"EXFAT   ",8);
    if(mode==14 && lba==(uint32_t)SD_LINUX_START+2) data[56]=83,data[57]=239;
    if(mode==15 && edge_count==2) data[55]=1;
    if(mode==17) memcpy(data,"LUKS\xba\xbe",6);
    if(mode==18) memcpy(data+82,"FAT32",5);
    if(mode==19) memcpy(data+3,"NTFS    ",8);
    return true;
}
bool card_partition_remount(const sd_info_t *i){
    assert(i==&s_info && writes<=1 && !stage);return mode!=16;
}
#include "writer.inc"
#include "exercise.inc"
static mbr_status run(mbr_action op,int scenario,bool accept){
    /* Isolate fault cases. Reboot transitions are tested in jobs_test. */
    unlink("./sd-job.v1");
    journal_boot(true);
    journal_start(47,op==MBR_CREATE?CREATE_LINUX:RESTORE_MBR);
    stage=writes=edge_count=inits=0;mode=scenario;
    struct sd_ticket approved={orig,scenario==9?REGION_DATA:REGION_BLANK,true,proof};
    mbr_status result=mbr_execute(op,op==MBR_RESTORE?NULL:&orig,orig.mbr,accept,&approved,true);
    journal_finish(result.result==SD_VERIFIED && result.mounted);
    assert(!locks && inits<=1 && writes<=1);
    return result;
}
int main(void){
    journal_boot(true);
    orig.sectors=125042688;
    orig.cid[0]=42;
    for(int i=0;i<446;i++) orig.mbr[i]=i*43;
    memcpy(orig.mbr+446,(uint8_t[]){128,1,1,0,12,254,255,255,63,0,0,0,213,234,255,0},16);
    uint8_t *b=orig.boot;
    orig.mbr[510]=b[510]=85; orig.mbr[511]=b[511]=170;
    b[12]=2;b[13]=64;b[14]=32;b[16]=2;b[28]=63;
    le(b+32,16771797);le(b+36,2048);b[44]=2;b[48]=1;
    assert(sd_plan(&orig).eligible);
    uint8_t p[512];
    for(int i=446;i<512;i++) {
        card=orig;card.mbr[i]^=1;
        assert(!sd_propose(&card,p));
    }
    card=orig;card.sectors--;assert(!sd_propose(&card,p));
    card=orig;card.cid[0]=0;assert(!sd_propose(&card,p));
    card=orig;card.mbr[450]=238;assert(!sd_plan(&card).valid);
    card=orig;card.mbr[466]=12;le(card.mbr+470,64);le(card.mbr+474,100);
    assert(!sd_plan(&card).valid);
    le(card.mbr+470,125042687);assert(!sd_plan(&card).valid);
    int fields[]={12,13,14,16,28,37,44,511};
    for(int i=0;i<8;i++) {card=orig;card.boot[fields[i]]=0;assert(!sd_propose(&card,p));}
    card=orig;le(card.boot+32,16771798);assert(!sd_propose(&card,p));
    puts("PASS geometry, 66 MBR mutations, CID, GPT, overlap, bounds and FAT32 rejection");
    for(fault=0;fault<=9;fault++){
        card=orig;reads=attempt=0;
        bool stop=(fault>=1 && fault<=3)||fault==8;
        assert(sd_create(&orig,&ops)==(stop?SD_NO_CHANGE:fault?SD_UNKNOWN:SD_VERIFIED));
        assert(attempt==!stop);
        if(!stop){
            for(int i=0;i<512;i++) if(i<478||i>=494) assert(card.mbr[i]==orig.mbr[i]);
            sd_layout l=sd_plan(&card);
            assert(l.installed && !l.eligible && l.free_sectors==74711040);
            assert(!sd_propose(&card,p));
        }
    }
    puts("PASS single-shot creation, preserved 496 bytes, stale preview, failed backup and uncertain outcomes");
    card=orig;sd_report report;
    for(mode=1;mode<=6;mode++){
        identities=commands=inits=0;
        sd_inspect(&report);
        assert(!locks && !report.saved && !report.lines[9][0] && inits==(mode!=1));
    }
    puts("PASS menu guard, changed CID/MBR, bad CRC, deselect failure, token timeout");
    mode=0;
    const char *tmp="mbr-2a000000000000000000000000000000.tmp";
    const char *bin="mbr-2a000000000000000000000000000000.bin";
    for(failure=1;failure<=4;failure++){
        sd_inspect(&report);
        assert(!report.saved && access(tmp,F_OK)<0 && access(bin,F_OK)<0);
    }
    failure=0;
    int fd=open(tmp,O_CREAT|O_EXCL|O_WRONLY,0600);
    assert(fd>=0 && write(fd,"torn",4)==4 && !close(fd));
    assert(preserve(&orig) && access(tmp,F_OK)<0 && !access(bin,F_OK));
    puts("PASS short write, fsync, rename, corrupt readback and interrupted temporary backup");
    sd_inspect(&report);
    assert(report.saved && !memcmp(report.sector,orig.mbr,512));
    for(int i=0;i<10;i++) puts(report.lines[i]);
    assert(sd_propose(&orig,card.mbr));
    sd_inspect(&report);
    assert(!report.saved && !strcmp(report.lines[6],"Original saved. Only Linux entry added."));
    card.mbr[2]++;
    sd_inspect(&report);assert(!report.saved && strstr(report.lines[6],"Check backup"));
    puts("PASS Inspect distinguishes verified Linux entry from unrelated changes");
    card=orig;
    sd_inspect(&report);assert(report.saved && !locks);
    exercise();
    damaged=true;
    assert(run(MBR_CREATE,0,false).stale && !writes);
    damaged=false;
    meta_mode=5;
    assert(run(MBR_CREATE,0,false).stale && !writes);
    meta_mode=0;
    puts("PASS stale root and FSInfo prevent creation before CMD24");
    for(int i=7;i<=19;i++){
        card=orig;
        mbr_status r=run(MBR_CREATE,i,false);
        if(i==10 || i==12){
            assert(r.result==SD_UNKNOWN && writes==1);
            assert(run(MBR_RESTORE,0,false).mounted && writes==1);
            assert(!memcmp(&card,&orig,sizeof card));
        } else if(i==16) assert(writes==1 && !r.mounted && r.result==SD_VERIFIED);
        else {
            assert(!writes && !memcmp(&card,&orig,sizeof card));
            if(i==7 || i==8) assert(r.scan==REGION_GPT);
            if(i==9) assert(edge_count==0);
            if(i==13 || i==14 || i>=17) assert(r.scan==REGION_SIGNATURE);
            if(i==15) assert(r.scan==REGION_IO);
        }
    }
    card=orig;
    assert(run(MBR_CREATE,9,true).mounted && sd_plan(&card).installed);
    assert(run(MBR_RESTORE,7,false).result==SD_NO_CHANGE && !writes);
    card.mbr[222]++;
    assert(run(MBR_RESTORE,0,false).result==SD_NO_CHANGE && !writes);
    card.mbr[222]--;
    card.cid[0]++;
    assert(run(MBR_RESTORE,0,false).result==SD_NO_CHANGE && !writes);
    card.cid[0]--;
    assert(run(MBR_RESTORE,0,false).mounted && !memcmp(&card,&orig,sizeof card));
    assert(run(MBR_RESTORE,0,false).result==SD_VERIFIED && !writes);
    assert(run(MBR_CREATE,0,false).mounted && edge_count==256);
    assert(run(MBR_RESTORE,4,false).result==SD_NO_CHANGE && !writes);
    assert(run(MBR_RESTORE,6,false).result==SD_NO_CHANGE && !writes);
    assert(run(MBR_RESTORE,21,false).result==SD_UNKNOWN && !writes);
    assert(run(MBR_RESTORE,20,false).mounted && writes==1);
    memset(card.mbr,0xaa,512);
    assert(mbr_execute(MBR_RESTORE,NULL,orig.mbr,false,NULL,false).result==SD_NO_CHANGE);
    assert(run(MBR_RESTORE,0,false).mounted);
    card.mbr[450]=238;
    assert(run(MBR_RESTORE,0,false).result==SD_NO_CHANGE && !writes);
    card=orig;
    assert(mbr_execute(MBR_CREATE,&orig,orig.mbr,false,NULL,false).result==SD_NO_CHANGE);
    assert(run(MBR_CREATE,0,false).mounted);
    puts("PASS ECC-only restore, invalid table, consent, foreign protective MBR, timeout, CRC, ER2 mismatch");
    archive *later=meta_build(&card,source_sector);
    assert(later && sd_plan(&card).installed);
    meta_free(later);
    card.mbr[SD_SLOT+12]=0x12;
    assert(run(MBR_RESTORE,0,false).mounted && writes==1);
    assert(run(MBR_CREATE,0,false).mounted);
    meta_free(proof);
    assert(!unlink(bin));
    puts("PASS post-create backup and torn slot with plausible length");
    assert(run(MBR_RESTORE,0,false).result==SD_NO_CHANGE && !writes);
    puts("PASS GPT, edge windows, signatures, nonzero consent, duplicate mismatch, final CID check");
    puts("PASS single CMD24 to LBA 0, busy timeout, torn write recovery, restore guards, remount status");
    puts("PASS backup create, refusal to overwrite and exact reuse");
}
