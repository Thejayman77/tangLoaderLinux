// DNS, UTC and an entropy contribution from the local controller.
// The bridge handles TL47 internally, never forwards it to a network.
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <sys/time.h>
#include <linux/random.h>
#include <unistd.h>
#include <fcntl.h>
#include <arpa/inet.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

int main(void)
{
    struct sockaddr_in peer={.sin_family=AF_INET,.sin_port=htons(4046),
        .sin_addr.s_addr=htonl(0x0a4d2e01)};
    struct timeval timeout={.tv_usec=750000};
    unsigned char msg[45]="TL47";
    int s=socket(AF_INET,SOCK_DGRAM,0);
    if(s<0 || setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout) ||
       connect(s,(struct sockaddr *)&peer,sizeof peer) ||
       send(s,msg,44,0)!=44 || recv(s,msg,sizeof msg,0)!=44 ||
       memcmp(msg,"OK47",4)) {
        puts("Wi-Fi unavailable. Run wifi to retry.");
        return 1;
    }
    close(s);
    unsigned char *dns=msg+4;
    uint32_t stamp;
    memcpy(&stamp,msg+8,4);
    struct timespec now={.tv_sec=ntohl(stamp)};
    struct { int bits,size; unsigned char data[32]; } seed={.bits=256,.size=32};
    memcpy(seed.data,msg+12,32);
    int fd=open("/dev/urandom",O_RDWR);
    if(fd<0 || ioctl(fd,RNDADDENTROPY,&seed))perror("random seed");
    if(fd>=0)close(fd);
    if(now.tv_sec>=1767225600 && clock_settime(CLOCK_REALTIME,&now))perror("clock");
    if(!dns[0] || dns[0]>=224) {
        puts("Wi-Fi bridge up, no IPv4 DNS server");
        return 1;
    }
    FILE *f=fopen("/dev/resolv.new","w");
    if(!f || fprintf(f,"nameserver %u.%u.%u.%u\n",dns[0],dns[1],dns[2],dns[3])<0 ||
        fclose(f) || rename("/dev/resolv.new","/dev/resolv.conf")) {
        perror("DNS configuration");
        return 1;
    }
    puts(time(NULL)>=1767225600 ? "Wi-Fi ready" : "Wi-Fi up. Clock pending. Run wifi before HTTPS.");
    return 0;
}
