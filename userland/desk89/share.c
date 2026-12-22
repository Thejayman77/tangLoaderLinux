// Two directories over a paired SSH connection. Filenames are data, never shell arguments.
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#define PAIR "/usr/tl59/lil/pair"
#define C "\033[96m"
#define Y "\033[93m"
#define R "\033[0m"
#define CLEAR R "\033[H\033[2J"
enum { LIMIT = 16 * 1024 * 1024, MAXFILES = 256, PAGE = 16 };
typedef struct {
    char name[91];
    unsigned size;
} Entry;
static Entry local[MAXFILES], remote[MAXFILES];
static int nl, nr;
static FILE *in, *out;
static pid_t pid;
static char reply[180], temp[] = ".incoming-XXXXXX";
static volatile sig_atomic_t stopped;
static void stop(int sig) {
    (void)sig;
    stopped = 1;
    if (pid > 0)
        kill(pid, SIGTERM);
}
static int valid(const char *p) {
    if (!*p || *p == '.' || strlen(p) > 90 || strchr(p, '/'))
        return 0;
    for (; *p; p++)
        if (*p < 32 || *p > 126)
            return 0;
    return 1;
}
static int safe(struct stat *s) {
    return S_ISREG(s->st_mode) && s->st_nlink == 1 && s->st_size >= 0 && s->st_size <= LIMIT;
}
static int connect_peer(void) {
    int a[2], b[2];
    if (pipe(a) || pipe(b))
        return 0;
    pid = fork();
    if (pid < 0)
        return 0;
    if (!pid) {
        // Dropbear sets O_NONBLOCK on stderr. A dup of the console would
        // share that flag with the parent's stdin, so open a fresh description.
        if (isatty(STDERR_FILENO)) {
            int err = open("/dev/tty", O_WRONLY | O_NOCTTY);
            if (err < 0)
                err = open("/dev/null", O_WRONLY);
            if (err < 0 || dup2(err, STDERR_FILENO) < 0)
                _exit(126);
            if (err != STDERR_FILENO)
                close(err);
        }
        dup2(a[0], 0);
        dup2(b[1], 1);
        close(a[0]);
        close(a[1]);
        close(b[0]);
        close(b[1]);
#ifdef SHARE_TEST
        execlp("python3", "python3", getenv("PEER"), (char *)NULL);
#else
        char dest[90] = "lil@";
        FILE *f = fopen(PAIR "/mac", "r");
        if (!f || !fgets(dest + 4, sizeof dest - 4, f))
            _exit(1);
        fclose(f);
        dest[strcspn(dest, "\r\n")] = 0;
        if (strspn(dest + 4, "0123456789.") != strlen(dest + 4))
            _exit(1);
        setenv("HOME", PAIR, 1);
        execl("/usr/tl59/ssh", "ssh", "-T", "-K", "30", "-o", "BatchMode=yes", "-o",
              "StrictHostKeyChecking=yes", "-i", PAIR "/client", "-p", "2231", dest, "share-v1",
              (char *)NULL);
#endif
        _exit(127);
    }
    close(a[0]);
    close(b[1]);
    in = fdopen(b[0], "r");
    out = fdopen(a[1], "w");
    return in && out;
}
static int line(void) {
    if (stopped || fflush(out) || !fgets(reply, sizeof reply, in) || !strchr(reply, '\n'))
        return 0;
    reply[strcspn(reply, "\n")] = 0;
    return 1;
}
static int compare(const void *a, const void *b) {
    return strcmp(((const Entry *)a)->name, ((const Entry *)b)->name);
}
static int refresh(void) {
    fprintf(out, "LIST\n");
    if (!line() || sscanf(reply, "LIST %d", &nr) != 1 || nr < 0 || nr > MAXFILES)
        return 0;
    for (int i = 0; i < nr; i++) {
        if (!line())
            return 0;
        char *name = strchr(reply, ' ');
        if (!name)
            return 0;
        *name++ = 0;
        if (!valid(name) || sscanf(reply, "%u", &remote[i].size) != 1 || remote[i].size > LIMIT)
            return 0;
        strcpy(remote[i].name, name);
    }
    DIR *d = opendir(".");
    if (!d)
        return 0;
    struct dirent *e;
    nl = 0;
    while (nl < MAXFILES && (e = readdir(d))) {
        struct stat st;
        if (!valid(e->d_name) || lstat(e->d_name, &st) || !safe(&st))
            continue;
        strcpy(local[nl].name, e->d_name);
        local[nl++].size = st.st_size;
    }
    closedir(d);
    qsort(local, nl, sizeof *local, compare);
    return 1;
}
static int copy(FILE *src, FILE *dest, unsigned size) {
    unsigned char block[4096];
    unsigned sent = 0;
    while (sent < size && !stopped) {
        unsigned n = size - sent < sizeof block ? size - sent : sizeof block;
        if (fread(block, 1, n, src) != n || fwrite(block, 1, n, dest) != n)
            return 0;
        sent += n;
        if (sent % 16384 == 0 || sent == size) {
            printf("\r  %u / %u bytes", sent, size);
            fflush(stdout);
        }
    }
    return !stopped && !fflush(dest);
}
static const char *transfer(int send, Entry *e) {
    struct stat st;
    if (send) {
        int file = open(e->name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
        if (file < 0)
            return "Cannot open local file.";
        FILE *src = fdopen(file, "r");
        if (!src) {
            close(file);
            return "Cannot read file.";
        }
        if (fstat(file, &st) || !safe(&st) || st.st_size != e->size) {
            fclose(src);
            return "Local file changed. Refresh first.";
        }
        fprintf(out, "PUT %u %s\n", e->size, e->name);
        if (!line()) {
            fclose(src);
            return NULL;
        }
        if (strcmp(reply, "READY")) {
            fclose(src);
            return "Mac already has this name. Nothing replaced.";
        }
        int ok = copy(src, out, e->size);
        fclose(src);
        if (!ok || !line())
            return NULL;
        return !strcmp(reply, "OK") ? "Sent to the Mac." : "Mac could not save file.";
    }
    if (!lstat(e->name, &st) || errno != ENOENT)
        return "Local name already exists. Nothing replaced.";
    strcpy(temp, ".incoming-XXXXXX");
    int file = mkstemp(temp);
    if (file < 0)
        return "Cannot create local file.";
    FILE *dst = fdopen(file, "w");
    if (!dst) {
        close(file);
        unlink(temp);
        return "Cannot write local file.";
    }
    fprintf(out, "GET %s\n", e->name);
    const char *msg = NULL;
    unsigned len;
    if (line()) {
        if (!strcmp(reply, "ERR"))
            msg = "Remote file unavailable.";
        else if (sscanf(reply, "DATA %u", &len) == 1 && len <= LIMIT && copy(in, dst, len)) {
            int ok = !fsync(file);
            if (fclose(dst))
                ok = 0;
            dst = NULL;
            msg = ok && !link(temp, e->name) ? "Saved to ~/lil-share."
                                             : "Could not save. No file replaced.";
        }
    }
    if (dst)
        fclose(dst);
    unlink(temp);
    return msg;
}
// A console inherited in nonblocking mode may have no input yet.
static int input(char *buf, int len) {
    while (!stopped) {
        if (fgets(buf, len, stdin))
            return 1;
        if (!ferror(stdin) || (errno != EAGAIN && errno != EINTR))
            return 0;
        clearerr(stdin);
        struct pollfd fd = {STDIN_FILENO, POLLIN, 0};
        if (poll(&fd, 1, -1) < 0 && errno != EINTR)
            return 0;
    }
    return 0;
}
int main(void) {
    const char *home = getenv("HOME");
    char path[512];
    if (snprintf(path, sizeof path, "%s/lil-share", home && *home ? home : "/root") >=
        (int)sizeof path)
        return 1;
    umask(077);
    if (mkdir(path, 0700) && errno != EEXIST) {
        perror(path);
        return 1;
    }
    int dir = open(path, O_DIRECTORY | O_RDONLY | O_NOFOLLOW);
    if (dir < 0 || fchdir(dir)) {
        perror(path);
        return 1;
    }
    close(dir);
    signal(SIGPIPE, SIG_IGN);
    struct sigaction sa = {0};
    sa.sa_handler = stop;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGHUP, &sa, NULL);
    printf(CLEAR "\n  " C "NETWORK FILES" R "    Connecting over SSH...\n");
    fflush(stdout);
    if (!connect_peer())
        return 1;
    const char *note = "";
    int page = 0, update = 1;
    while (!stopped) {
        if (update && !refresh()) {
            note = NULL;
            break;
        }
        update = 0;
        int count = nl > nr ? nl : nr;
        if (page * PAGE >= count)
            page = 0;
        printf(CLEAR "\n  " C "lil'Desk   /   NETWORK FILES" R
                     "       SSH     ~/lil-share on both computers        Page %d/%d\n\n",
               page + 1, count ? (count + PAGE - 1) / PAGE : 1);
        printf("  " Y "MAC    /    GET  (%d)\033[4;65HLOCAL    /    SEND  (%d)" R "\n\n", nr, nl);
        for (int i = page * PAGE; i < count && i < (page + 1) * PAGE; i++) {
            if (i < nr)
                printf("  " C "%3d" R "   %-40.40s %9u B", i + 1, remote[i].name, remote[i].size);
            if (i < nl)
                printf("\033[%d;65H" C "%3d" R "   %-40.40s %9u B", 6 + i % PAGE, i + 1,
                       local[i].name, local[i].size);
            puts("");
        }
        printf("\033[23;3H" C "g 1" R " get from Mac    " C "s 1" R
               " send to Mac    n/p pages    r refresh    q quit\n\n  Up to 256 files per side, 16 "
               "MiB each. Existing files are kept.\n\n  " Y "%s" R "\n\n  share > ",
               note);
        fflush(stdout);
        char cmd[96];
        if (!input(cmd, sizeof cmd) || cmd[0] == 'q')
            break;
        note = "";
        if (*cmd == 'r') {
            update = 1;
            continue;
        }
        if (*cmd == 'n') {
            page++;
            continue;
        }
        if (*cmd == 'p') {
            if (page)
                page--;
            continue;
        }
        int send = cmd[0] == 's';
        unsigned number;
        char extra;
        if ((!send && *cmd != 'g') || sscanf(cmd + 1, "%u %c", &number, &extra) != 1 || !number ||
            number > (unsigned)(send ? nl : nr)) {
            note = "Use g or s and a listed number.";
            continue;
        }
        Entry *e = (send ? local : remote) + number - 1;
        printf("  %s %s (%u bytes)?  y/N > ", send ? "Send" : "Get", e->name, e->size);
        fflush(stdout);
        if (!input(cmd, sizeof cmd) || (*cmd != 'y' && *cmd != 'Y'))
            continue;
        note = transfer(send, e);
        if (!note)
            break;
        update = 1;
    }
    if (!note && !stopped)
        puts("  Share unavailable or interrupted. Start userland/desk89/share-mac on the Mac.");
    fclose(out);
    fclose(in);
    if (!note)
        kill(pid, SIGTERM);
    while (waitpid(pid, NULL, 0) < 0 && errno == EINTR) {
    }
    if (!note && !stopped && isatty(0)) {
        char ack[16];
        printf("  Press Enter to leave Network Files. ");
        fflush(stdout);
        input(ack, sizeof ack);
        return 0;
    }
    return note || stopped ? 0 : 1;
}
