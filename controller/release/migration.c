// Run only in a fresh temporary directory. All handles refer to the mock store.
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdbool.h>
#define LINUX_ID_PATH "linux.id"
static int fault;
static ssize_t put(int fd,const void *p,size_t n) {
    return write(fd,p,fault==1?n-1:n);
}
static int flush(int fd) { return fault==2?-1:fsync(fd); }
static int publish(const char *a,const char *b) { return fault==3?-1:rename(a,b); }
#define write put
#define fsync flush
#define rename publish
#include "linux_provision.h"
#undef write
#undef fsync
#undef rename
#include "linux_upgrade.h"
#include "linux_slot.h"

static void damage(const char *path) {
    FILE *f=fopen(path,"wb");
    assert(f && fwrite("torn",1,4,f)==4 && fclose(f)==0);
}
int main(void) {
    uint8_t pins[32],cid[16],uuid[16];
    for(int i=0;i<32;i++) pins[i]=i;
    linux_upgrade_boot(false);
    assert(access(LINUX_ID_PATH,F_OK)!=0);
    linux_upgrade_boot(true);
#ifdef MIGRATE
    assert(linux_identity(cid,uuid));
    linux_upgrade_boot(true);
    uint8_t actual[32];
    memcpy(actual,cid,16); memcpy(actual+16,uuid,16);
    assert(linux_id_equal(LINUX_ID_PATH,actual));
    assert(rename(LINUX_ID_PATH,"migrated")==0);
#else
    assert(access(LINUX_ID_PATH,F_OK)!=0);
#endif
    for(fault=1;fault<=3;fault++){
        assert(!linux_provision(pins));
        assert(access(LINUX_ID_PATH,F_OK)!=0 && access(LINUX_ID_PATH ".tmp",F_OK)!=0);
    }
    fault=0;
    damage(LINUX_ID_PATH ".tmp");
    assert(linux_provision(pins));
    assert(linux_provision(pins));
    pins[1]++;
    assert(!linux_provision(pins));
    pins[1]--;
    assert(linux_id_equal(LINUX_ID_PATH,pins));
    assert(linux_identity(cid,uuid) && !memcmp(cid,pins,16) && !memcmp(uuid,pins+16,16));
    damage(LINUX_ID_PATH);
    assert(!linux_provision(pins) && !linux_identity(cid,uuid));
    assert(!unlink(LINUX_ID_PATH));
    memset(pins,0,16);
    assert(!linux_provision(pins));
    core_header_t h={.magic=CORE_MAGIC,.data_len=907418,.data_crc32=0x4ae8c866,.usercode=0x2193};
    assert(!linux_slot(0,&h) && !linux_slot(CORE_ID_MAX+1,&h));
    for(int i=1;i<=CORE_ID_MAX;i++)assert(linux_slot(i,&h));
    h.data_crc32++;
    assert(!linux_slot(14,&h));
    h.data_crc32--;h.usercode=0xae80;
    assert(!linux_slot(14,&h));
    puts("PASS startup, interruption, identity conflicts, core recognition");
}
