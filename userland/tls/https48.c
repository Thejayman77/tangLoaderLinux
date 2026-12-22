#define _GNU_SOURCE
#include <mbedtls/ssl.h>
#include <mbedtls/net_sockets.h>
#include <psa/crypto.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/time.h>
#ifndef IDLE_SECONDS
#define IDLE_SECONDS 30
#endif
static const char *stage="setup";
static unsigned long received,sent;
static long started,first_tx=-1,first_rx=-1,last_tx=-1,last_rx=-1;
static long ms(void){
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*1000L+t.tv_nsec/1000000L;
}
static void timing(void){
    fprintf(stderr,"ms elapsed %ld, send %ld..%ld, receive %ld..%ld\n",
        ms()-started,first_tx,last_tx,first_rx,last_rx);
}
static void connect_timeout(int sig){
    static const char message[]="HTTPS connection timed out\n";
    write(STDERR_FILENO,message,sizeof(message)-1);
    _exit(1);
}
static int receive_bytes(void *ctx,unsigned char *p,size_t n){
    int r=mbedtls_net_recv_timeout(ctx,p,n,IDLE_SECONDS*1000);
    if(r>0){last_rx=ms()-started;if(!received)first_rx=last_rx;received+=r;}
    return r;
}
static int send_bytes(void *ctx,const unsigned char *p,size_t n){
    int r=mbedtls_net_send(ctx,p,n);
    if(r>0){last_tx=ms()-started;if(!sent)first_tx=last_tx;sent+=r;}
    if(r<0 && (errno==EAGAIN || errno==EWOULDBLOCK))return MBEDTLS_ERR_SSL_TIMEOUT;
    return r;
}
#ifndef ROOTS
#define ROOTS "/usr/tlnet47/roots"
#endif
// The hash narrows the disk search. Only Mbed TLS authenticates the chain.
static int roots(void *ctx,const mbedtls_x509_crt *child,mbedtls_x509_crt **out){
    *out=NULL;
    uint32_t key=2166136261u, entries, row[3];
    for(size_t j=0;j<child->issuer_raw.len;j++)
        key=(key^child->issuer_raw.p[j])*16777619u;
    FILE *f=fopen(ROOTS,"rb");
    if(!f)return -1;
    int ret=-1;
    if(!fread(&entries,4,1,f)||entries>512)goto done;
    for(unsigned i=0;i<entries;i++){
        if(!fread(row,sizeof row,1,f))goto done;
        if(row[0]!=key)continue;
        if(row[2]>8192)goto done;
        unsigned char *der=malloc(row[2]);
        if(!der)goto done;
        if(!*out)*out=calloc(1,sizeof **out);
        int ok=*out && pread(fileno(f),der,row[2],row[1])==row[2] &&
            !mbedtls_x509_crt_parse_der(*out,der,row[2]);
        free(der);
        if(!ok)goto done;
    }
    ret=0;
done:
    fclose(f);
    if(ret && *out){mbedtls_x509_crt_free(*out);free(*out);*out=NULL;}
    return ret;
}
static mbedtls_ssl_context ssl;
static mbedtls_ssl_config conf;
static mbedtls_net_context sock;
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
    started=ms();
    signal(SIGPIPE,SIG_IGN);

    mbedtls_ssl_init(&ssl);mbedtls_ssl_config_init(&conf);mbedtls_net_init(&sock);
    if((err=psa_crypto_init()) ||
       (err=mbedtls_ssl_config_defaults(&conf,MBEDTLS_SSL_IS_CLIENT,MBEDTLS_SSL_TRANSPORT_STREAM,MBEDTLS_SSL_PRESET_DEFAULT)))goto fail;
    mbedtls_ssl_conf_authmode(&conf,MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_cb(&conf,roots,NULL);
    if(getenv("TL_TLS12"))mbedtls_ssl_conf_max_tls_version(&conf,MBEDTLS_SSL_VERSION_TLS1_2);
    stage="connect";
    signal(SIGALRM,connect_timeout);
    alarm(30);
    if((err=mbedtls_ssl_setup(&ssl,&conf)) ||
       (err=mbedtls_ssl_set_hostname(&ssl,host)) ||
       (err=mbedtls_net_connect(&sock,host,"443",MBEDTLS_NET_PROTO_TCP)))goto fail;
    alarm(0);
    struct timeval limit={.tv_sec=IDLE_SECONDS};
    if(setsockopt(sock.fd,SOL_SOCKET,SO_SNDTIMEO,&limit,sizeof limit)){
        perror("send timeout");return 1;
    }
    stage="TLS handshake";
    mbedtls_ssl_set_bio(&ssl,&sock,send_bytes,receive_bytes,NULL);
    do err=mbedtls_ssl_handshake(&ssl);
    while(err==MBEDTLS_ERR_SSL_WANT_READ || err==MBEDTLS_ERR_SSL_WANT_WRITE ||
          err==MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET);
    if(err || mbedtls_ssl_get_verify_result(&ssl))goto fail;
    fprintf(stderr,"%s verified %s\n",mbedtls_ssl_get_version(&ssl),host);
    timing();
    FILE *out=fopen(argv[2],"wx");
    if(!out){perror(argv[2]);return 1;}
    int bad=download(host,slash?slash:"/",out);
    if(fclose(out) || bad){unlink(argv[2]);goto fail;}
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
