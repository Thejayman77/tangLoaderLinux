static int64_t now;
static int64_t esp_timer_get_time(void){return now;}
#define TL_MBR_WRITE 1
#include "tools26.inc"
static uint8_t saved[3000000];
static archive *proof;
static size_t used;
static bool source(void *ctx,uint8_t *p,size_t n){
    size_t *pos=ctx;
    if(*pos+n>used)return false;
    memcpy(p,saved+*pos,n);
    *pos+=n;
    return true;
}
static bool sink(void *ctx,const void *p,size_t n){
    assert(!locks && !ctx && n+used<=sizeof saved);
    memcpy(saved+used,p,n);used+=n;return true;
}
static void exercise(void){
    card=orig;mode=0;stage=0;
    for(meta_mode=1;meta_mode<=4;meta_mode++)assert(!meta_build(&orig,source_sector));
    meta_mode=0;
    assert(tool_backup(sink,NULL));
    assert(used==32+548*(1+32+4096+128) && used==saved_size);
    assert(!memcmp(saved,"TLMD0001",8));
    FILE *f=fopen("sample.tlmd","wb");assert(f && fwrite(saved,1,used,f)==used && !fclose(f));
    size_t pos=0;
    proof=meta_import(source,&pos,used);
    assert(proof && tool_matches(proof));
    pos=0;saved[40]^=1;
    archive *bad=meta_import(source,&pos,used);
    assert(bad && !tool_matches(bad));saved[40]^=1;
    sd_snapshot other=orig;other.cid[2]++;
    assert(!meta_restore(proof,&other,source_sector,repair) && !meta_writes);
    damaged=true;
    assert(!meta_restore(proof,&orig,source_sector,repair) && !meta_writes);
    damaged=false;meta_mode=5;
    assert(!meta_restore(proof,&orig,source_sector,repair) && !meta_writes);
    meta_mode=6;
    assert(meta_restore(proof,&orig,source_sector,repair) && meta_writes==1 && !meta_mode);
    puts("PASS metadata archive, fragmented root, loop, free link, FAT mismatch, read failure, CID-bound replay");
    unsigned next=0;
    assert(tool_scan(0,&next));
    assert(tool_verified(proof));
    assert(tool_scan(128,&next));
    width=2048;edge_count=0;
    for(int i=0;i<32;i++){
        assert(!tool_scan(i*128,&next));
        assert(next==(unsigned)(i+1)*128 && !locks);
    }
    assert(edge_count==8192 && !tool_nonzero());
    assert(!tool_scan(3968,&next) && next==4096 && edge_count==8192);
    assert(edges[0].zero==2048 && edges[1].zero==2048);
    uint8_t sample[512];
    memset(sample,255,512);observe_sector(0,101,sample);
    sample[1]=0x42;observe_sector(2048,303,sample);
    char json[1024];edge_report(json,sizeof json);
    assert(edges[0].ff==1 && edges[1].other==1 && strstr(json,"ff42") && strstr(json,"303"));
    puts("PASS edge counts, preview, independent windows and replay of lost final scan reply");
    now=600000001;
    assert(strstr(tool_apply(false,false,orig.mbr,proof),"required"));
    now=0;tool_clear();width=64;
    assert(strstr(tool_repair(bad),"refused"));
    meta_free(bad);
    writes=0;
    assert(strstr(tool_repair(proof),"already matches"));
    journal_start(9,REPAIR_DOS);
    meta_mode=6;mode=23;inits=0;writes=0;
    assert(strstr(tool_repair(proof),"interrupted") && writes==1 && meta_mode==6);
    assert(!journal_finish(false));
    journal_boot(true);
    assert(journal_pending() && journal_action()==REPAIR_DOS && !journal_inspect(&orig));
    journal_start(10,REPAIR_DOS);
    mode=0;inits=0;writes=0;
    assert(strstr(tool_repair(proof),"repaired") && writes==1 && !meta_mode && !memcmp(&orig,&card,sizeof card));
    assert(journal_finish(true) && !journal_pending());
    puts("PASS actual repair command single FAT write, silent failure detected by readback, unchanged MBR");
    puts("PASS locally pinned restore, tamper rejection and unchanged-card no-op");
    puts("PASS verification gate, ordered scan, 32 lock releases, full 8192 reads and expiry");
}
