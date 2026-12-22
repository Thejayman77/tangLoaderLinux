// Run only from card_test.py's private scratch directory.
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
#include "extent.h"
#include "metadata.h"
#include "table_recovery.h"
#include "journal.h"

enum { CAPACITY = 67108864, DOS = 8192 };
static FILE *disk;
static sd_snapshot original;
static int writes;
bool journal_pending(void) { return false; }
static bool sd_extent_identity(uint8_t cid[16]) {
    memset(cid, 0x47, 16);
    return true;
}
static bool sd_native_read(uint32_t lba, uint8_t *data) {
    return lba < CAPACITY && !fseeko(disk,(off_t)lba*512,SEEK_SET) &&
           fread(data,1,512,disk)==512;
}
#include "native.inc"

static bool snapshot(sd_snapshot *s) {
    s->sectors=CAPACITY;
    return sd_extent_identity(s->cid) && sd_native_read(0,s->mbr) &&
           sd_native_read(DOS,s->boot) && portable_volumes(s,sd_native_read);
}
static bool backup(const sd_snapshot *s) {
    return !memcmp(s,&original,sizeof *s);
}
static bool commit(const uint8_t *p) {
    assert(!writes++ && !memcmp(p,original.mbr,SD_SLOT) &&
           !memcmp(p+494,original.mbr+494,18));
    return !fseeko(disk,0,SEEK_SET) && fwrite(p,1,512,disk)==512 && !fflush(disk);
}
int main(void) {
    disk=fopen("card.img","r+b");
    struct stat st;
    assert(disk && !fstat(fileno(disk),&st) && S_ISREG(st.st_mode) &&
           st.st_size==(off_t)CAPACITY*512);
    assert(snapshot(&original));
    sd_layout plan=sd_plan(&original);
    assert(plan.eligible && plan.proposed==16785408);
    archive *a=meta_build(&original,sd_native_read);
    assert(a && meta_fresh(a,sd_native_read));
    printf("FAT32 metadata backup %zu bytes\n",meta_size(a));
    meta_free(a);
    assert(sd_edges(&original,sd_native_read,2048)==REGION_BLANK);
    const sd_backend backend={snapshot,backup,commit};
    assert(sd_create(&original,&backend)==SD_VERIFIED && writes==1);
    struct extent e={0};
    sd_extent_identity(e.cid);
    assert(native_begin(&e,CAPACITY) && e.base==plan.proposed &&
           e.count==SD_LINUX_LENGTH && native_confirm(&e));
    assert(sd_create(&original,&backend)==SD_NO_CHANGE && writes==1);
    assert(!fclose(disk));
    puts("PASS FAT32 layout, archive, edge scan, slot 3, native handoff and stale create refusal");
}
