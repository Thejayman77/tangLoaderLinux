// One local query to the controller over tl0. Do not alter the installed root.
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <stdio.h>

int main(void)
{
    struct sockaddr_in peer={.sin_family=AF_INET,.sin_port=htons(4046),
        .sin_addr.s_addr=htonl(0x0a4d2e01)};
    struct timeval timeout={.tv_sec=2};
    unsigned char dns[5];
    int s=socket(AF_INET,SOCK_DGRAM,0);
    if(s<0 || setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout) ||
       connect(s,(struct sockaddr *)&peer,sizeof peer) ||
       send(s,"TL46",4,0)!=4 || recv(s,dns,sizeof dns,0)!=4) {
        puts("No reply from the Wi-Fi bridge");
        return 1;
    }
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
    puts("Wi-Fi bridge up, DNS configured");
    return 0;
}
