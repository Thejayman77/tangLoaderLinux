#define _GNU_SOURCE
#include <unistd.h>
#include <fcntl.h>
#include <string.h>
int main(void){
    int fd=open("/mnt/probe39",O_RDWR);
    if(fd<0 || fsync(fd) || syncfs(fd))return 1;
    char buf[8]={0};
    if(read(fd,buf,sizeof buf)!=7 || memcmp(buf,"test39\n",7))return 2;
    return close(fd)!=0;
}
