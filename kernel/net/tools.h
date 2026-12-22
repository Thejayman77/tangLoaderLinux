#include <sys/stat.h>
static int stage(const char *file,const char *dest){
    int src=open(file,O_RDONLY);
    if(src<0)return -1;
    int out=open(dest,O_WRONLY|O_CREAT|O_EXCL,0755);
    char buf[4096];
    ssize_t got=0;
    if(out>=0)while((got=read(src,buf,sizeof buf))>0)
        if(write(out,buf,got)!=got)break;
    close(src);
    unlink(file);
    return out>=0 && close(out)==0 && !got ? 0:-1;
}
static void net_tools(void){
    if(mkdir("/dev/bin",0755) || stage("/busybox","/dev/bin/busybox") ||
       stage("/wifi","/dev/bin/wifi") || stage("/net","/dev/net")){
        puts("Network tools unavailable");
        return;
    }
    const char *links[]={"ping","wget","ifconfig","route","netstat","nslookup","sha256sum"};
    for(unsigned i=0;i<sizeof links/sizeof *links;i++){
        char dest[64];
        snprintf(dest,sizeof dest,"/dev/bin/%s",links[i]);
        symlink("busybox",dest);
    }
    puts("Network tools ready. Run . /dev/net");
}
