// Exercise actual stream proof and setup records using an isolated host store.
#include <assert.h>
#include <sys/stat.h>
#define LINUX_ID_PATH "id"
#include <linux_setup.h>
#include "lease.h"
#include "extent.h"

static unsigned ready=1;
static uint8_t digest[32],body[4];
static int shell_creg_r8(unsigned a){assert(a==0xb1b || a==0xb1a);return ready;}
static bool shell_creg_read(unsigned a,uint8_t *dst,unsigned n){
    assert((a==0xb80 && n==32) || (a==0xb1c && n==4));
    memcpy(dst,a==0xb80?digest:body,n);
    return true;
}
#include "check_file.inc"
static void read_bytes(const char *name,void *p,size_t size){
    FILE *f=fopen(name,"rb");
    assert(f && fread(p,1,size,f)==size && fclose(f)==0);
}
int main(int argc,char **argv){
    uint8_t sb[1024],bad[1024],pins[32]={1};
    assert(argc==3);
    read_bytes(argv[1],sb,sizeof sb);
    uint8_t proof[36];
    read_bytes(argv[2],proof,sizeof proof);
    memcpy(digest,proof,32);memcpy(body,proof+32,4);
    struct extent e={.base=16777216,.count=33554432,.cid={2}};
    check_image image;
    assert(stream_proof(&e,INSTALL_LENGTH,false,true,&image));
    uint8_t token[16]={12};
    lease_boot(true);
    assert(lease_install(e.cid,token,1,&image));
    lease_boot(true);assert(lease_installer() && lease_lost());lease_end_turn();
    lease_boot(true);assert(lease_installer() && lease_dirty());
    assert(!lease_arm(e.cid,token,1));
    token[0]++;
    assert(lease_install(e.cid,token,1,&image) && lease_clean());lease_end_turn();
    assert(lease_arm(e.cid,token,1) && lease_lost());lease_end_turn();
    assert(!lease_installer() && !lease_install(e.cid,token,1,&image));
    assert(!stream_proof(&e,INSTALL_LENGTH,false,false,&image));
    assert(!stream_proof(&e,INSTALL_LENGTH,true,false,&image));
    assert(!stream_proof(&e,INSTALL_LENGTH-1,false,true,&image));
    e.base++;assert(!stream_proof(&e,INSTALL_LENGTH,false,true,&image));e.base--;
    digest[6]^=1;assert(!stream_proof(&e,INSTALL_LENGTH,false,true,&image));digest[6]^=1;
    body[0]^=1;assert(!stream_proof(&e,INSTALL_LENGTH,false,true,&image));body[0]^=1;
    ready=0;assert(!stream_proof(&e,INSTALL_LENGTH,false,true,&image));
    assert(setup_volume(sb) && !setup_blank(sb));
    memset(bad,255,sizeof bad);assert(setup_blank(bad));
    memset(bad,0,sizeof bad);assert(setup_blank(bad));
    bad[511]=1;assert(!setup_blank(bad));
    assert(setup_new() && !setup_match(e.cid,sb,true));
    assert(setup_stage(e.cid) && !setup_new() && setup_stage(e.cid));
    // Replacement staging failure must leave the previous identity intact.
    uint8_t saved[16];
    assert(mkdir(TL_PENDING ".next",0700)==0);
    assert(!setup_stage(pins) && setup_pending(saved) && !memcmp(saved,e.cid,16));
    assert(!rmdir(TL_PENDING ".next"));
    assert(!linux_provision(pins));
    assert(!setup_match(pins,sb,true));
    for(int i=0;i<1024;i++){
        memcpy(bad,sb,sizeof bad);
        bad[i]^=1;
        assert(!setup_match(e.cid,bad,true));
    }
    assert(setup_match(e.cid,sb,false) && setup_absent(LINUX_ID_PATH));
    assert(setup_match(e.cid,sb,true) && setup_absent(TL_PENDING));
    assert(!setup_stage(e.cid) && setup_match(e.cid,sb,true));
    assert(!setup_match(pins,sb,true));
    puts("PASS installer proof, pending state, swapped CID, 1024 corruptions, promotion, reinstall lockout");
}
