// Fixed paths and sizes compiled into the pinned init. No archive filenames
// or programs supplied by the HTTP server are trusted before verification.
#include <sys/stat.h>
#include <sys/wait.h>
#include "sha.h"
#include "contents.h"
#define DEST "/usr/tlnet47"
#define PACKAGE "/root/net47.pkg"
#define COUNT(x) (sizeof(x)/sizeof((x)[0]))
static const char *tools[]={"wifi","https","wget","ping","sha256sum","nslookup","netstat","route"};
static int install47(void)
{
    int in=open(PACKAGE,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    if(in<0)return -1;
    struct stat st;
    char stage[]="/usr/.tlnet47-XXXXXX";
    if(fstat(in,&st) || !S_ISREG(st.st_mode) || !mkdtemp(stage)){close(in);return -1;}
    int dir=open(stage,O_RDONLY|O_DIRECTORY),out=-1;
    if(dir<0){close(in);rmdir(stage);return -1;}
    struct sha256 hash;
    sha256_init(&hash);
    unsigned char buf[4096],sum[32];
    puts("Installing network tools on Linux storage. Please wait.");
    for(unsigned i=0;i<COUNT(files);i++){
        out=openat(dir,files[i].name,O_WRONLY|O_CREAT|O_EXCL,files[i].mode);
        if(out<0)goto fail;
        for(unsigned left=files[i].size;left;){
            unsigned n=left>sizeof buf?sizeof buf:left;
            if(read(in,buf,n)!=n || write(out,buf,n)!=n)goto fail;
            sha256_update(&hash,buf,n);
            left-=n;
        }
        if(fsync(out))goto fail;
        close(out);out=-1;
    }
    sha256_sum(&hash,sum);
    if(read(in,buf,1)!=0 || memcmp(sum,expected,sizeof sum) || fsync(dir))goto fail;
    int parent=open("/usr",O_RDONLY|O_DIRECTORY);
    if(parent<0 || rename(stage,DEST))goto fail;
    int err=fsync(parent);
    close(parent);close(in);close(dir);
    return err;
fail:
    if(out>=0)close(out);
    for(unsigned i=0;i<COUNT(files);i++)unlinkat(dir,files[i].name,0);
    close(dir);close(in);rmdir(stage);
    return -1;
}
static void startup47(void)
{
    struct stat st;
    if(lstat(DEST,&st)){
        if(errno!=ENOENT || install47()){
            puts("Network package missing or invalid. Local shell available.");
            return;
        }
    }else if(!S_ISDIR(st.st_mode))return;
    for(unsigned i=0;i<COUNT(tools);i++){
        char path[64],src[64];
        snprintf(path,sizeof path,"/usr/bin/%s",tools[i]);
        snprintf(src,sizeof src,DEST"/%s",i<2?tools[i]:"busybox");
        if(symlink(src,path) && errno!=EEXIST)perror(path);
    }
    if(symlink("/dev/resolv.conf","/etc/resolv.conf") && errno!=EEXIST)perror("resolver");
    pid_t pid=fork();
    if(pid==0){execl(DEST"/wifi","wifi",NULL);_exit(127);}
    if(pid>0)while(waitpid(pid,NULL,0)<0 && errno==EINTR){}
}
