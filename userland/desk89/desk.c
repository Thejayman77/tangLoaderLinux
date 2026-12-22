// Single foreground application. The desktop owns the console between runs.
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#ifndef BIN
#define BIN "/usr/tl59/"
#endif
#define RESET "\033[0m"
#define CY "\033[96m"
#define YL "\033[93m"
#define GN "\033[92m"
#define BLUE "\033[44;97m"
#define AT(y, x) printf("\033[%d;%dH", y, x)
#define COUNT(a) ((int)(sizeof(a) / sizeof((a)[0])))
enum { FILES, NET, CODE, GAMES, SYS };
static const char *tabs[] = {"Files", "Internet", "Workshop", "Games", "System"};
typedef struct {
    int tab;
    char hot;
    const char *title, *cmd, *detail, *hint;
    int pause;
} Item;
static const Item items[] = {
    {FILES, 'f', "Tang Files", "fm", "Browse local storage and USB side by side.",
     "Tab changes panes. Press q to leave.", 0},
    {FILES, 's', "Network Files", "share", "Exchange files with your paired computer.",
     "Choose a file by number. No overwrites.", 0},
    {FILES, 'e', "Code Desk", "edit", "Write a note or edit a Lua program.",
     "Use e to open Nano and Ctrl+X to return.", 0},
    {NET, 'w', "Web Browser", "web", "Read web pages in plain text.",
     "Type g followed by a web address.", 0},
    {NET, 'i', "IRC Chat", "irc", "Find a channel or catch up with friends.",
     "Use /channels to browse and /quit to leave.", 0},
    {NET, 'b', "BBS Terminal", "bbs", "Visit a bulletin board or play a door game.",
     "Ctrl+] hangs up. Telnet is unencrypted.", 0},
    {NET, 'n', "Usenet Reader", "news", "Follow a discussion or explore the archives.",
     "Try /amiga or open a group and press *.", 0},
    {CODE, 'l', "Lua Lab", "lab", "Experiment at an interactive Lua prompt.",
     "Try hello() or mandel(). Ctrl+D returns.", 0},
    {CODE, 'e', "Code Desk", "edit", "Edit, check and run a Lua program.",
     "Press c to check the current file.", 0},
    {CODE, 'm', "Mandelbrot", "mandel", "Plot a fractal using text characters.",
     "Install mandel in Application Center.", 1},
    {GAMES, 'd', "Lantern Vault", "vault", "Collect three relics and reach the stairs.",
     "Use WASD to move. Watch your lamp.", 0},
    {GAMES, 't', "Starhaul", "haul", "Trade cargo between four outposts.",
     "Grow your balance before the last jump.", 0},
    {GAMES, 'p', "Spark", "spark", "Turn on every light on the grid.",
     "Type B2 to flip a cross, u to undo.", 0},
    {GAMES, 'g', "Guess", "guess", "Find the hidden number from 1 to 100.",
     "Install guess in Application Center.", 1},
    {GAMES, 'v', "Life", "life", "Watch a colony grow for 60 generations.",
     "Conway's cellular automaton.", 1},
    {SYS, 'a', "Application Center", "center", "Manage the packages on your SD card.",
     "Install, run, verify, update or remove.", 0},
    {SYS, 'u', "System Monitor", "pulse", "Watch CPU, memory and network activity.",
     "Press q to leave the monitor.", 0},
    {SYS, 'c', "Calendar", "cal", "View the current month.", "Dates use the system clock.", 1},
    {SYS, 'y', "System Info", "sysinfo", "Check uptime, memory and mounted disks.",
     "A snapshot of this machine.", 1},
    {SYS, 'h', "Shell", "sh", "Open a Linux command prompt.",
     "Type exit or press Ctrl+D to return.", 0}};
static int tab, sel[COUNT(tabs)], recent[4] = {-1, -1, -1, -1}, tty;
static volatile sig_atomic_t stop;
static struct termios orig;
static void signal_quit(int sig) {
    (void)sig;
    stop = 1;
}
static void terminal(int active) {
    if (tty) {
        struct termios t = orig;
        if (active) {
            t.c_lflag &= ~(ECHO | ICANON);
            t.c_cc[VMIN] = 1;
            t.c_cc[VTIME] = 0;
        }
        tcsetattr(0, TCSANOW, &t);
    }
    printf(RESET "\033[H\033[2J\033[?25%c", active ? 'l' : 'h');
    fflush(stdout);
}
static int nth(int t, int n) {
    for (int i = 0; i < COUNT(items); i++)
        if (items[i].tab == t && !n--)
            return i;
    return -1;
}
static int installed(int i) {
    char path[96];
    snprintf(path, sizeof path, BIN "%s", items[i].cmd);
    return access(path, X_OK) == 0;
}
static void clockline(void) {
    time_t now = time(NULL);
    char out[40] = "Clock unavailable";
    struct tm *tm = gmtime(&now);
    if (tm)
        strftime(out, sizeof out, "%a %d %b   %H:%M UTC", tm);
    AT(2, 99);
    printf(CY "%s" RESET, out);
    fflush(stdout);
}
static void draw(const char *msg) {
    AT(2, 4);
    printf(CY "lil'" YL "Desk" RESET "    /    tangUX");
    AT(4, 3);
    printf(BLUE "  ");
    for (int t = 0; t < COUNT(tabs); t++)
        printf("%s %d  %-12s " BLUE, t == tab ? "\033[40;93m" : BLUE, t + 1, tabs[t]);
    printf("                             " RESET);
    AT(6, 5);
    printf(CY "+--- %-24s ------+" RESET, tabs[tab]);
    int i, j;
    for (j = 0; (i = nth(tab, j)) >= 0; j++) {
        AT(7 + j, 5);
        printf(CY "|" RESET "%s %c  %c  %-21s %4s  " RESET CY "|" RESET, j == sel[tab] ? BLUE : "",
               j == sel[tab] ? '>' : ' ', items[i].hot, items[i].title, installed(i) ? "" : "[SD]");
    }
    AT(7 + j, 5);
    printf(CY "+-----------------------------------+" RESET);
    i = nth(tab, sel[tab]);
    const Item *a = items + i;
    AT(7, 48);
    printf(YL "%s" RESET "    /    %s", a->title, a->cmd);
    AT(9, 48);
    printf("%s", a->detail);
    AT(11, 48);
    printf(CY "%s" RESET, a->hint);
    if (!installed(i)) {
        AT(13, 48);
        printf(YL "Not installed. Press a for Application Center." RESET);
    }
    AT(17, 5);
    printf(CY "RECENT" RESET);
    for (int k = 0; k < 4; k++)
        if (recent[k] >= 0) {
            AT(19 + k, 6);
            printf(YL "%c" RESET "   %s", items[recent[k]].hot, items[recent[k]].title);
        }
    if (recent[0] < 0) {
        AT(19, 6);
        printf("Your last four apps appear here.");
    }
    AT(17, 48);
    printf(CY "THIS COMPUTER" RESET);
    struct statvfs v;
    if (!statvfs("/", &v)) {
        AT(19, 48);
        printf("Root disk   " GN "%llu MiB free" RESET,
               (unsigned long long)v.f_bavail * v.f_frsize / 1048576);
    }
    FILE *f = fopen("/proc/meminfo", "r");
    if (f) {
        char row[100];
        unsigned ram;
        while (fgets(row, sizeof row, f))
            if (sscanf(row, "MemAvailable: %u", &ram) == 1) {
                AT(20, 48);
                printf("Memory      " GN "%u KiB available" RESET, ram);
                break;
            }
        fclose(f);
    }
    AT(22, 48);
    printf("Open a program and quit it to return here.");
    AT(26, 5);
    printf(YL "%.110s" RESET, msg);
    AT(28, 3);
    printf(BLUE "  Left/Right or Tab   Menu     Up/Down   Choose     Enter   Open     Letter   "
                "Shortcut     a   Apps     q   Exit       " RESET);
    AT(30, 5);
    printf(CY "1-5" RESET " switch menus     " CY "f" RESET " files     " CY "w" RESET
              " web     " CY "n" RESET " news     " CY "h" RESET " shell     " CY "d" RESET
              " dungeon     " CY "t" RESET " trade");
    clockline();
}
static int key(void) {
    unsigned char c;
    if (read(0, &c, 1) != 1)
        return -1;
    if (c != 27)
        return c;
    struct pollfd in = {0, POLLIN, 0};
    if (poll(&in, 1, 160) <= 0 || read(0, &c, 1) != 1 || (c != '[' && c != 'O'))
        return 0;
    do {
        if (poll(&in, 1, 160) <= 0 || read(0, &c, 1) != 1)
            return 0;
    } while (c < 64);
    return c >= 'A' && c <= 'D' ? 256 + c : 0;
}
static const char *launch(int i) {
    if (!installed(i))
        return "Unavailable. Install it with Application Center (a).";
    const Item *a = items + i;
    char path[96];
    snprintf(path, sizeof path, BIN "%s", a->cmd);
    terminal(0);
    pid_t pid = fork();
    if (!pid) {
        signal(SIGINT, SIG_DFL);
        execl(path, a->cmd, (char *)NULL);
        perror(path);
        _exit(127);
    }
    int status = -1;
    if (pid > 0) {
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
        int j = 0;
        while (j < 3 && recent[j] != i)
            j++;
        while (j > 0) {
            recent[j] = recent[j - 1];
            j--;
        }
        recent[0] = i;
    }
    if (!stop && tty && (a->pause || status)) {
        printf("\n" CY "Press Enter to return to lil'Desk." RESET);
        fflush(stdout);
        char ch;
        while (read(0, &ch, 1) == 1 && ch != '\n') {
        }
    }
    terminal(1);
    return status ? "Program ended early." : "";
}
int main(void) {
    if (getenv("LIL_DESK")) {
        puts("Already in lil'Desk. Exit the current app to return.");
        return 0;
    }
    setenv("LIL_DESK", "1", 1);
    tty = tcgetattr(0, &orig) == 0;
    struct sigaction sa = {0};
    sa.sa_handler = signal_quit;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGHUP, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    signal(SIGINT, SIG_IGN);
    terminal(1);
    const char *msg = "";
    while (!stop) {
        printf("\033[H\033[2J");
        draw(msg);
        msg = "";
        struct pollfd in = {0, POLLIN, 0};
        while (!stop && poll(&in, 1, 10000) == 0)
            clockline();
        if (stop)
            break;
        int c = key();
        if (c >= 'A' && c <= 'Z')
            c += 32;
        if (c < 0 || c == 'q')
            break;
        if (c == '\t' || c == 256 + 'C')
            tab = (tab + 1) % COUNT(tabs);
        else if (c == 256 + 'D')
            tab = (tab + COUNT(tabs) - 1) % COUNT(tabs);
        else if (c >= '1' && c <= '5')
            tab = c - '1';
        else if (c == 256 + 'A' || c == 256 + 'B') {
            int n = 0;
            while (nth(tab, n) >= 0)
                n++;
            sel[tab] = (sel[tab] + n + (c == 256 + 'A' ? -1 : 1)) % n;
        } else {
            int i = -1;
            if (c == '\r' || c == '\n')
                i = nth(tab, sel[tab]);
            else
                for (int k = 0; k < COUNT(items); k++)
                    if (items[k].hot == c) {
                        i = k;
                        if (items[k].tab == tab)
                            break;
                    }
            if (i >= 0)
                msg = launch(i);
        }
    }
    terminal(0);
    return 0;
}
