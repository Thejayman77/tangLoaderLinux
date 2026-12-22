#define _GNU_SOURCE
#include <sys/mount.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
static const char disk[]="/dev/tlcard";
static void require(int ok,int line){
 if(ok)return;
 printf("SD startup stopped at %d (%s). Leave power on.\n",line,strerror(errno));
 for(;;)pause();
}
#define need(x) require(!!(x),__LINE__)
#ifdef INSTALL
static unsigned char data[4096],verify[4096];
#ifdef SETUP_REBOOT
#include <sys/reboot.h>
// A retry may encounter sector 2 (including the magic) without sector 3.
// Never write over an intact ext4 superblock or a different ext4 UUID.
static int incomplete(const uint8_t *sb,int f,off_t length){
 if(sb[56]!=0x53 || sb[57]!=0xef)return 1;
 if(length<4096 || pread(f,verify,4096,length-4096)!=4096 ||
    memcmp(sb+104,verify+1024+104,16))return 0;
 uint32_t c=~0u;
 for(int i=0;i<1020;i++){
  c^=sb[i];
  for(int j=0;j<8;j++)c=(c>>1)^((c&1)?0x82f63b78u:0);
 }
 return memcmp(sb+1020,&c,4)!=0;
}
#endif
static void install(void){
 int f=open("/blocks",O_RDONLY),d=open(disk,O_RDWR|O_EXCL);
 uint64_t size=0;
 need(f>=0 && d>=0 && ioctl(d, _IOR(0x12,114,size_t),&size)==0 && size==(16ULL<<30));
 need(pread(d,data,4096,0)==4096);
#ifndef SETUP_REBOOT
 need(data[1080]!=0x53 || data[1081]!=0xef);
#endif
 uint32_t count,id,prev=0;
 need(read(f,&count,4)==4 && count>0 && count<32768);
 // A partial initramfs can leave a readable but truncated /blocks.
 // Validate ordering and the exact stream length before the first write.
 off_t length=lseek(f,0,SEEK_END);
 need(length>=4 && lseek(f,4,SEEK_SET)==4);
 for(unsigned i=0;i<count;i++){
  need(read(f,&id,4)==4);
  unsigned block=id&0x7fffffff;
  need(block<(1<<22) && (i+1==count ? block==0 : block>prev));
  prev=block;
  if(!(id>>31))need(lseek(f,4096,SEEK_CUR)>=0);
 }
 need(lseek(f,0,SEEK_CUR)==length && lseek(f,4,SEEK_SET)==4);
#ifdef SETUP_REBOOT
 if(!incomplete(data+1024,f,length)){
  puts("Existing filesystem. Installation refused.");
  for(;;)pause();
 }
#endif
 prev=0;
 for(unsigned i=0;i<count;i++){
  need(read(f,&id,4)==4);
  unsigned block=id&0x7fffffff;
  need(block<(1<<22) && (i+1==count ? block==0 : block>prev));
  prev=block;
  if(id>>31)memset(data,0,sizeof data);
  else need(read(f,data,sizeof data)==sizeof data);
  if(i+1==count)need(fsync(d)==0);
  off_t off=(off_t)block*4096;
  need(pwrite(d,data,sizeof data,off)==sizeof data);
  if((i+1)%128==0 || i+1==count){
   need(fsync(d)==0);
   need(ioctl(d,_IO(0x12,97),0)==0);
   need(pread(d,verify,4096,off)==4096 && !memcmp(data,verify,4096));
   printf("Installing Linux on SD  %u/%u blocks\n",i+1,count);
  }
 }
 need(close(d)==0 && close(f)==0 && !unlink("/blocks"));
}
#endif
int main(void){
 setbuf(stdout,NULL);
 need(!mount("devtmpfs","/dev","devtmpfs",0,NULL));
#ifdef NET_TOOLS
 net_tools();
#endif
#ifdef INSTALL
 install();
#ifdef SETUP_REBOOT
 puts("Installation complete. Restarting Linux.");
 need(reboot(RB_AUTOBOOT)==0);
 for(;;)pause();
#endif
#endif
 need(!mount(disk,"/new","ext4",MS_NOATIME,"data=ordered,errors=remount-ro"));
 need(!mount("/dev","/new/dev",NULL,MS_MOVE,NULL));
 need(!chdir("/new") && !mount(".","/",NULL,MS_MOVE,NULL) && !chroot(".") && !chdir("/"));
#ifdef TL_NET47
 startup47();
#endif
 puts("Starting init from ext4");
 execl("/sbin/init","init",NULL);
 need(0);
 return 1;
}
