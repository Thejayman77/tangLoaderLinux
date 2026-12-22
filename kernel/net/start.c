#ifdef TL_NET47
static void startup47(void);
#else
#define NET_TOOLS
static void net_tools(void);
#endif
#define main start_root
#include "../root/init.c"
#undef main
#ifdef TL_NET47
#include "install47.h"
#else
#include "tools.h"
#endif
#include <net/if.h>
#include <net/route.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/time.h>

static struct sockaddr_in ip(unsigned addr)
{
    return (struct sockaddr_in){.sin_family=AF_INET,.sin_addr.s_addr=htonl(addr)};
}

static int setup(int fd)
{
    struct ifreq iface={.ifr_name="lo"};
    iface.ifr_flags=IFF_UP;
    if(ioctl(fd,SIOCSIFFLAGS,&iface))return -1;
    strcpy(iface.ifr_name,"tl0");
    struct sockaddr_in local=ip(0x0a4d2e02),peer=ip(0x0a4d2e01),zero=ip(0);
    memcpy(&iface.ifr_addr,&local,sizeof local);
    if(ioctl(fd,SIOCSIFADDR,&iface))return -1;
    memcpy(&iface.ifr_dstaddr,&peer,sizeof peer);
    if(ioctl(fd,SIOCSIFDSTADDR,&iface))return -1;
    iface.ifr_flags=IFF_UP;
    if(ioctl(fd,SIOCSIFFLAGS,&iface))return -1;
    struct rtentry route={.rt_flags=RTF_UP,.rt_dev="tl0"};
    memcpy(&route.rt_dst,&zero,sizeof zero);
    memcpy(&route.rt_genmask,&zero,sizeof zero);
    return ioctl(fd,SIOCADDRT,&route);
}

int main(void)
{
    setbuf(stdout,NULL);
    int fd=socket(AF_INET,SOCK_DGRAM,0);
    if(fd<0 || setup(fd))printf("Local console only (%s)\n",strerror(errno));
    else {
        puts("tl0 configured");
#ifdef SIM_ECHO
        unsigned char data[1472],reply[1472];
        struct timeval timeout={.tv_sec=1};
        need(!setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout));
        struct sockaddr_in addr=ip(0xc0000201);
        addr.sin_port=htons(4046);
        for(int n=32;n<=1472;n+=480){
            for(int i=0;i<n;i++)data[i]=n+i;
            need(sendto(fd,data,n,0,(struct sockaddr *)&addr,sizeof addr)==n);
            need(recv(fd,reply,sizeof reply,0)==n && !memcmp(data,reply,n));
            printf("PASS tl0 UDP echo %d\n",n);
        }
#endif
    }
    if(fd>=0)close(fd);
    return start_root();
}
