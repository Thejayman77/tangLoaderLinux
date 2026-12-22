/* Simulation-only PID 1. Exercise IPv4 on RV32 before normal init. */
#include <net/if.h>
#include <netinet/in.h>
#include <sys/socket.h>
#define main start_root
#include "../root/init.c"
#undef main

int main(void)
{
    setbuf(stdout, NULL);
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    need(listener >= 0);
    struct ifreq iface = {.ifr_name = "lo"};
    need(ioctl(listener, SIOCGIFFLAGS, &iface) == 0);
    iface.ifr_flags |= IFF_UP;
    need(ioctl(listener, SIOCSIFFLAGS, &iface) == 0);
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_addr.s_addr = htonl(INADDR_LOOPBACK)
    };
    socklen_t len = sizeof addr;
    need(bind(listener, (struct sockaddr *)&addr, len) == 0);
    need(getsockname(listener, (struct sockaddr *)&addr, &len) == 0);
    need(listen(listener, 1) == 0);
    int client = socket(AF_INET, SOCK_STREAM, 0);
    need(client >= 0 && connect(client, (struct sockaddr *)&addr, len) == 0);
    int server = accept(listener, NULL, NULL);
    need(server >= 0);
    unsigned char tx[1024], rx[1024];
    for (unsigned i = 0; i < 16; i++) {
        for (unsigned j = 0; j < sizeof tx; j++) tx[j] = i * 19 + j;
        need(send(server, tx, sizeof tx, 0) == sizeof tx);
        need(recv(client, rx, sizeof rx, MSG_WAITALL) == sizeof rx);
        need(memcmp(tx, rx, sizeof tx) == 0);
    }
    close(client);
    close(server);
    close(listener);
    puts("PASS IPv4 TCP loopback 16384 bytes");
    return start_root();
}
