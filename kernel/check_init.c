// No shell or filesystem mount of tlcard. The maintenance build reports
// only through the disk attribute, never through console text.
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/mount.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <string.h>
#ifdef TL_MAINTENANCE
#include <fcntl.h>
static void report(unsigned phase,unsigned value){
    char msg[16];
    int n=snprintf(msg,sizeof msg,"%u",phase*256+value);
    int fd=open("/sys/block/tlcard/maintenance",O_WRONLY|O_CLOEXEC);
    if(fd<0 || write(fd,msg,n)!=n || close(fd))exit(107);
}
#else
#define report(phase,value) ((void)0)
#endif
static void memory(void){
    char buf[128];
    FILE *f=fopen("/proc/meminfo","r");
    if(!f)exit(100);
    for(int i=0;i<3 && fgets(buf,sizeof buf,f);i++)fputs(buf,stdout);
    fclose(f);
}
int main(void){
    setbuf(stdout,NULL);
    if(mount("devtmpfs","/dev","devtmpfs",0,NULL)||mount("proc","/proc","proc",0,NULL))return 101;
#ifdef TL_MAINTENANCE
    if(mount("sysfs","/sys","sysfs",0,NULL))return 108;
    report(1,0);
#endif
    memory();
    int fds[2],status;
    if(pipe(fds))return 102;
    pid_t child=fork();
    if(child<0)return 103;
    if(!child){
        close(fds[0]);
        if(dup2(fds[1],3)<0)_exit(104);
        execl("/e2fsck","e2fsck",access("/force",F_OK)==0?"-fp":"-p","-C","3","/dev/tlcard",(char*)NULL);
        _exit(105);
    }
    close(fds[1]);
    FILE *stream=fdopen(fds[0],"r");
    char line[160];
    int last=0,pass;
    unsigned long n,total;
    while(fgets(line,sizeof line,stream)){
        if(sscanf(line,"%d %lu %lu",&pass,&n,&total)==3 && pass>0 && pass<=5 && n<=total){
            if(pass!=last || n==total)printf("progress %d %lu/%lu\n",pass,n,total);
            if(total)report(pass+1,(unsigned)(100ULL*n/total));
            last=pass;
        }
    }
    fclose(stream);
    struct rusage usage={0};
    if(wait4(child,&status,0,&usage)!=child)return 106;
    memory();
    printf("peak %ld KiB, status %d\n",usage.ru_maxrss,status);
    report(7,WIFEXITED(status)?WEXITSTATUS(status):255);
    puts(WIFEXITED(status) && WEXITSTATUS(status)<=1?"CHECK_OK":"CHECK_FAILED");
    for(;;)pause();
}
