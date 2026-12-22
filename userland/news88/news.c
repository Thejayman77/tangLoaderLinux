// tangUX read-only NNTP client. No article content is written to disk.
#ifndef NEWS_HOST
#include "../tls/secure_stream.h"
#else
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define stream_connect(h, p) 0
#define mbedtls_ssl_read(s, b, n) read(3, b, n)
#define mbedtls_ssl_write(s, b, n) write(3, b, n)
#define MBEDTLS_ERR_SSL_WANT_READ -2
#define MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET -3
#endif
#include <ctype.h>
#include <limits.h>
#include <stdarg.h>
#include <strings.h>
#define C "\033[96m"
#define Y "\033[93m"
#define G "\033[92m"
#define R "\033[0m"
#define CLEAR R "\033[H\033[2J"
#define SERVER "archive.usenet.blueworldhosting.com"
enum { PAGE = 18, WIDTH = 112, ROWS = 580, MAXGROUP = 64, REMEMBER = 32 };
typedef unsigned long Num;
static const char *const picks[][2] = {{"comp.sys.cbm", "Commodore 64 and 128"},
                                       {"comp.sys.apple2", "Apple II"},
                                       {"comp.sys.atari.8bit", "Atari 8-bit"},
                                       {"comp.sys.amiga.misc", "Amiga"},
                                       {"comp.sys.sinclair", "Sinclair and ZX Spectrum"},
                                       {"comp.sys.tandy", "Tandy"},
                                       {"comp.os.msdos.misc", "DOS"},
                                       {"rec.games.video.classic", "Classic video games"},
                                       {"alt.folklore.computers", "Computer folklore"},
                                       {"comp.bbs.misc", "Bulletin boards"},
                                       {"alt.bbs.synchronet", "Synchronet"},
                                       {"comp.arch.fpga", "FPGA design"},
                                       {"comp.arch", "Computer architecture"},
                                       {"comp.os.linux.misc", "Linux"},
                                       {"comp.lang.c", "C programming"},
                                       {"sci.electronics.design", "Electronics"}};
enum { PICKS = sizeof picks / sizeof picks[0] };
typedef struct {
    char name[96];
    int star;
    Num read[REMEMBER];
} Group;
static Group groups[MAXGROUP], *current;
static int ng;
static char path[512], note[125], answer[128];
static int changed;
static void clean(char *s) {
    for (; *s; s++) {
        unsigned char c = *s;
        if (c < 32 || c > 126)
            *s = c >= 128 ? '?' : ' ';
    }
}
static void info(const char *s) {
    snprintf(note, sizeof note, "%.119s", s);
    clean(note);
}
static void title(const char *s) {
    printf(CLEAR "\n  " C "tangUX" R "   /   " Y "NEWS" R "    /    %.94s\n\n", s);
}
static char *prompt(const char *keys) {
    printf("\033[26;1H  " C "%.120s" R "\n\n  " Y "%s" R "\n\n  news > ", keys, note);
    fflush(stdout);
    note[0] = 0;
    if (!fgets(answer, sizeof answer, stdin))
        return "q";
    if (!strchr(answer, '\n')) {
        int ch;
        while ((ch = getchar()) != EOF && ch != '\n') {
        }
        return "?";
    }
    answer[strcspn(answer, "\r\n")] = 0;
    return answer;
}
static int valid(const char *s) {
    return *s && strlen(s) < sizeof groups[0].name && isalnum((unsigned char)*s) &&
           strspn(s, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.+_-") ==
               strlen(s);
}
static Group *find_group(const char *s) {
    for (int i = 0; i < ng; i++)
        if (!strcasecmp(groups[i].name, s))
            return &groups[i];
    return NULL;
}
static Group *remember(const char *s) {
    Group *g = find_group(s);
    if (g)
        return g;
    if (ng == MAXGROUP || !valid(s))
        return NULL;
    g = &groups[ng++];
    strcpy(g->name, s);
    return g;
}
static void load(void) {
    for (int i = 0; i < PICKS; i++)
        remember(picks[i][0]);
    const char *home = getenv("HOME");
    if (snprintf(path, sizeof path, "%s/.lil-news", home && *home ? home : "/root") >=
        (int)sizeof path) {
        *path = 0;
        return;
    }
    FILE *f = fopen(path, "r");
    if (!f)
        return;
    char row[900];
    while (fgets(row, sizeof row, f)) {
        char *name = strtok(row, " \n"), *star = strtok(NULL, " \n");
        if (!name || !star)
            continue;
        Group *g = remember(name);
        if (!g)
            continue;
        g->star = !strcmp(star, "1");
        for (int i = 0; i < REMEMBER; i++) {
            char *p = strtok(NULL, " \n");
            if (!p)
                break;
            g->read[i] = strtoul(p, NULL, 10);
        }
    }
    fclose(f);
}
static void save(void) {
    if (!changed)
        return;
    char tmp[540];
    snprintf(tmp, sizeof tmp, "%s.XXXXXX", path);
    int file = *path ? mkstemp(tmp) : -1;
    if (file < 0) {
        info("Could not save reading history.");
        return;
    }
    FILE *f = fdopen(file, "w");
    if (f) {
        for (int i = 0; i < ng; i++) {
            Group *g = &groups[i];
            if (!g->star && !g->read[0])
                continue;
            fprintf(f, "%s %d", g->name, g->star);
            for (int j = 0; j < REMEMBER && g->read[j]; j++)
                fprintf(f, " %lu", g->read[j]);
            fputc('\n', f);
        }
        int bad = ferror(f) || fflush(f) || fsync(file);
        if (!fclose(f) && !bad && !rename(tmp, path)) {
            changed = 0;
            return;
        }
    } else
        close(file);
    unlink(tmp);
    info("Could not save reading history.");
}
static int seen(Num id) {
    for (int i = 0; i < REMEMBER; i++)
        if (current->read[i] == id)
            return i;
    return REMEMBER;
}
static int online, at, end;
static unsigned char packet[2048];
static char line[4096];
static void disconnect(void) {
#ifndef NEWS_HOST
    if (online) {
        mbedtls_net_free(&sock);
        mbedtls_ssl_free(&ssl);
        mbedtls_ssl_config_free(&conf);
    }
#endif
    at = end = online = 0;
}
static int lost(void) {
    disconnect();
    info("Connection closed. Select the group again.");
    return -1;
}
static int nextline(void) {
    int len = 0;
    for (int i = 0; i < 65536; i++) {
        if (at >= end) {
            int n = mbedtls_ssl_read(&ssl, packet, sizeof packet);
            if (n == MBEDTLS_ERR_SSL_WANT_READ || n == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET)
                continue;
            if (n <= 0)
                return lost();
            at = 0;
            end = n;
        }
        unsigned char c = packet[at++];
        if (c == '\n') {
            line[len] = 0;
            return len;
        }
        if (c != '\r' && len < (int)sizeof line - 1)
            line[len++] = c == '\t' || (c >= 32 && c <= 126) ? c : c >= 128 ? '?' : ' ';
    }
    return lost();
}
static int request(const char *format, ...) {
    char cmd[220];
    va_list ap;
    va_start(ap, format);
    int n = vsnprintf(cmd, sizeof cmd, format, ap);
    va_end(ap);
    if (n < 1 || n > (int)sizeof cmd - 3)
        return lost();
    cmd[n++] = '\r';
    cmd[n++] = '\n';
    for (int i = 0; i < n;) {
        int w = mbedtls_ssl_write(&ssl, (unsigned char *)cmd + i, n - i);
        if (w <= 0)
            return lost();
        i += w;
    }
    if (nextline() < 0)
        return -1;
    int code = atoi(line);
    if (code >= 400) {
        info(line);
        if (code == 400)
            disconnect();
    }
    return code;
}
static int connect_news(void) {
    if (online)
        return 1;
    printf("  Connecting to " SERVER " over TLS...\n");
    fflush(stdout);
    if (stream_connect(SERVER, "563")) {
        online = 1;
        disconnect();
        info("TLS connection failed. Check Wi-Fi and clock.");
        return 0;
    }
    online = 1;
    if (nextline() < 0)
        return 0;
    if (atoi(line) != 200 && atoi(line) != 201) {
        info(line);
        disconnect();
        return 0;
    }
    return 1;
}
static Num value(const char *s) {
    if (!*s || strspn(s, "0123456789") != strlen(s))
        return 0;
    Num n = strtoul(s, NULL, 10);
    return n == ULONG_MAX ? 0 : n;
}
typedef struct {
    Num id;
    char subject[180], author[94], date[64], mid[180], refs[512];
    int parent, depth;
} Post;
static Post articles[PAGE];
static int count, order[PAGE], used;
static Num low, high, start, finish;
static void visit(int i, int depth) {
    articles[i].depth = depth;
    order[used++] = i;
    for (int j = i + 1; j < count; j++)
        if (articles[j].parent == i)
            visit(j, depth + 1);
}
static void threads(void) {
    used = 0;
    for (int i = 0; i < count; i++) {
        Post *p = &articles[i];
        p->parent = -1;
        for (int j = i - 1; j >= 0; j--)
            if (*articles[j].mid && strstr(p->refs, articles[j].mid)) {
                p->parent = j;
                break;
            }
    }
    for (int i = count - 1; i >= 0; i--)
        if (articles[i].parent < 0)
            visit(i, 0);
}
static int overview(Num last) {
    finish = last;
    start = last - low >= PAGE ? last - PAGE + 1 : low;
    printf("  Fetching headers...");
    fflush(stdout);
    int code = request("OVER %lu-%lu", start, finish);
    if (code == 500 || code == 501) {
        note[0] = 0;
        code = request("XOVER %lu-%lu", start, finish);
    }
    count = 0;
    if (code == 423) {
        info("No articles in this range. Try older or newer.");
        return 1;
    }
    if (code != 224)
        return 0;
    for (int j = 0;; j++) {
        if (j > PAGE * 2) {
            lost();
            return 0;
        }
        if (nextline() < 0)
            return 0;
        if (!strcmp(line, "."))
            break;
        char *f[6], *s = line;
        for (int k = 0; k < 6; k++) {
            f[k] = s ? s : "";
            if (s) {
                s = strchr(s, '\t');
                if (s)
                    *s++ = 0;
            }
        }
        Num id = value(f[0]);
        if (!id || id < start || id > finish || count == PAGE)
            continue;
        Post *p = &articles[count++];
        p->id = id;
        snprintf(p->subject, sizeof p->subject, "%.179s", *f[1] ? f[1] : "(no subject)");
        char *br = strstr(f[2], " <");
        if (br)
            *br = 0;
        snprintf(p->author, sizeof p->author, "%.93s", f[2]);
        snprintf(p->date, sizeof p->date, "%.63s", f[3]);
        snprintf(p->mid, sizeof p->mid, "%.179s", f[4]);
        size_t n = strlen(f[5]);
        snprintf(p->refs, sizeof p->refs, "%.511s", f[5] + (n > 511 ? n - 511 : 0));
    }
    threads();
    return 1;
}
static char text[ROWS][WIDTH + 1];
static int rows;
static void wrap(char *s) {
    clean(s);
    do {
        if (rows == ROWS)
            return;
        size_t n = strlen(s);
        if (n > WIDTH) {
            n = WIDTH;
            while (n > 60 && s[n] != ' ')
                n--;
            if (n == 60)
                n = WIDTH;
        }
        memcpy(text[rows], s, n);
        text[rows++][n] = 0;
        s += n;
    } while (*s);
}
static int fetch(Post *p) {
    printf("  Reading article...");
    fflush(stdout);
    if (request("ARTICLE %lu", p->id) != 220)
        return 0;
    int header = 1, qp = 0, unsupported = 0;
    rows = 0;
    char joined[4096] = {0};
    size_t size = 0;
    for (;;) {
        int n = nextline();
        if (n < 0)
            return 0;
        if (!strcmp(line, "."))
            break;
        if ((size += n + 1) > 131072) {
            disconnect();
            info("Article exceeds the text limit. Reopen the group to continue.");
            return 0;
        }
        char *s = line + (*line == '.');
        if (header) {
            if (!*line)
                header = 0;
            if (!strncasecmp(s, "Content-Transfer-Encoding:", 26)) {
                qp = strcasestr(s, "quoted-printable") != NULL;
                if (strcasestr(s, "base64"))
                    unsupported = 1;
            }
            if (!strncasecmp(s, "Content-Type:", 13) && !strcasestr(s, "text/plain"))
                unsupported = 1;
            continue;
        }
        if (unsupported || rows == ROWS)
            continue;
        if (qp) {
            char *d = joined + strlen(joined);
            while (*s && d < joined + sizeof joined - 1) {
                if (*s == '=' && !s[1])
                    break;
                if (*s == '=' && isxdigit((unsigned char)s[1]) && isxdigit((unsigned char)s[2])) {
                    char hex[] = {s[1], s[2], 0};
                    int v = strtol(hex, NULL, 16);
                    *d++ = v >= 32 && v < 127 ? v : '?';
                    s += 3;
                } else
                    *d++ = *s++;
            }
            *d = 0;
            if (*s == '=' && !s[1])
                continue;
            wrap(joined);
            joined[0] = 0;
        } else
            wrap(s);
    }
    if (unsupported) {
        info("Only plain text articles are supported in this edition.");
        return 0;
    }
    if (*joined)
        wrap(joined);
    if (!rows) {
        text[0][0] = 0;
        rows = 1;
    }
    if (rows == ROWS)
        strcpy(text[rows - 1], "[Display limit reached]");
    int old = seen(p->id);
    if (old >= REMEMBER)
        old = REMEMBER - 1;
    memmove(current->read + 1, current->read, old * sizeof(Num));
    current->read[0] = p->id;
    changed = 1;
    save();
    return 1;
}
static int reader(int index) {
    int offset = 0;
    while (index >= 0 && index < count) {
        Post *p = &articles[order[index]];
        if (!fetch(p))
            return 0;
        for (;;) {
            title(current->name);
            printf("  " Y "%.120s" R "\n  " G "%.54s" R "    %.60s\n\n", p->subject, p->author,
                   p->date);
            for (int j = offset; j < rows && j < offset + 19; j++)
                printf("  %s%s" R "\n", text[j][0] == '>' ? C : "", text[j]);
            char keys[121];
            snprintf(keys, sizeof keys,
                     "Page %d/%d   Enter more   p previous page   n next article   b headlines   h "
                     "groups   q quit",
                     offset / 19 + 1, (rows + 18) / 19);
            char *s = prompt(keys);
            if (!strcmp(s, "q"))
                return 2;
            if (!strcmp(s, "h"))
                return 1;
            if (!strcmp(s, "b"))
                return 0;
            if (!strcmp(s, "p") && offset)
                offset -= 19;
            if (!*s) {
                if (offset + 19 >= rows)
                    return 0;
                offset += 19;
            }
            if (!strcmp(s, "n")) {
                index++;
                offset = 0;
                break;
            }
        }
    }
    return 0;
}
static int open_group(const char *name) {
    if (!connect_news() || request("GROUP %s", name) != 211)
        return 0;
    Num total;
    if (sscanf(line, "211 %lu %lu %lu", &total, &low, &high) != 3 || !total || high < low ||
        !high || high == ULONG_MAX) {
        info("No articles available.");
        return 0;
    }
    if (!low)
        low = 1;
    current = remember(name);
    if (!current) {
        info("Reading history is full. Remove a custom group.");
        return 0;
    }
    Num last = high;
    while (online && overview(last)) {
        for (;;) {
            title(current->name);
            int unread = 0;
            for (int i = 0; i < count; i++)
                if (seen(articles[i].id) == REMEMBER)
                    unread++;
            printf("  %s   %lu - %lu of %lu    %d unmarked here    " Y "* " R "favorite     " G
                   "+ " R "unmarked\n\n",
                   current->star ? "*" : " ", start, finish, high, unread);
            for (int j = 0; j < count; j++) {
                Post *p = &articles[order[j]];
                int indent = p->depth > 5 ? 10 : 2 * p->depth;
                printf("  " Y "%2d" R " %s %-21.21s  %-16.16s  %*s%s%.*s\n", j + 1,
                       seen(p->id) == REMEMBER ? G "+" R : " ", p->author, p->date, indent, "",
                       indent ? C "> " R : "", 74 - indent, p->subject);
            }
            char *s = prompt("Number read   Enter older   p newer   * favorite   r resume   "
                             "#number jump   b groups   q quit");
            if (!strcmp(s, "q"))
                return 1;
            if (!strcmp(s, "b") || !strcmp(s, "h"))
                return 0;
            if (!strcmp(s, "*")) {
                current->star = !current->star;
                changed = 1;
                save();
                continue;
            }
            if (!*s || !strcmp(s, "o")) {
                if (start > low) {
                    last = start - 1;
                    break;
                }
                info("Oldest page.");
                continue;
            }
            if (!strcmp(s, "p")) {
                if (finish < high) {
                    last = high - finish > PAGE ? finish + PAGE : high;
                    break;
                }
                info("Newest page.");
                continue;
            }
            if (*s == '#' || !strcmp(s, "r")) {
                Num target = *s == '#' ? value(s + 1) : current->read[0];
                if (target < low || target > high) {
                    info("No article at that position.");
                    continue;
                }
                if (target < start || target > finish) {
                    if (!overview(target))
                        return 0;
                    last = target;
                }
                int j = 0;
                while (j < count && articles[order[j]].id != target)
                    j++;
                if (j == count) {
                    info("That article is unavailable.");
                    continue;
                }
                snprintf(answer, sizeof answer, "%d", j + 1);
            }
            Num n = value(s);
            if (n && n <= (Num)count) {
                int rc = reader((int)n - 1);
                if (rc == 2)
                    return 1;
                if (rc || !online)
                    return 0;
            } else
                info("Choose an article number.");
        }
    }
    return 0;
}
static char results[180][96];
static int lookup(const char *s) {
    if (!valid(s) || strlen(s) < 3) {
        info("Search with at least three letters, e.g. /amiga.");
        return -1;
    }
    if (!connect_news())
        return -1;
    printf("  Looking up groups...");
    fflush(stdout);
    if (request("LIST ACTIVE *%s*", s) != 215)
        return -1;
    int n = 0;
    for (int j = 0;; j++) {
        if (j >= 2000) {
            disconnect();
            info("Too many results. Narrow the search.");
            return -1;
        }
        if (nextline() < 0)
            return -1;
        if (!strcmp(line, "."))
            break;
        line[strcspn(line, " \t")] = 0;
        if (n < 180 && valid(line))
            strcpy(results[n++], line);
    }
    if (!n)
        info("No matching groups.");
    if (n == 180)
        info("First 180 matches. Narrow your search for more.");
    return n;
}
int main(void) {
    load();
    int mode = 0, page = 0, nfound = 0;
    for (;;) {
        char *names[180];
        int n = 0;
        if (mode == 2) {
            for (int i = 0; i < nfound; i++)
                names[n++] = results[i];
        } else
            for (int i = 0; i < ng; i++)
                if (!mode || groups[i].star)
                    names[n++] = groups[i].name;
        if (page * PAGE >= n)
            page = 0;
        title(mode == 2 ? "Group search" : mode ? "Favorites" : "Newsgroups");
        printf("  " C "BlueWorld archive" R
               "    TLS   /   Read only       Page %d of %d      * favorite     # last article\n\n",
               page + 1, n ? (n + PAGE - 1) / PAGE : 1);
        for (int i = page * PAGE; i < n && i < (page + 1) * PAGE; i++) {
            Group *g = find_group(names[i]);
            printf("  " Y "%3d" R "  %s  " C "%-48.48s" R "  %-36s", i + 1,
                   g && g->star ? G "*" R : " ", names[i],
                   g && g - groups < PICKS ? picks[g - groups][1] : "");
            if (g && g->read[0])
                printf("  #%lu", g->read[0]);
            puts("");
        }
        if (!n)
            puts("  Open a group and type * to add it to favorites.");
        char *s = prompt("Number or group name   /word search   f favorites   a all   n/p pages   "
                         "-number forget   q quit");
        if (!strcmp(s, "q"))
            break;
        if (!strcmp(s, "f") || !strcmp(s, "a")) {
            mode = *s == 'f';
            page = 0;
            continue;
        }
        if (!strcmp(s, "n")) {
            if ((page + 1) * PAGE < n)
                page++;
            continue;
        }
        if (!strcmp(s, "p")) {
            if (page)
                page--;
            continue;
        }
        if (*s == '/') {
            int r = lookup(s + 1);
            if (r > 0) {
                mode = 2;
                nfound = r;
                page = 0;
            }
            continue;
        }
        int remove = *s == '-';
        Num num = value(s + remove);
        if (remove) {
            Group *g = num && num <= (Num)n ? find_group(names[num - 1]) : NULL;
            if (!g) {
                info("Choose a saved group number.");
                continue;
            }
            char *confirm =
                prompt("Forget reading marks and favorite for this group? Type y to confirm.");
            if (!strcmp(confirm, "y")) {
                if (g - groups < PICKS) {
                    g->star = 0;
                    memset(g->read, 0, sizeof g->read);
                } else {
                    ng--;
                    memmove(g, g + 1, (groups + ng - g) * sizeof *g);
                }
                changed = 1;
                save();
            }
            continue;
        }
        char name[96];
        if (num && num <= (Num)n)
            strcpy(name, names[num - 1]);
        else if (valid(s) && strchr(s, '.'))
            strcpy(name, s);
        else {
            info("Try 1, /amiga or comp.arch.fpga.");
            continue;
        }
        if (open_group(name))
            break;
    }
    disconnect();
    save();
    printf(R "\n");
    return 0;
}
