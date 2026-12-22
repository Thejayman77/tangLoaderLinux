// tangUX file manager. Plain ASCII, no curses or framebuffer required.
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/syscall.h>
#endif

#define USB "/mnt/usb"
#define MAXFILES 1024
#define ROWS 32
#define COLS 127
#define PAGE 24
typedef struct {
    char *name;
    int dir;
} Entry;
typedef struct {
    char path[PATH_MAX], names[32768];
    Entry list[MAXFILES];
    int count, pos, top, limited;
} Pane;
static Pane panes[2];
static int side;
static struct termios saved, raw;
static volatile sig_atomic_t stop;
static char status[COLS + 1], previous[ROWS][COLS + 1];
static const char *mode = "off";

static void note(const char *format, ...) {
    va_list ap;
    va_start(ap, format);
    vsnprintf(status, sizeof status, format, ap);
    va_end(ap);
}
static void interrupt(int sig) { stop = sig; }
static void normal(void) {
    tcsetattr(0, TCSANOW, &saved);
    printf("\033[?25h\033[H\033[2J");
    fflush(stdout);
}
static void screen(void) {
    tcsetattr(0, TCSANOW, &raw);
    memset(previous, 0, sizeof previous);
    printf("\033[?25l\033[H\033[2J");
}
// Apply styling after truncation and sanitizing, so filenames cannot
// introduce escape sequences or change the measured column widths.
static const char *cell_style(const char *s) {
    if (s[1] == '>') return "30;106";
    if (s[1] == '-') return "97;44";
    if (s[3] == '/') return "96";
    const char *ext = strrchr(s, '.');
    if (ext && (!strncasecmp(ext, ".zip ", 5) || !strncasecmp(ext, ".gz ", 4) ||
                !strncasecmp(ext, ".tgz ", 5) || !strncasecmp(ext, ".tar ", 5))) return "91";
    if (ext && (!strncasecmp(ext, ".lua ", 5) || !strncasecmp(ext, ".sh ", 4))) return "92";
    return "37";
}
static void paint(int y, const char *text) {
    printf("\033[%d;1H", y + 1);
    if (getenv("NO_COLOR")) {
        printf("%s\033[K", text);
    } else if (y >= 3 && y < 3 + PAGE && strlen(text) == COLS) {
        const char *right = text + 65;
        printf("\033[%sm%.62s\033[0;90m | \033[%sm%s\033[0m\033[K",
               cell_style(text), text, cell_style(right), right);
    } else {
        const char *style = y == 0 ? "97;44" : y == 1 ? "93" : y == 28 ? "96" :
                            y == 29 ? "93" : y == 30 ? "30;46" : y == 31 ? "97;44" : "90";
        printf("\033[%sm%s\033[K\033[0m", style, text);
    }
}
static void line(int y, const char *format, ...) {
    char text[COLS + 1];
    va_list ap;
    va_start(ap, format);
    vsnprintf(text, sizeof text, format, ap);
    va_end(ap);
    for (char *s = text; *s; ++s)
        if ((unsigned char)*s < 32 || (unsigned char)*s > 126)
            *s = '?';
    if (strcmp(previous[y], text)) {
        paint(y, text);
        strcpy(previous[y], text);
    }
}
static int join(char *out, const char *path, const char *name) {
    if (snprintf(out, PATH_MAX, "%s%s%s", path, strcmp(path, "/") ? "/" : "", name) >= PATH_MAX) {
        errno = ENAMETOOLONG;
        return -1;
    }
    return 0;
}
static int order(const void *a, const void *b) {
    const Entry *x = a, *y = b;
    if (x->dir != y->dir)
        return y->dir - x->dir;
    int r = strcasecmp(x->name, y->name);
    return r ? r : strcmp(x->name, y->name);
}
static void usbmode(void) {
    mode = "off";
    FILE *f = fopen("/proc/mounts", "r");
    if (!f)
        return;
    char buf[512];
    while (fgets(buf, sizeof buf, f)) {
        if (strncmp(buf, "/dev/tlusb", 10))
            continue;
        if (strstr(buf, " " USB " vfat ro,"))
            mode = "read only";
        if (strstr(buf, " " USB " vfat rw,"))
            mode = "writable";
    }
    fclose(f);
}
static int usbpath(const char *s) { return !strcmp(s, USB) || !strncmp(s, USB "/", sizeof USB); }
static int load(Pane *p, const char *path, const char *select) {
    if (usbpath(path) && !strcmp(mode, "off")) {
        note("USB is offline. Press m to mount read-only.");
        return -1;
    }
    DIR *d = opendir(path);
    if (!d) {
        note("%s: %s", strerror(errno), path);
        return -1;
    }
    if (p->path != path)
        strcpy(p->path, path);
    p->count = p->pos = p->top = p->limited = 0;
    if (strcmp(path, "/"))
        p->list[p->count++] = (Entry){"..", 1};
    int first = p->count;
    size_t used = 0;
    for (;;) {
        errno = 0;
        struct dirent *e = readdir(d);
        if (!e) {
            if (errno) {
                p->limited = 1;
                note("Directory read: %s", strerror(errno));
            }
            break;
        }
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, ".."))
            continue;
        size_t n = strlen(e->d_name) + 1;
        if (used + n > sizeof p->names || p->count == MAXFILES) {
            p->limited = 1;
            break;
        }
        char *name = memcpy(p->names + used, e->d_name, n);
        used += n;
        int dir = e->d_type == DT_DIR;
        if (e->d_type == DT_UNKNOWN) {
            struct stat st;
            dir = !fstatat(dirfd(d), name, &st, AT_SYMLINK_NOFOLLOW) && S_ISDIR(st.st_mode);
        }
        p->list[p->count++] = (Entry){name, dir};
    }
    closedir(d);
    qsort(p->list + first, p->count - first, sizeof(Entry), order);
    p->pos = p->count > first ? first : 0;
    if (select)
        for (int i = 0; i < p->count; i++)
            if (!strcmp(p->list[i].name, select))
                p->pos = i;
    return 0;
}
static const char *selected(Pane *p) { return p->count ? p->list[p->pos].name : ""; }
static void refresh(Pane *p) {
    char name[PATH_MAX];
    strcpy(name, selected(p));
    load(p, p->path, name);
}
static void draw(void) {
    char titles[2][80];
    line(0, " TANG FILES    /    %-84s USB  %-10s", "Two panes", mode);
    for (int i = 0; i < 2; i++) {
        Pane *p = &panes[i];
        if (p->pos < p->top)
            p->top = p->pos;
        if (p->pos >= p->top + PAGE)
            p->top = p->pos - PAGE + 1;
        size_t len = strlen(p->path);
        snprintf(titles[i], sizeof titles[i], "%s %s%.44s %4d/%-4d%s", side == i ? ">>" : "  ",
                 len > 44 ? "..." : "", len > 44 ? p->path + len - 44 : p->path,
                 p->count ? p->pos + 1 : 0, p->count, p->limited ? "+" : "");
    }
    line(1, "%-62s | %-62s", titles[0], titles[1]);
    line(2, "---------------------------------------------------------------+----------------------"
            "-----------------------------------------");
    for (int y = 0; y < PAGE; y++) {
        char cell[2][63] = {{0}};
        for (int i = 0; i < 2; i++) {
            Pane *p = &panes[i];
            int j = p->top + y;
            if (j >= p->count)
                continue;
            Entry e = p->list[j];
            snprintf(cell[i], 63, " %c %c %.54s%s", j == p->pos ? (i == side ? '>' : '-') : ' ',
                     e.dir ? '/' : ' ', e.name, strlen(e.name) > 54 ? "..." : "");
        }
        line(3 + y, "%-62s | %-62s", cell[0], cell[1]);
    }
    line(27, "---------------------------------------------------------------+---------------------"
             "------------------------------------------");
    Pane *p = &panes[side];
    line(28, " %s%s", p->limited ? "Partial list | " : "", selected(p));
    line(29, " %s", status);
    line(30, " Arrows Navigate   Tab Switch   Enter Open   Backspace Up   c Copy to other pane   n "
             "New folder   r Rename   d Delete");
    line(31, " m Mount USB (RO)   w Mount USB (RW)   e Eject   v View   a Nano   g Refresh   / "
             "Find   Home/End   q Quit");
    fflush(stdout);
}
enum { UP = 256, DOWN, LEFT, RIGHT, HOME, END };
static int byte(void) {
    unsigned char c;
    if (stop || read(0, &c, 1) != 1) {
        stop = 1;
        return -1;
    }
    return c;
}
static int key(void) {
    int c = byte();
    if (c != 27)
        return c;
    struct pollfd fd = {0, POLLIN, 0};
    if (poll(&fd, 1, 120) <= 0 || byte() != '[')
        return 27;
    c = byte();
    if (c == '3') {
        byte();
        return 27;
    }
    return c == 'A'   ? UP
           : c == 'B' ? DOWN
           : c == 'C' ? RIGHT
           : c == 'D' ? LEFT
           : c == 'H' ? HOME
           : c == 'F' ? END
                      : 27;
}
static int prompt(const char *label, char *value, size_t cap) {
    size_t n = 0;
    value[0] = 0;
    while (!stop) {
        line(29, " %s %s_", label, value);
        fflush(stdout);
        int k = key();
        if (k == 27 || k == 3)
            break;
        if (k == 13 || k == 10)
            return n > 0;
        if (k == 127 || k == 8) {
            if (n)
                n--;
        } else if (k >= 32 && k <= 126 && k != '/' && n + 1 < cap)
            value[n++] = k;
        value[n] = 0;
    }
    note("Cancelled");
    return 0;
}
static int confirm(const char *action, const char *name) {
    line(29, " %s?  y / N   %s", action, name);
    fflush(stdout);
    if (key() == 'y')
        return 1;
    note("Cancelled");
    return 0;
}
static int run(const char *prog, const char *arg, const char *extra) {
    normal();
    pid_t pid = fork();
    if (!pid) {
        execlp(prog, prog, arg, extra, (char *)NULL);
        _exit(127);
    }
    int r = 0;
    if (pid > 0)
        while (waitpid(pid, &r, 0) < 0) {
            if (errno != EINTR) {
                r = -1;
                break;
            }
        }
    screen();
    if (pid < 0 || r) {
        note("%s failed. Check the device or command.", prog);
        return -1;
    }
    return 0;
}
static void parent(Pane *p) {
    if (!strcmp(p->path, "/"))
        return;
    char path[PATH_MAX], name[PATH_MAX];
    strcpy(path, p->path);
    char *s = strrchr(path, '/');
    strcpy(name, s + 1);
    if (s == path)
        s++;
    *s = 0;
    load(p, path, name);
}
static int copyfile(const char *src, const char *dst) {
    int in = open(src, O_RDONLY | O_NOFOLLOW);
    if (in < 0)
        return -1;
    int out = open(dst, O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (out < 0) {
        int err = errno;
        close(in);
        errno = err;
        return -1;
    }
    char buf[8192];
    long long total = 0;
    int err = 0;
    for (;;) {
        ssize_t n = read(in, buf, sizeof buf);
        if (n <= 0) {
            if (n < 0)
                err = errno;
            break;
        }
        for (ssize_t i = 0; i < n;) {
            ssize_t w = write(out, buf + i, n - i);
            if (w <= 0) {
                err = w < 0 ? errno : EIO;
                break;
            }
            i += w;
        }
        if (err)
            break;
        total += n;
        line(29, " Copying  %lld bytes", total);
        fflush(stdout);
        if (stop) {
            err = EINTR;
            break;
        }
    }
    if (!err && fsync(out))
        err = errno;
    if (close(out) && !err)
        err = errno;
    close(in);
    if (err) {
        note("Copy failed: %s. Check partial destination.", strerror(err));
        return 1;
    }
    note("Copied %lld bytes to %s", total, dst);
    return 0;
}
static int rename_new(const char *a, const char *b) {
#ifdef __linux__
    return syscall(SYS_renameat2, AT_FDCWD, a, AT_FDCWD, b, 1);
#elif defined(__APPLE__)
    return renamex_np(a, b, RENAME_EXCL);
#else
    errno = ENOSYS;
    return -1;
#endif
}
static void device(int k) {
    if (k == 'e') {
        if (run("usb", "eject", NULL)) {
            usbmode();
            if (!strcmp(mode, "off")) {
                for (int i = 0; i < 2; i++)
                    if (usbpath(panes[i].path))
                        load(&panes[i], "/mnt", "usb");
            }
            note("Eject failed. Leave USB connected. Check usb status in the shell.");
            return;
        }
        usbmode();
        for (int i = 0; i < 2; i++)
            if (usbpath(panes[i].path))
                load(&panes[i], "/mnt", "usb");
        note("USB ejected");
        return;
    }
    if (k == 'w' && !confirm("Mount USB for writing", "Use e to eject before removing"))
        return;
    if (run("usb", "mount", k == 'w' ? "rw" : NULL)) {
        note("USB mount failed. Eject before changing mode. Check usb status in the shell.");
        return;
    }
    usbmode();
    side = 1;
    note("USB mounted %s", mode);
    load(&panes[1], USB, NULL);
}
static void action(int k) {
    Pane *p = &panes[side], *other = &panes[1 - side];
    char src[PATH_MAX], dst[PATH_MAX], name[100];
    const char *item = selected(p);
    struct stat st;
    status[0] = 0;
    switch (k) {
    case UP:
        if (p->pos)
            p->pos--;
        return;
    case DOWN:
        if (p->pos + 1 < p->count)
            p->pos++;
        return;
    case LEFT:
        side = 0;
        return;
    case RIGHT:
        side = 1;
        return;
    case HOME:
        p->pos = 0;
        return;
    case END:
        if (p->count)
            p->pos = p->count - 1;
        return;
    case 9:
        side = 1 - side;
        return;
    case 127:
    case 8:
        parent(p);
        return;
    case 'm':
    case 'e':
    case 'w':
        device(k);
        return;
    case 'g':
        usbmode();
        refresh(p);
        refresh(other);
        return;
    case '/':
        if (!prompt("Find prefix:", name, sizeof name))
            return;
        for (int i = 0; i < p->count; i++)
            if (!strncasecmp(p->list[i].name, name, strlen(name))) {
                p->pos = i;
                return;
            }
        note("No matching name");
        return;
    case 'n':
    case 'r':
        if (k == 'r' && (!*item || !strcmp(item, "..")))
            return;
        if (!prompt(k == 'n' ? "New folder:" : "Rename to:", name, sizeof name))
            return;
        if (!strcmp(name, ".") || !strcmp(name, "..")) {
            note("Invalid name");
            return;
        }
        if (join(dst, p->path, name))
            goto error;
        if (k == 'n') {
            if (mkdir(dst, 0755))
                goto error;
        } else {
            if (join(src, p->path, item))
                goto error;
            size_t len = strlen(src);
            if (!strncmp(other->path, src, len) && (!other->path[len] || other->path[len] == '/')) {
                note("Leave this folder in the other pane before renaming it.");
                return;
            }
            if (rename_new(src, dst))
                goto error;
        }
        load(p, p->path, name);
        if (!strcmp(p->path, other->path))
            refresh(other);
        return;
    }
    if (!*item)
        return;
    if (!strcmp(item, "..")) {
        if (k == 13 || k == 10)
            parent(p);
        return;
    }
    if (join(src, p->path, item))
        goto error;
    if (k == 13 || k == 10 || k == 'v' || k == 'a' || k == 'c' || k == 'd') {
        if (lstat(src, &st))
            goto error;
        if (k == 'd') {
            if (!strcmp(src, other->path)) {
                note("Folder open in the other pane");
                return;
            }
            if (!confirm("Delete permanently", item))
                return;
            if (S_ISDIR(st.st_mode) ? rmdir(src) : unlink(src))
                goto error;
            refresh(p);
            if (!strcmp(p->path, other->path))
                refresh(other);
            return;
        }
        if (S_ISDIR(st.st_mode) && (k == 13 || k == 10)) {
            load(p, src, NULL);
            return;
        }
        if (!S_ISREG(st.st_mode)) {
            note("Select a regular file");
            return;
        }
        if (k == 'c') {
            if (join(dst, other->path, item))
                goto error;
            if (!confirm("Copy to other pane", item))
                return;
            int rc = copyfile(src, dst);
            if (rc < 0)
                goto error;
            if (!rc)
                load(other, other->path, item);
        } else {
            run(k == 'a' ? "nano" : "less", src, NULL);
            if (k == 'a')
                refresh(p);
        }
    }
    return;
error:
    note("%s", strerror(errno));
}
int main(int argc, char **argv) {
    struct winsize ws = {0};
    if (tcgetattr(0, &saved) || !isatty(1)) {
        fprintf(stderr, "Use an interactive terminal.\n");
        return 1;
    }
    if (!ioctl(0, TIOCGWINSZ, &ws) &&
        ((ws.ws_col && ws.ws_col < 128) || (ws.ws_row && ws.ws_row < 32))) {
        fprintf(stderr, "Files needs 128 columns and 32 rows.\n");
        return 1;
    }
    char left[PATH_MAX], right[PATH_MAX];
    usbmode();
    if (!realpath(argc > 1 ? argv[1] : ".", left) || !realpath(argc > 2              ? argv[2]
                                                               : strcmp(mode, "off") ? USB
                                                                                     : "/mnt",
                                                               right)) {
        perror("Opening panes");
        return 1;
    }
    // Keep our process off the removable filesystem, even while browsing it.
    if (chdir("/") || load(&panes[0], left, NULL) || load(&panes[1], right, NULL)) {
        fprintf(stderr, "Cannot open panes: %s\n", status);
        return 1;
    }
    struct sigaction sa = {0};
    sa.sa_handler = interrupt;
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGHUP, &sa, NULL);
    sigaction(SIGINT, &sa, NULL);
    raw = saved;
    raw.c_lflag &= ~(ICANON | ECHO | ISIG | IEXTEN);
    raw.c_iflag &= ~(ICRNL | IXON);
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    screen();
    note("m mounts USB in the right pane. Copies never replace existing files.");
    while (!stop) {
        draw();
        int k = key();
        if (k == 'q' || k == 3 || stop)
            break;
        action(k);
    }
    normal();
    if (strcmp(mode, "off"))
        printf("USB still mounted (%s). Run usb eject before removal.\n", mode);
    return 0;
}
