#include "secure_stream.h"
static char buf[4096],line[1024];
static int pos,used,err;
static int fill(void){
    pos=0;
    do used=mbedtls_ssl_read(&ssl,(unsigned char*)buf,sizeof buf);
    while(used==MBEDTLS_ERR_SSL_WANT_READ || used==MBEDTLS_ERR_SSL_WANT_WRITE || used==MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET);
    if (used<0)err=used;
    return used;
}
static int header(void){
    int n=0;
    while(n<sizeof line-1){
        if(pos==used && fill()<=0)return -1;
        char c=buf[pos++];
        if(c=='\n' && n && line[n-1]=='\r'){line[n-1]=0;return n-1;}
        if(!c || c=='\n')return -1;
        line[n++]=c;
    }
    return -1;
}
static int download(const char *host,const char *path,FILE *out){
    int n=snprintf(line,sizeof line,"GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: tl-linux/1\r\nConnection: close\r\n\r\n",path,host);
    if(n<0 || n>=sizeof line)return -1;
    stage="sending request";
    for(int i=0;i<n;){
        err=mbedtls_ssl_write(&ssl,(unsigned char*)line+i,n-i);
        if(err<=0)return -1;
        i+=err;
    }
    err=0;
    stage="waiting for HTTP status";
    if(header()<0)return -1;
    fprintf(stderr,"%s\n",line);
    if(strncmp(line,"HTTP/1.1 200 ",13) && strncmp(line,"HTTP/1.0 200 ",13))return -1;
    stage="reading HTTP headers";
    long remaining=-1;int chunked=0;
    while((n=header())>0){
        if(!strncasecmp(line,"Content-Length:",15)){
            char *end;
            if(remaining>=0)return -1;
            errno=0;remaining=strtol(line+15,&end,10);
            if(errno || end==line+15 || *end || remaining<0)return -1;
        }
        if(!strncasecmp(line,"Transfer-Encoding:",18)){
            if(strcasecmp(line+18+strspn(line+18," \t"),"chunked"))return -1;
            chunked=1;
        }
    }
    if(n<0 || (chunked && remaining>=0))return -1;
    stage="reading HTTP body";
    for(;;){
        if(chunked){
            if(header()<=0)return -1;
            char *end;
            errno=0;remaining=strtol(line,&end,16);
            if(errno || remaining<0 || end==line || (*end && *end!=';'))return -1;
            if(!remaining){while((n=header())>0){}return n;}
        }
        while(remaining){
            if(pos==used && fill()<=0)
                return remaining<0 && used==MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY ? 0:-1;
            int take=used-pos;
            if(remaining>=0 && take>remaining)take=remaining;
            if(fwrite(buf+pos,1,take,out)!=take)return -1;
            pos+=take;
            if(remaining>=0)remaining-=take;
        }
        if(!chunked)return 0;
        if(header()!=0)return -1;
    }
}
static char *partial;
static void interrupted(int sig){
    unlink(partial);
    _exit(128+sig);
}
static int save_download(const char *host,const char *path,const char *name){
    stage="creating temporary file";
    if(asprintf(&partial,"%s.part.XXXXXX",name)<0)return -1;
    int fd=mkstemp(partial);
    if(fd<0){perror(name);return -1;}
    signal(SIGINT,interrupted);
    signal(SIGTERM,interrupted);
    signal(SIGHUP,interrupted);
    FILE *out=fdopen(fd,"w");
    if(!out){close(fd);goto bad;}
    int fail=download(host,path,out);
    if(!fail){
        stage="saving file";
        if(fflush(out) || fsync(fd)){perror(name);fail=1;}
    }
    if(fclose(out) || fail)goto bad;
    stage="publishing file";
    // Linux RENAME_NOREPLACE also protects a destination created mid-transfer.
    if(syscall(SYS_renameat2,AT_FDCWD,partial,AT_FDCWD,name,1)){
        perror(name);
        goto bad;
    }
    return 0;
bad:
    unlink(partial);
    return -1;
}
int main(int argc,char **argv){
    if(argc!=3 || strncmp(argv[1],"https://",8) || strpbrk(argv[1],"\r\n\t #")){
        fprintf(stderr,"Usage: https https://host/path new-file\n");return 2;
    }
    char *url=argv[1]+8,*slash=strchr(url,'/');
    size_t n=slash?(size_t)(slash-url):strlen(url);
    char host[254];
    if(!n || n>=sizeof host || strspn(url,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-")!=n)return 2;
    memcpy(host,url,n);host[n]=0;
    if(time(NULL)<1767225600){fprintf(stderr,"Clock not ready. Run wifi.\n");return 1;}
    struct stat st;
    if(!lstat(argv[2],&st)){fprintf(stderr,"%s already exists\n",argv[2]);return 1;}
    if(errno!=ENOENT){perror(argv[2]);return 1;}
    if ((err=stream_connect(host,"443"))) goto fail;
    if(save_download(host,slash?slash:"/",argv[2]))goto fail;
    struct rusage ru;
    if(!getrusage(RUSAGE_SELF,&ru))fprintf(stderr,"Peak RSS %ld KiB\n",ru.ru_maxrss);
    return 0;
fail:
    alarm(0);
    timing();
    fprintf(stderr,"HTTPS %s while %s (%lu bytes in, %lu out)\n",
            err==MBEDTLS_ERR_SSL_TIMEOUT?"timed out":"stopped",stage,received,sent);
    fprintf(stderr,"HTTPS failed (code %d, verify %lx)\n",err,(unsigned long)mbedtls_ssl_get_verify_result(&ssl));
    return 1;
}
