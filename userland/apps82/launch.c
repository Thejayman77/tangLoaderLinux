// Console startup only. The controller supplies an ID, never a command line.
#include <arpa/inet.h>
#include <stdio.h>
#include <errno.h>
#include <signal.h>
#include <sys/wait.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

static const char *application(const char *id)
{
    // Only local, explicitly registered symlinks. No command line from FAT.
    static char path[64];
    if (!*id || strlen(id)>7 || strspn(id,"abcdefghijklmnopqrstuvwxyz0123456789")!=strlen(id))
        return NULL;
    snprintf(path,sizeof path,"/usr/tl59/lil/apps/%s",id);
    if (access(path,X_OK)) {
        fprintf(stderr,"Application %s is unavailable. Try pkg list.\n",id);
        return NULL;
    }
    return path;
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
    memcpy(query + 8, "RT81", 4);
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout)
        || connect(fd, (struct sockaddr *)&peer, sizeof peer)) return 0;
    for (int attempt = 0; attempt < 2; attempt++) {
        if (send(fd, query, sizeof query, 0) != sizeof query ||
            recv(fd, reply, sizeof reply, 0) != sizeof query ||
            memcmp(reply, "OK80", 4) || memcmp(reply + 4, &tag, 4) || reply[15]) continue;
        const char *path = application(reply + 8);
        if (!path) break;
        // Only the console launcher retains the return socket. Allow Ctrl+C
        // inside a running browser without killing its parent.
        signal(SIGINT, SIG_IGN);
        pid_t pid = fork();
        if (pid < 0) { perror("launch"); break; }
        if (!pid) {
            signal(SIGINT, SIG_DFL);
            close(fd);
            execl(path, path, (char *)NULL);
            perror(path);
            _exit(127);
        }
        int status;
        while (waitpid(pid, &status, 0) < 0)
            if (errno != EINTR) return 1;
        // Older controllers have no ticket. Failed launches stay at the shell.
        if (!WIFEXITED(status) || WEXITSTATUS(status) || !reply[16]) break;
        memcpy(reply, "BY81", 4);
        puts("Returning to loader...");
        fflush(stdout);
        if (send(fd, reply, sizeof query, 0) == sizeof query)
            sleep(2);  // The save overlay takes over. Cancel falls back to ash.
        else
            perror("Use F12 to exit");
        break;
    }
    return 0;
}
