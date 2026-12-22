// Console startup only. The controller supplies an ID, never a command line.
#include <arpa/inet.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

static const char *application(const char *id)
{
    if (!strcmp(id, "web")) return "/usr/tl59/web";
    if (!strcmp(id, "fm")) return "/usr/tl59/fm";
    return NULL;
}

int main(void)
{
    struct sockaddr_in peer = {
        .sin_family = AF_INET, .sin_port = htons(4046),
        .sin_addr.s_addr = htonl(0x0a4d2e01)
    };
    struct timeval timeout = {.tv_usec = 350000};
    char query[24] = "TL80", reply[25];
    uint32_t tag = htonl(getpid());
    memcpy(query + 4, &tag, 4);
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout)
        || connect(fd, (struct sockaddr *)&peer, sizeof peer)) return 0;
    for (int attempt = 0; attempt < 2; attempt++) {
        if (send(fd, query, sizeof query, 0) != sizeof query ||
            recv(fd, reply, sizeof reply, 0) != sizeof query ||
            memcmp(reply, "OK80", 4) || memcmp(reply + 4, &tag, 4) || reply[23]) continue;
        close(fd);
        const char *path = application(reply + 8);
        if (path) {
            execl(path, path, (char *)NULL);
            perror(path);
        }
        break;
    }
    return 0;
}
