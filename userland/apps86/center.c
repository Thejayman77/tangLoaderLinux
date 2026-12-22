#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#ifndef BIN
#define BIN "/usr/tl59/"
#endif
#define R "\033[0m"
#define C "\033[96m"
#define Y "\033[93m"
#define G "\033[92m"
#define CLEAR R "\033[H\033[2J"
#define PAGE 18
typedef struct {
    char name[32], version[24], state[16], desc[160];
} App;
static App apps[128];
static int count, pos, tty;
static struct termios normal;
static volatile sig_atomic_t stop;
static void quit(int sig) {
    (void)sig;
    stop = 1;
}
static void mode(int editing) {
    if (!tty)
        return;
    struct termios t = normal;
    if (editing) {
        t.c_lflag &= ~(ICANON | ECHO);
        t.c_cc[VMIN] = 1;
        t.c_cc[VTIME] = 0;
    }
    tcsetattr(0, TCSANOW, &t);
}
static void reset(void) {
    mode(0);
    printf(R "\033[?25h\033[32;1H\033[K\n");
}
// Invoke pkg directly so descriptions and package names never become shell commands.
static pid_t child;
static int finish(FILE *stream) {
    if (stream)
        fclose(stream);
    int status;
    while (waitpid(child, &status, 0) < 0)
        if (errno != EINTR)
            return -1;
    return status;
}
static FILE *package(const char *action, const char *name) {
    int ends[2];
    if (pipe(ends))
        return NULL;
    child = fork();
    if (!child) {
        close(ends[0]);
        dup2(ends[1], 1);
        dup2(ends[1], 2);
        close(ends[1]);
        execl(BIN "pkg", "pkg", action, name, (char *)NULL);
        perror("pkg");
        _exit(127);
    }
    close(ends[1]);
    if (child < 0) {
        close(ends[0]);
        return NULL;
    }
    FILE *f = fdopen(ends[0], "r");
    if (!f) {
        close(ends[0]);
        finish(NULL);
    }
    return f;
}
static int load(void) {
    FILE *f = package("list", NULL);
    if (!f)
        return 0;
    char buf[384];
    count = 0;
    while (fgets(buf, sizeof buf, f)) {
        if (count >= 128)
            continue;
        App *a = &apps[count];
        if (sscanf(buf, "%31s %23s %15s %159[^\n]", a->name, a->version, a->state, a->desc) == 4 &&
            strspn(a->name, "abcdefghijklmnopqrstuvwxyz0123456789_-") == strlen(a->name))
            count++;
    }
    if (pos >= count)
        pos = 0;
    return finish(f) == 0 && count;
}
static int state(App *a, const char *s) { return !strcmp(a->state, s); }
static void row(int i) {
    App *a = &apps[i];
    printf("\033[%d;1H\033[K  %s%s  %-15.15s" R " %-11.11s  %s%-11s" R "  %.78s", 6 + i % PAGE,
           i == pos ? Y : C, i == pos ? ">" : " ", a->name, a->version,
           state(a, "installed")   ? G
           : state(a, "available") ? Y
           : state(a, "system")    ? C
                                   : "\033[91m",
           a->state, a->desc);
}
static void show(void) {
    printf(CLEAR "\033[?25l\033[2;3H" C "tangUX" R
                 "   /   APPLICATION CENTER                                  " C "SD catalog" R
                 "    %d packages"
                 "\033[4;6H" C "COMMAND         VERSION      STATUS       DESCRIPTION" R,
           count);
    for (int i = pos / PAGE * PAGE; i < count && i < (pos / PAGE + 1) * PAGE; i++)
        row(i);
}
static void details(const char *msg) {
    App *a = &apps[pos];
    printf("\033[25;3H\033[K" Y "%s" R "   %s\033[27;3H\033[K" C "Up/Down" R " choose    " C "F" R
           " refresh    " C "Q" R " quit      ",
           a->name, a->desc);
    if (state(a, "available"))
        printf(Y "I" R " install from SD");
    if (state(a, "installed"))
        printf(Y "Enter" R " run    " Y "V" R " verify    " Y "U" R " update    " Y "R" R
                 " remove");
    if (state(a, "system"))
        printf(Y "V" R " verify    Protected system command");
    printf("\033[29;3H\033[K" Y "%.120s" R, msg);
    fflush(stdout);
}
static int key(void) {
    unsigned char c;
    if (stop || read(0, &c, 1) != 1)
        return -1;
    if (c == 27) {
        if (read(0, &c, 1) != 1 || c != '[' || read(0, &c, 1) != 1)
            return 0;
        return c == 'A' ? 'k' : c == 'B' ? 'j' : 0;
    }
    return c >= 'A' && c <= 'Z' ? c + 32 : c;
}
static void run(App *a) {
    char path[96];
    snprintf(path, sizeof path, BIN "%s", a->name);
    mode(0);
    printf(CLEAR "\033[?25h");
    fflush(stdout);
    pid_t pid = fork();
    if (!pid) {
        execl(path, path, (char *)NULL);
        perror(path);
        _exit(1);
    }
    if (pid > 0) {
        int status;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
    } else
        perror("launch");
    mode(1);
    printf("\n" C "Press any key to return to Application Center" R);
    fflush(stdout);
    key();
}
int main(void) {
    tty = tcgetattr(0, &normal) == 0;
    struct sigaction sa = {0};
    sa.sa_handler = quit;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGHUP, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    atexit(reset);
    mode(1);
    char msg[192] = "";
    int refresh = 1;
    while (!stop) {
        if (refresh) {
            printf(CLEAR "\n  Reading SD catalog...");
            fflush(stdout);
            if (!load()) {
                puts(" Catalog unavailable.");
                return 1;
            }
            show();
            refresh = 0;
        }
        details(msg);
        msg[0] = 0;
        int c = key();
        if (c < 0 || c == 'q')
            break;
        if (c == 'f') {
            refresh = 1;
            continue;
        }
        if (c == 'j' || c == 'k') {
            int old = pos;
            pos = (pos + count + (c == 'j' ? 1 : -1)) % count;
            if (old / PAGE != pos / PAGE)
                show();
            else {
                row(old);
                row(pos);
            }
            continue;
        }
        App *a = &apps[pos];
        int installed = state(a, "installed");
        if ((c == '\r' || c == '\n') && installed) {
            run(a);
            refresh = 1;
            continue;
        }
        const char *action = c == 'i' && state(a, "available")               ? "install"
                             : c == 'v' && (installed || state(a, "system")) ? "verify"
                             : c == 'u' && installed                         ? "update"
                             : c == 'r' && installed                         ? "remove"
                                                                             : NULL;
        if (!action)
            continue;
        if (c == 'r' || c == 'u') {
            snprintf(msg, sizeof msg, "%s %s? %s Y to confirm, any other key cancels.",
                     c == 'r' ? "Remove" : "Update", a->name,
                     c == 'r' ? "Its loader shortcut may stop working." : "");
            details(msg);
            msg[0] = 0;
            if (key() != 'y')
                continue;
        }
        details("Working on SD...");
        FILE *f = package(action, a->name);
        if (!f) {
            strcpy(msg, "Could not start pkg.");
            continue;
        }
        char line[192];
        while (fgets(line, sizeof line, f))
            strcpy(msg, line);
        int rc = finish(f);
        msg[strcspn(msg, "\r\n")] = 0;
        if (!*msg)
            strcpy(msg, rc ? "Package operation failed." : "Done.");
        refresh = !rc && (c == 'i' || c == 'r' || c == 'u');
    }
    return 0;
}
