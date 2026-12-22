// Single-channel IRC. Only explicitly selected plain connections bypass TLS.
#ifndef IRC_TEST
#include "../tls/secure_stream.h"
#else
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#endif
#include <ctype.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <strings.h>
#include <termios.h>

#define CY "\033[96m"
#define KEY "\033[93m"
#define END "\033[0m"
#define CLEAR END "\033[H\033[2J"
enum { SAVED = 12, LIMIT = 100, PAGE = 10, ROOM = 64 };
typedef struct {
    char host[254], channel[ROOM], port[6];
    bool plain;
} Favorite;
static const char *const presets[] = {"irc.libera.chat", "irc.oftc.net", "irc.tilde.chat",
                                      "irc://irc.undernet.org"};
enum { PRESETS = sizeof presets / sizeof presets[0] };
static Favorite saved[SAVED], server;
static int nsaved;
static char nick[32], room[ROOM], joining[ROOM];
static bool registered, can_filter, listing, browsing = true, started_list;
static char search[64];
static time_t requested;
typedef struct {
    char name[ROOM], topic[64];
    unsigned users;
} Channel;
static Channel rooms[LIMIT];
static int count, page, seen;
#ifdef IRC_TEST
static char last_sent[513];
#endif
static int wire_write(char *line, int n) {
#ifdef IRC_TEST
    memcpy(last_sent, line, n - 2);
    last_sent[n - 2] = 0;
#else
    for (int i = 0; i < n;) {
        int k = server.plain ? mbedtls_net_send(&sock, (unsigned char *)line + i, n - i)
                             : mbedtls_ssl_write(&ssl, (unsigned char *)line + i, n - i);
        if (k <= 0)
            return -1;
        i += k;
    }
#endif
    return 0;
}
static int sendline(const char *fmt, ...) {
    char line[513];
    va_list args;
    va_start(args, fmt);
    int n = vsnprintf(line, 511, fmt, args);
    va_end(args);
    if (n < 0 || n > 510 || strpbrk(line, "\r\n"))
        return -1;
    line[n++] = '\r';
    line[n++] = '\n';
    return wire_write(line, n);
}
static bool host_ok(const char *s) {
    if (!*s || strlen(s) >= sizeof server.host || !isalnum((unsigned char)*s))
        return false;
    for (; *s; s++)
        if (!isalnum((unsigned char)*s) && *s != '-' && *s != '.')
            return false;
    return true;
}
// Bare hosts (including legacy favorites) always mean TLS.
static bool endpoint(Favorite *f, const char *s) {
    *f = (Favorite){0};
    if (!strncasecmp(s, "irc://", 6)) {
        f->plain = true;
        s += 6;
    } else if (!strncasecmp(s, "ircs://", 7))
        s += 7;
    size_t len = strcspn(s, ":");
    if (!len || len >= sizeof f->host)
        return false;
    memcpy(f->host, s, len);
    if (!host_ok(f->host) || strspn(f->host, "0123456789") == len)
        return false;
    const char *port = s[len] ? s + len + 1 : (f->plain ? "6667" : "6697");
    if (!*port || strlen(port) > 5 || strspn(port, "0123456789") != strlen(port))
        return false;
    int n = atoi(port);
    if (n < 1 || n > 65535)
        return false;
    snprintf(f->port, sizeof f->port, "%u", (unsigned)n);
    return true;
}
static void print_server(int num, const Favorite *f) {
    printf("  " KEY "%2d" END "   %-35.42s  %-5s %-17s " CY "%.56s" END "\n", num, f->host, f->port,
           f->plain ? "PLAIN / guest" : "TLS", f->channel);
}
static bool room_ok(const char *s) {
    if (s[0] != '#' || !s[1] || strlen(s) >= ROOM)
        return false;
    for (; *s; s++)
        if (*s < 33 || (unsigned char)*s > 126 || *s == ',' || *s == ':')
            return false;
    return true;
}
static bool nick_ok(const char *s) {
    if (!*s || strlen(s) >= sizeof nick || isdigit((unsigned char)*s) || *s == '-')
        return false;
    for (; *s; s++)
        if (!isalnum((unsigned char)*s) && !strchr("-_[]{}|^~\\`", *s))
            return false;
    return true;
}
static int number(const char *s, int max) {
    if (!*s || strlen(s) > 3 || strspn(s, "0123456789") != strlen(s))
        return -1;
    int i = atoi(s);
    return i >= 1 && i <= max ? i - 1 : -1;
}
static const char *favorites_path(void) {
    static char path[512];
    const char *home = getenv("HOME");
    if (!home || !*home)
        home = "/root";
    if (snprintf(path, sizeof path, "%s/.lil-irc", home) >= (int)sizeof path - 12)
        return NULL;
    return path;
}
static void load_saved(void) {
    nsaved = 0;
    const char *path = favorites_path();
    FILE *f = path ? fopen(path, "r") : NULL;
    if (!f)
        return;
    char buf[340];
    while (nsaved < SAVED && fgets(buf, sizeof buf, f)) {
        char *tab = strchr(buf, '\t');
        if (!tab || !strchr(buf, '\n'))
            continue;
        *tab++ = 0;
        tab[strcspn(tab, "\r\n")] = 0;
        if (!endpoint(&saved[nsaved], buf) || (*tab && !room_ok(tab)))
            continue;
        strcpy(saved[nsaved++].channel, tab);
    }
    fclose(f);
}
static bool store(void) {
    const char *path = favorites_path();
    if (!path)
        return false;
    char tmp[540];
    snprintf(tmp, sizeof tmp, "%s.XXXXXX", path);
    int fd = mkstemp(tmp);
    if (fd < 0)
        return false;
    FILE *f = fdopen(fd, "w");
    if (!f) {
        close(fd);
        unlink(tmp);
        return false;
    }
    bool ok = true;
    for (int i = 0; i < nsaved; i++)
        if (fprintf(f, "%s%s:%s\t%s\n", saved[i].plain ? "irc://" : "ircs://", saved[i].host,
                    saved[i].port, saved[i].channel) < 0)
            ok = false;
    if (fflush(f) || fsync(fd))
        ok = false;
    if (fclose(f))
        ok = false;
    if (ok && !rename(tmp, path))
        return true;
    unlink(tmp);
    return false;
}
static const char *change_saved(const Favorite *entry, const char *channel, int remove_at) {
    if (remove_at >= 0) {
        if (remove_at >= nsaved)
            return "Choose a saved entry.";
        --nsaved;
        memmove(saved + remove_at, saved + remove_at + 1, (nsaved - remove_at) * sizeof *saved);
    } else {
        if (!entry || (*channel && !room_ok(channel)))
            return "Use + host or + host #channel.";
        for (int i = 0; i < nsaved; i++)
            if (saved[i].plain == entry->plain && !strcmp(saved[i].port, entry->port) &&
                !strcasecmp(saved[i].host, entry->host) && !strcasecmp(saved[i].channel, channel))
                return "Already saved.";
        if (nsaved == SAVED)
            return "Favorites full. Remove one with - number.";
        saved[nsaved] = *entry;
        strcpy(saved[nsaved++].channel, channel);
    }
    if (!store()) {
        load_saved();
        return "Could not write favorites.";
    }
    return remove_at >= 0 ? "Removed." : "Saved.";
}
// Drain long lines so their tails never become commands.
static int input(char *s, int size) {
    if (!fgets(s, size, stdin))
        return -1;
    if (!strchr(s, '\n')) {
        int c;
        while ((c = getchar()) != '\n' && c != EOF) {
        }
        return 0;
    }
    s[strcspn(s, "\r\n")] = 0;
    for (char *p = s; *p; p++)
        if ((unsigned char)*p < 32 || (unsigned char)*p > 126)
            return 0;
    return 1;
}
#include "irc_auth.h"
#include "irc_chat.h"

static bool select_server(void) {
    char buf[340];
    const char *notice = "";
    load_saved();
    for (;;) {
        puts(CLEAR "\n  " CY "IRC CHAT" END "    /    Servers    /    TLS by default\n");
        for (int i = 0; i < PRESETS; i++) {
            Favorite f;
            if (endpoint(&f, presets[i]))
                print_server(i + 1, &f);
        }
        puts("\n  " CY "Favorites" END);
        if (!nsaved)
            puts("       Save a server with + irc.example.org or use /save in chat.");
        for (int i = 0; i < nsaved; i++)
            print_server(PRESETS + i + 1, &saved[i]);
        puts("\n  TLS   host or host:port (default 6697)     Plain   irc://host:port (default "
             "6667, unencrypted guest only)");
        printf("\n  " KEY "+ host [#channel]   - number   q" END
               " quit\n  %s\n  Server number or host > ",
               notice);
        int rc = input(buf, sizeof buf);
        if (rc < 0 || (rc && (!*buf || !strcmp(buf, "q"))))
            return false;
        if (!rc) {
            notice = "Use a shorter ASCII line.";
            continue;
        }
        if (!strncmp(buf, "+ ", 2)) {
            char *ch = strchr(buf + 2, ' ');
            if (ch)
                *ch++ = 0;
            Favorite f;
            notice = endpoint(&f, buf + 2) ? change_saved(&f, ch ? ch : "", -1)
                                           : "Invalid host or port.";
            continue;
        }
        int i = number(buf, PRESETS + nsaved);
        if (*buf == '-') {
            char *p = buf + 1;
            while (*p == ' ')
                p++;
            i = number(p, PRESETS + nsaved);
            notice = i < PRESETS ? "Use the number of a favorite."
                                 : change_saved(NULL, NULL, i - PRESETS);
            continue;
        }
        server = (Favorite){0};
        if (i >= PRESETS)
            server = saved[i - PRESETS];
        else if (!endpoint(&server, i >= 0 ? presets[i] : buf)) {
            notice = "Choose a number or enter a hostname.";
            continue;
        }
        if (server.plain)
            puts(KEY "  Unencrypted guest session. Never type passwords here." END);
        for (;;) {
            printf("  Nickname on %s (blank to cancel) > ", server.host);
            rc = input(nick, sizeof nick);
            if (rc < 0 || (rc && !*nick))
                return false;
            if (rc && nick_ok(nick))
                return true;
            puts("  Invalid nickname.");
        }
    }
}
static int by_users(const void *a, const void *b) {
    const Channel *x = a, *y = b;
    if (x->users != y->users)
        return x->users < y->users ? 1 : -1;
    return strcasecmp(x->name, y->name);
}
static void show_rooms(void) {
    restore_tty();
    printf(CLEAR "\n  " CY "CHANNELS" END "    /    %.55s    %s\n\n", server.host, nick);
    if (*search)
        printf("  Search   %s\n", search);
    printf("  %s\n", server.plain ? "Guest   /   Unencrypted. Never type passwords here."
                     : auth == IDENTIFIED
                         ? "Signed in"
                         : "Guest   /   Some channels require a registered account.");
    if (*server.channel)
        printf("  " KEY "f" END "   Join favorite %s\n", server.channel);
    if (*room)
        printf("  " KEY "/back" END "   Return to %s\n", room);
    if (count) {
        printf("\n       %-30s %6s   %s\n", "Channel", "Users", "Topic");
        for (int i = page; i < page + PAGE && i < count; i++)
            printf("  " KEY "%3d" END "  " CY "%-30.30s" END " %6u   %.62s\n", i + 1, rooms[i].name,
                   rooms[i].users, rooms[i].topic);
        printf("\n  %d-%d of %d   |   %d matched%s\n", page + 1,
               page + PAGE < count ? page + PAGE : count, count, seen,
               seen > LIMIT ? "   (busiest 100 shown)" : "");
    } else if (started_list && !listing)
        puts("  No channels returned. Try a different search or type #channel.");
    if (listing)
        puts("  Getting channels... You can still type a #channel now.");
    else if (!started_list)
        puts("  Press Enter for channels, or type #channel.");
    puts("\n  " KEY "number" END " join   " KEY "#channel" END " direct   " KEY "n/p" END
         " pages   " KEY "/find word" END " search   " KEY "/list" END " busy");
    puts("  " KEY "/all" END " full list (can be slow)   " KEY "/save" END " favorite server   " KEY
         "/quit" END " leave\n");
}
static int request_list(const char *term, bool all) {
    if (listing) {
        puts("  A list is already loading.");
        return 0;
    }
    if (strlen(term) >= sizeof search) {
        puts("  Shorten the search.");
        return 0;
    }
    strcpy(search, term);
    browsing = listing = started_list = true;
    page = count = seen = 0;
    requested = time(NULL);
    show_rooms();
    return sendline(!all && can_filter ? "LIST >49" : "LIST");
}
static void add_room(char *args) {
    if (!listing)
        return;
    requested = time(NULL);
    char *save;
    if (!strtok_r(args, " ", &save))
        return;
    char *name = strtok_r(NULL, " ", &save), *users = strtok_r(NULL, " ", &save);
    if (!name || !users || !room_ok(name))
        return;
    char *topic = save ? save : "";
    if (*topic == ':')
        topic++;
    if (*search && !strcasestr(name, search) && !strcasestr(topic, search))
        return;
    unsigned n = strtoul(users, NULL, 10);
    seen++;
    int slot = count;
    // Keep a bounded top list even when a server sends thousands of rooms.
    if (count == LIMIT) {
        slot = 0;
        for (int i = 1; i < count; i++)
            if (rooms[i].users < rooms[slot].users)
                slot = i;
        if (n <= rooms[slot].users)
            return;
    } else
        count++;
    rooms[slot].users = n;
    strcpy(rooms[slot].name, name);
    snprintf(rooms[slot].topic, sizeof rooms[slot].topic, "%.63s", topic);
}
static void finish_list(void) {
    listing = false;
    qsort(rooms, count, sizeof *rooms, by_users);
    if (browsing && !*joining)
        show_rooms();
}
static void chat_help(void) {
    chat_line(93, "/names next members   /channels browse   /join #room switch   /save favorite");
    chat_line(93, "Ctrl+U clear input   /quit exit   Messages are public in this channel.");
}
static time_t joined_at;
static int join_channel(const char *name) {
    if (!room_ok(name)) {
        feedback("Enter a single #channel.");
        return 0;
    }
    if (*joining) {
        feedback("Waiting for JOIN. Use /cancel to stop.");
        return 0;
    }
    if (!strcasecmp(name, room)) {
        browsing = false;
        chat_help();
        return 0;
    }
    strcpy(joining, name);
    joined_at = time(NULL);
    if (full_screen)
        chat_line(93, "Joining %s ...", joining);
    else
        printf("  Joining %s ...\n", joining);
    return sendline("JOIN %s", joining);
}
static int command(char *s) {
    if (!strcmp(s, "/quit"))
        return 1;
    if (!strcmp(s, "/save")) {
        feedback(change_saved(&server, browsing ? "" : room, -1));
        return 0;
    }
    if (!registered) {
        if (!strncmp(s, "/nick ", 6) && nick_ok(s + 6)) {
            strcpy(nick, s + 6);
            return sendline("NICK %s", nick);
        }
        puts("  Waiting for registration. Use /nick newname or /quit.");
        return 0;
    }
    if (!strcmp(s, "/cancel") && *joining) {
        int rc = sendline("PART %s", joining);
        joining[0] = 0;
        browsing = true;
        show_rooms();
        return rc;
    }
    if (*joining) {
        feedback("Waiting for JOIN. Use /cancel to stop.");
        return 0;
    }
    if (!browsing && !strcmp(s, "/names")) {
        first = first + ROWS < present ? first + ROWS : 0;
        dirty = true;
        return 0;
    }
    if (!strcmp(s, "/channels")) {
        browsing = true;
        show_rooms();
        return 0;
    }
    if (!strcmp(s, "/back") && *room) {
        browsing = false;
        chat_help();
        return 0;
    }
    if (!strcmp(s, "/list") || !strcmp(s, "/all"))
        return request_list("", !strcmp(s, "/all"));
    if (!strncmp(s, "/find ", 6) && s[6])
        return request_list(s + 6, true);
    if (!strncmp(s, "/join ", 6))
        return join_channel(s + 6);
    if (browsing) {
        if (*s == '#')
            return join_channel(s);
        if (!strcmp(s, "f") && *server.channel)
            return join_channel(server.channel);
        if (listing) {
            puts("  Still loading. Type #channel for direct join.");
            return 0;
        }
        if (!*s && !count)
            return request_list("", false);
        int i = number(s, count);
        if (i >= 0)
            return join_channel(rooms[i].name);
        if (!strcmp(s, "n") && page + PAGE < count)
            page += PAGE;
        if (!strcmp(s, "p") && page >= PAGE)
            page -= PAGE;
        show_rooms();
        return 0;
    }
    if (*s == '/') {
        chat_help();
        return 0;
    }
    if (*room && *s) {
        if (sendline("PRIVMSG %s :%s", room, s))
            return -1;
        chat_line(92, "<%s> %s", nick, s);
    }
    return 0;
}
static int incoming(char *s) {
    if (!strncmp(s, "PING ", 5))
        return sendline("PONG %s", s + 5);
    char *verb = s;
    if (*s == ':') {
        verb = strchr(s, ' ');
        if (!verb)
            return 0;
        *verb++ = 0;
        s++;
        s[strcspn(s, "!")] = 0;
    }
    char *args = strchr(verb, ' ');
    if (!args)
        return 0;
    *args++ = 0;
    char *body = strstr(args, " :");
    int code = atoi(verb);
    if (authenticating()) {
        if (auth_reply(verb, args, code) < 0)
            return -1;
        if (code != 432 && code != 433)
            return 0;
    }
    if (code == 1) {
        registered = true;
        size_t len = strcspn(args, " ");
        if (len && len < sizeof nick) {
            memcpy(nick, args, len);
            nick[len] = 0;
        }
        show_rooms();
    } else if (code == 5) {
        char *p = strstr(args, " ELIST=");
        if (p)
            can_filter = memchr(p + 7, 'U', strcspn(p + 7, " ")) != NULL;
    } else if (code == 376 || code == 422) {
        if (registered && can_filter && !started_list && !*joining && !*room)
            return request_list("", false);
    } else if (code == 322)
        add_room(args);
    else if (code == 323 && listing)
        finish_list();
    else if (code == 433 || code == 432)
        puts("  Nickname unavailable. Type /nick newname.");
    else if (code >= 400 || code == 263 || code == 470) {
        if (listing && (strstr(args, " LIST ") || code == 263 || code == 481))
            finish_list();
        if (*joining && (strcasestr(args, joining) || code == 405 || code == 451 || code == 477)) {
            joining[0] = 0;
            browsing = true;
            show_rooms();
        }
        char reason[510];
        snprintf(reason, sizeof reason, "%.12s %.490s", verb, args);
        feedback(reason);
        if (code == 477 || strcasestr(args, "identif") || strcasestr(args, "registered") ||
            strcasestr(args, "logged in")) {
            feedback(server.plain         ? "Guest only on plain IRC. Choose another channel."
                     : auth == IDENTIFIED ? "Signed in. This room may have additional restrictions."
                                          : "Account required. Use /quit, reconnect and enter your "
                                            "registered account at the Account prompt.");
            if (!server.plain && auth != IDENTIFIED && !strcasecmp(server.host, "irc.libera.chat"))
                feedback("New to Libera.Chat? See https://libera.chat/guides/registration or try "
                         "another room.");
        }
    } else if (!strcmp(verb, "JOIN")) {
        if (*args == ':')
            args++;
        args[strcspn(args, " ")] = 0;
        if (!strcasecmp(s, nick) && *joining && !strcasecmp(args, joining)) {
            if (*room && sendline("PART %s", room))
                return -1;
            strcpy(room, joining);
            joining[0] = 0;
            browsing = false;
            chat_start();
        } else if (*room && !strcasecmp(args, room) && strcasecmp(s, nick)) {
            member_add(s);
            chat_line(96, "+ %s joined", s);
        }
    } else if (code == 353 && *room && body) {
        *body = 0;
        char *channel = strrchr(args, ' ');
        if (channel && !strcasecmp(channel + 1, room)) {
            char *save;
            for (char *m = strtok_r(body + 2, " ", &save); m; m = strtok_r(NULL, " ", &save)) {
                m[strcspn(m, "!")] = 0;
                member_add(m);
            }
        }
    } else if (code == 366 && *room && strcasestr(args, room)) {
        names_ready = dirty = true;
    } else if (!strcmp(verb, "NICK")) {
        if (*args == ':')
            args++;
        if (nick_ok(args)) {
            if (member_remove(s)) {
                member_add(args);
                chat_line(96, "* %s is now %s", s, args);
            }
            if (!strcasecmp(s, nick))
                strcpy(nick, args);
        }
    } else if (!strcmp(verb, "KICK") || !strcmp(verb, "PART") || !strcmp(verb, "QUIT")) {
        char *who = s;
        if (strcmp(verb, "QUIT")) {
            char *rest = strchr(args, ' ');
            if (rest)
                *rest++ = 0;
            if (!*room || strcasecmp(args, room))
                return 0;
            if (!strcmp(verb, "KICK")) {
                if (!rest)
                    return 0;
                who = rest;
                who[strcspn(who, " ")] = 0;
            }
        }
        if (!strcasecmp(who, nick)) {
            room[0] = joining[0] = 0;
            browsing = true;
            show_rooms();
            puts("  You left the channel.");
        } else if (member_remove(who))
            chat_line(95, "- %s left (%s)", who, verb);
    } else if (!strcmp(verb, "PRIVMSG") && body) {
        *body = 0;
        if (*room && !strcasecmp(args, room))
            chat_line(97, "<%s> %s", s, body + 2);
    } else if ((code == 332 || !strcmp(verb, "TOPIC")) && *room && body) {
        *body = 0;
        char *channel = strrchr(args, ' ');
        if (!strcasecmp(channel ? channel + 1 : args, room)) {
            snprintf(topic, sizeof topic, "%.380s", body + 2);
            dirty = true;
        }
    } else if (!strcmp(verb, "ERROR") || (!strcmp(verb, "NOTICE") && !browsing))
        feedback(args);
    return 0;
}

#ifndef IRC_TEST
static void plain_timeout(int sig) {
    (void)sig;
    static const char message[] = "IRC connection timed out\n";
    write(2, message, sizeof message - 1);
    _exit(1);
}
static void cleanup(void) {
    wipe(password, sizeof password);
    restore_tty();
}
int main(void) {
    char line[513], text[411];
    setbuf(stdout, NULL);
    setbuf(stdin, NULL);
    if (!select_server())
        return 0;
    if (!server.plain && time(NULL) < 1767225600) {
        puts("Clock not ready. Run wifi.");
        return 1;
    }
    atexit(cleanup);
    struct sigaction sa = {0};
    sa.sa_handler = stop_chat;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT, &sa, NULL) || sigaction(SIGTERM, &sa, NULL) ||
        sigaction(SIGHUP, &sa, NULL))
        return 1;
    if ((!server.plain && !login_prompt()) || stopping)
        return 0;
    puts("  Connecting...");
    if (server.plain) {
        signal(SIGPIPE, SIG_IGN);
        mbedtls_net_init(&sock);
        signal(SIGALRM, plain_timeout);
        alarm(30);
        int err = mbedtls_net_connect(&sock, server.host, server.port, MBEDTLS_NET_PROTO_TCP);
        alarm(0);
        struct timeval limit = {.tv_sec = IDLE_SECONDS};
        if (err || setsockopt(sock.fd, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof limit)) {
            puts("Plain IRC connection failed.");
            return 1;
        }
    } else if (stream_connect(server.host, server.port)) {
        puts("TLS connection failed.");
        return 1;
    }
    if (auth == WAIT_CAP && sendline("CAP REQ :sasl"))
        return 1;
    time_t login_start = time(NULL);
    if (sendline("NICK %s", nick) || sendline("USER %s 0 * :tangUX", nick))
        return 1;
    size_t len = 0;
    bool skip = false;
    while (!stopping) {
        update_view();
        if (!browsing && *room && !full_screen) {
            puts("Use an interactive terminal.");
            return 1;
        }
        if (authenticating() && time(NULL) - login_start > 45)
            return auth_fail();
        if (*joining && time(NULL) - joined_at > 30) {
            command("/cancel");
            feedback("No join confirmation. Try another room.");
        }
        struct pollfd fd[2] = {{sock.fd, POLLIN, 0}, {0, POLLIN, 0}};
        int buffered = !server.plain && mbedtls_ssl_check_pending(&ssl);
        if (poll(fd, 2, buffered ? 0 : 1000) < 0)
            break;
        if (listing && time(NULL) - requested > 30) {
            finish_list();
            if (browsing)
                puts("  List paused or restricted. Try a #channel directly.");
        }
        if (fd[0].revents || buffered) {
            unsigned char buf[1024];
            int n = server.plain ? mbedtls_net_recv(&sock, buf, sizeof buf)
                                 : mbedtls_ssl_read(&ssl, buf, sizeof buf);
            if (n == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET || n == MBEDTLS_ERR_SSL_WANT_READ)
                continue;
            if (n <= 0)
                break;
            for (int i = 0; i < n; i++) {
                unsigned ch = buf[i];
                if (ch == '\n') {
                    if (!skip) {
                        line[len] = 0;
                        if (incoming(line))
                            return 1;
                    }
                    len = 0;
                    skip = false;
                } else if (ch != '\r') {
                    if (len >= 512)
                        skip = true;
                    else
                        line[len++] = ch >= 32 && ch <= 126 ? ch : '?';
                }
            }
        }
        if (fd[1].revents) {
            if (full_screen != (!browsing && *room)) {
                update_view();
                if (!browsing && !full_screen)
                    return 1;
                continue;
            }
            int rc = full_screen ? edit_key(text) : input(text, sizeof text);
            if (!rc) {
                if (!full_screen)
                    puts("  Use up to 409 ASCII characters.");
                continue;
            }
            int result = rc < 0 ? 1 : command(text);
            if (result > 0) {
                sendline("QUIT :Leaving");
                return 0;
            }
            if (result < 0)
                break;
        }
    }
    restore_tty();
    puts("  Connection closed.");
    return 0;
}
#endif
