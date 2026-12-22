// Telnet terminal with a bounded ANSI screen. Remote bytes never go straight to the console.
#define _DEFAULT_SOURCE
#include <netdb.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <termios.h>
#include <unistd.h>
#define R "\033[0m"
#define CLEAR R "\033[H\033[2J"
#define C "\033[96m"
#define Y "\033[93m"
enum { W = 80, H = 25, N = W * H };
typedef unsigned char Byte;
typedef struct {
    Byte ch, fg, bg;
} Cell;
static Cell screen[N];
static int fd = -1, x, y, sx, sy, fg, bg, bold, reverse, wrap, visible, changed[H];
static int esc, args[16], idx, priv, neg, option, sub, first;
static volatile sig_atomic_t done;
static struct termios normal;
static void stop(int sig) {
    (void)sig;
    done = 1;
}
static void sendbuf(const void *s, int len) {
    const Byte *p = s;
    while (len && !done) {
        int k = write(fd, p, len);
        if (k <= 0) {
            done = 1;
            return;
        }
        len -= k;
        p += k;
    }
}
static Cell cell(Byte ch) {
    int a = fg | (bold ? 8 : 0);
    return (Cell){ch, reverse ? bg : a, reverse ? a : bg};
}
static void erase(int start, int end) {
    for (int i = start; i < end; i++) {
        screen[i] = cell(' ');
        changed[i / W] = 1;
    }
}
static void reset(void) {
    x = y = sx = sy = bg = bold = reverse = wrap = esc = neg = 0;
    visible = 1;
    fg = 7;
    erase(0, N);
}
static void down(void) {
    wrap = 0;
    if (y < H - 1) {
        y++;
        return;
    }
    memmove(screen, screen + W, (N - W) * sizeof(Cell));
    erase(N - W, N);
    for (int i = 0; i < H; i++)
        changed[i] = 1;
}
static void draw(void) {
    printf("\033[?25l");
    int a = -1, b = -1;
    for (int i = 0; i < H; i++)
        if (changed[i]) {
            changed[i] = 0;
            printf("\033[%d;25H", i + 4);
            for (int j = 0; j < W; j++) {
                Cell c = screen[i * W + j];
                if (a != c.fg || b != c.bg) {
                    a = c.fg;
                    b = c.bg;
                    printf("\033[%d;%dm", (a < 8 ? 30 : 90) + (a & 7),
                           (b < 8 ? 40 : 100) + (b & 7));
                }
                putchar(c.ch);
            }
        }
    printf(R "\033[%d;%dH%s", y + 4, x + 25, visible ? "\033[?25h" : "");
    fflush(stdout);
}
static int clamp(int v, int n) { return v < 0 ? 0 : v >= n ? n - 1 : v; }
static void csi(int op) {
    int m = args[0], n = m ? m : 1, p = y * W + x;
    if (priv) {
        if (m == 25 && (op == 'h' || op == 'l'))
            visible = op == 'h';
        return;
    }
    if (op == 'm') {
        for (int i = 0; i <= idx; i++) {
            int v = args[i];
            if (!v) {
                fg = 7;
                bg = bold = reverse = 0;
            } else if (v == 1 || v == 22)
                bold = v == 1;
            else if (v == 7 || v == 27)
                reverse = v == 7;
            else if (v >= 30 && v < 38)
                fg = v - 30;
            else if (v >= 40 && v < 48)
                bg = v - 40;
            else if (v >= 90 && v < 98)
                fg = v - 90 + 8;
            else if (v >= 100 && v < 108)
                bg = v - 100 + 8;
            else if (v == 39)
                fg = 7;
            else if (v == 49)
                bg = 0;
        }
        return;
    }
    wrap = 0;
    switch (op) {
    case 'A':
        y -= n;
        break;
    case 'B':
        y += n;
        break;
    case 'C':
        x += n;
        break;
    case 'D':
        x -= n;
        break;
    case 'H':
    case 'f':
        y = n - 1;
        x = args[1] - 1;
        break;
    case 'G':
        x = n - 1;
        break;
    case 'd':
        y = n - 1;
        break;
    case 's':
        sx = x;
        sy = y;
        break;
    case 'u':
        x = sx;
        y = sy;
        break;
    case 'J':
        erase(m == 0 ? p : 0, m == 1 ? p + 1 : N);
        break;
    case 'K':
        erase(m == 0 ? p : y * W, m == 1 ? p + 1 : (y + 1) * W);
        break;
    case 'X':
        erase(p, p + n > (y + 1) * W ? (y + 1) * W : p + n);
        break;
    case 'n':
        if (m == 6) {
            char buf[32];
            int len = snprintf(buf, sizeof buf, "\033[%d;%dR", y + 1, x + 1);
            sendbuf(buf, len);
        }
        break;
    }
    x = clamp(x, W);
    y = clamp(y, H);
}
static Byte glyph(Byte c) {
    if (c < 128)
        return c;
    if (c == 179 || c == 186)
        return '|';
    if (c == 196 || c == 205)
        return c == 196 ? '-' : '=';
    if (c >= 176 && c <= 178)
        return ".:#"[c - 176];
    if (c >= 180 && c <= 218)
        return '+';
    if (c >= 219 && c <= 223)
        return '#';
    return c == 255 ? ' ' : '?';
}
static void ansi(Byte c) {
    if (esc == 3 || esc == 4) {
        esc = (c == 7 || (esc == 4 && c == '\\')) ? 0 : c == 27 ? 4 : 3;
        return;
    }
    if (c == 27) {
        esc = 1;
        return;
    }
    if (esc == 1) {
        esc = 0;
        if (c == '[') {
            esc = 2;
            idx = priv = 0;
            memset(args, 0, sizeof args);
        } else if (c == ']' || c == 'P')
            esc = 3;
        else if (c == '7')
            csi('s');
        else if (c == '8')
            csi('u');
        else if (c == 'c')
            reset();
        return;
    }
    if (esc == 2) {
        if (c >= '0' && c <= '9') {
            if (args[idx] < 1000)
                args[idx] = args[idx] * 10 + (c - '0');
        } else if (c == ';') {
            if (idx < 15)
                idx++;
        } else if (c == '?')
            priv = 1;
        else if (c >= 64) {
            esc = 0;
            csi(c);
        }
        return;
    }
    if (c == '\r') {
        x = wrap = 0;
        return;
    }
    if (c == '\n') {
        down();
        return;
    }
    if (c == 8) {
        if (x)
            x--;
        wrap = 0;
        return;
    }
    if (c == 9) {
        x = clamp((x / 8 + 1) * 8, W);
        wrap = 0;
        return;
    }
    if (c == 12) {
        x = y = wrap = 0;
        erase(0, N);
        return;
    }
    if (c < 32 || c == 127)
        return;
    if (wrap) {
        x = 0;
        down();
    }
    Cell out = cell(glyph(c));
    if (c == 219) {
        out.ch = ' ';
        out.bg = out.fg;
    }
    screen[y * W + x] = out;
    changed[y] = 1;
    if (x == W - 1)
        wrap = 1;
    else
        x++;
}
// IAC negotiation, including terminal type and window size.
static void receive(Byte c) {
    if (!neg) {
        if (c == 255)
            neg = 1;
        else
            ansi(c);
        return;
    }
    if (neg == 1) {
        neg = 0;
        if (c == 255)
            ansi(c);
        else if (c == 250)
            neg = 3;
        else if (c >= 251 && c <= 254) {
            neg = 2;
            option = c;
        }
        return;
    }
    if (neg == 2) {
        neg = 0;
        if (option == 252 || option == 254)
            return;
        int yes =
            option == 253 ? (c == 24 || c == 31 || c == 3 || c == 0) : (c == 1 || c == 3 || c == 0);
        Byte reply[] = {255, option == 253 ? (yes ? 251 : 252) : (yes ? 253 : 254), c};
        sendbuf(reply, 3);
        if (option == 253 && c == 31) {
            Byte size[] = {255, 250, 31, 0, W, 0, H, 255, 240};
            sendbuf(size, sizeof size);
        }
        return;
    }
    if (neg == 3) {
        sub = c;
        first = -1;
        neg = 4;
        return;
    }
    if (neg == 4) {
        if (c == 255)
            neg = 5;
        else if (first < 0)
            first = c;
        return;
    }
    if (c == 240) {
        if (sub == 24 && first == 1) {
            Byte type[] = {255, 250, 24, 0, 'A', 'N', 'S', 'I', 255, 240};
            sendbuf(type, sizeof type);
        }
        neg = 0;
    } else
        neg = 4;
}
static int dial(char *host, char *port) {
    struct addrinfo hints = {0}, *list = NULL;
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, port, &hints, &list))
        return -1;
    int s = -1;
    for (struct addrinfo *a = list; a && !done; a = a->ai_next) {
        s = socket(a->ai_family, a->ai_socktype, 0);
        if (s < 0)
            continue;
        struct timeval t = {.tv_sec = 12};
        if (!setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &t, sizeof t) &&
            !connect(s, a->ai_addr, a->ai_addrlen))
            break;
        close(s);
        s = -1;
    }
    freeaddrinfo(list);
    return s;
}
static void session(char *host, char *port) {
    struct termios raw = normal;
    cfmakeraw(&raw);
    if (tcsetattr(0, TCSAFLUSH, &raw))
        return;
    printf(CLEAR "\033[2;25H" C "BBS  /  " R "%.48s  %s\033[30;25H" Y "Ctrl+] " R
                 "hang up     ANSI 80x25     Telnet / unencrypted",
           host, port);
    reset();
    draw();
    while (!done) {
        struct pollfd f[] = {{fd, POLLIN, 0}, {0, POLLIN, 0}};
        if (poll(f, 2, -1) < 0)
            break;
        Byte data[2048];
        if (f[0].revents) {
            int len = read(fd, data, sizeof data);
            if (len <= 0)
                break;
            for (int i = 0; i < len && !done; i++)
                receive(data[i]);
            draw();
        }
        if (f[1].revents) {
            int len = read(0, data, sizeof data);
            if (len <= 0)
                break;
            for (int i = 0; i < len; i++) {
                Byte c = data[i];
                if (c == 29)
                    goto out;
                if (c == 127)
                    c = 8;
                sendbuf(&c, 1);
                if (c == 255)
                    sendbuf(&c, 1);
            }
        }
    }
out:
    tcsetattr(0, TCSAFLUSH, &normal);
    printf(R "\033[?25h\033[31;1H\n");
    fflush(stdout);
}
#include "phonebook.h"
int main(void) {
    load_book();
    char buf[310];
    const char *note = "";
    setbuf(stdin, NULL);
    signal(SIGPIPE, SIG_IGN);
    struct sigaction sa = {0};
    sa.sa_handler = stop;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGHUP, &sa, NULL);
    while (!done) {
        directory(note);
        if (!fgets(buf, sizeof buf, stdin) || done)
            break;
        if (!strchr(buf, '\n')) {
            int ch;
            while ((ch = getchar()) != EOF && ch != '\n') {
            }
            note = "Address too long.";
            continue;
        }
        buf[strcspn(buf, "\r\n")] = 0;
        int choice = choose(buf, &note);
        if (choice < 0)
            break;
        if (!choice)
            continue;
        char *port = strchr(buf, ':');
        *port++ = 0;
        if (tcgetattr(0, &normal))
            return 1;
        printf("  Connecting to %s...\n", buf);
        fflush(stdout);
        fd = dial(buf, port);
        if (fd < 0) {
            note = "Could not connect.";
            continue;
        }
        session(buf, port);
        close(fd);
        note = "Disconnected.";
    }
    return 0;
}
