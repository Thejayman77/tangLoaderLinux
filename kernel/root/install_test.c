// Host test for install.c. Use only a new, disposable sparse file.
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdint.h>
#define HOST_TEST
static uint32_t CARD[]={0x544c524f,1u<<25,0,0,0,0,1};
static jmp_buf halted;
static unsigned writes,fail_at,last,restarted;
static int fd;
static void show(const char *s){}
static void restart(void){ restarted++; }
#define need(x) do{if(!(x)) longjmp(halted,1);}while(0)
static void sector(uint32_t lba,uint32_t *buf,int writing){
    assert(lba<CARD[1]);
    off_t off=(off_t)lba*512;
    if(writing){
        need(writes!=fail_at);
        assert(pwrite(fd,buf,512,off)==512);
        writes++;last=lba;
    }else assert(pread(fd,buf,512,off)==512);
}
#include "install.c"
int main(int argc,char **argv){
    assert(argc==3);
    FILE *f=fopen(argv[1],"rb");
    assert(f && !fseek(f,0,SEEK_END));
    long n=ftell(f);
    assert(n>4096 && n%4==0 && n<0x770000);
    u32 *b=malloc(n),*end=b+n/4;
    rewind(f);assert(fread(b,1,n,f)==n);fclose(f);
    u32 sum=~crc(b,n/4,0xedb88320);
    fd=open(argv[2],O_RDWR|O_CREAT|O_EXCL,0600);
    assert(fd>=0 && !ftruncate(fd,16LL<<30));
    fail_at=128;
    if(!setjmp(halted)){run(b,end-1,~crc(b,n/4-1,0xedb88320));abort();}
    if(!setjmp(halted)){run(b,end,sum^1);abort();}
    assert(!writes);
    if(!setjmp(halted)){run(b,end,sum);abort();}
    assert(writes==128 && !restarted);
    fail_at=~0u;writes=0;
    run(b,end,sum);
    assert(writes==8*b[0] && last==2 && restarted==1);
    printf("PASS %u blocks, interrupted retry, final sector %u\n",b[0],last);
    writes=0;
    if(!setjmp(halted)){run(b,end,sum);abort();}
    assert(!writes && restarted==1);
    puts("PASS corrupt, truncated and already installed refused before write");
    free(b);close(fd);
}
