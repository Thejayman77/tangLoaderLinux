// The terminal keeps its original line prompt. Dial numbers are stable across filters.
#include <ctype.h>
#include <strings.h>
enum { ALL, SOCIAL, GAMES, FILES, CLASSIC, ART, FAVORITES, CUSTOM };
static const char *labels[] = {"All",     "Social",   "Games",     "Archives",
                               "Classic", "ANSI art", "Favorites", "Personal"};
typedef struct {
    int group;
    const char *title, *address, *description;
} Board;
static const Board book[] = {
    {SOCIAL, "Vertrauen", "vert.synchro.net", "Synchronet home board and DOVE-Net conversations"},
    {GAMES, "Vertrauen Doors", "bbs.synchro.net", "The game entrance to the same board as #1"},
    {SOCIAL, "ISCA BBS", "bbs.iscabbs.com", "Discussion forums, private mail and live chat"},
    {SOCIAL, "This Old Cabin", "bbs.thisoldcabin.net:6464",
     "International message areas and games"},
    {GAMES, "Time Traveler", "timetraveler.redirectme.net",
     "LORD, Trade Wars 2002 and multiplayer doors"},
    {GAMES, "A-Net Online TWGS", "game.a-net-online.lol:2002",
     "Direct line to Trade Wars 2002 games"},
    {GAMES, "PlayPen", "playpenbbs.com", "MajorBBS games, trivia and TradeWars"},
    {FILES, "Diskhoppers Palace", "diskhopp.synchro.net",
     "DOS shareware, utilities, mods and text files"},
    {FILES, "Dragon's Lair", "dragon.vk3heg.net:6800",
     "Amiga archives, Aminet mirror and CD collections"},
    {CLASSIC, "Herbies BBS", "herbies-bbs.ddns.net:2323",
     "DOS ProBoard with English and German menus"},
    {CLASSIC, "Digital Distortion", "bbs.digitaldistortionbbs.com",
     "Custom Synchronet menus and games from the 90s"},
    {CLASSIC, "Elevenses", "elevenses.bbs.io", "Tolkien and 8-bit computing on the PC ANSI line"},
    {ART, "Operation Ivy", "opivy-bbs.com", "ANSI art, maker discussions and multi-node chat"},
    {ART, "Hold Fast", "interzone.annexia.xyz:2323",
     "Mystic board with ANSI artwork, files and games"},
    {ART, "Eternal BBS", "bbs.eternalbbs.com:2323",
     "Synchronet art, door games and message boards"}};
enum { BASE = sizeof book / sizeof book[0], LIMIT = 24, PER_PAGE = 15 };
typedef struct {
    char address[262], title[24];
} Saved;
static Saved fav[LIMIT];
static int total, filter, page;
static char path[512], search[64];
static int parse(const char *s, char *addr) {
    size_t n = strcspn(s, ":");
    if (!n || n > 253 ||
        strspn(s, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-") != n)
        return 0;
    const char *p = s[n] ? s + n + 1 : "23";
    if (!*p || strlen(p) > 5 || strspn(p, "0123456789") != strlen(p) || atoi(p) < 1 ||
        atoi(p) > 65535)
        return 0;
    snprintf(addr, 262, "%.*s:%d", (int)n, s, atoi(p));
    return 1;
}
static int saved_index(const char *address) {
    char key[262];
    if (!parse(address, key))
        return -1;
    for (int i = 0; i < total; i++)
        if (!strcasecmp(key, fav[i].address))
            return i;
    return -1;
}
static int builtin(const char *address) {
    for (int i = 0; i < BASE; i++) {
        char key[262];
        if (parse(book[i].address, key) && !strcasecmp(key, address))
            return i;
    }
    return -1;
}
static int valid_title(const char *s) {
    if (strlen(s) >= sizeof fav[0].title)
        return 0;
    for (; *s; s++)
        if ((unsigned char)*s < 32 || (unsigned char)*s > 126)
            return 0;
    return 1;
}
static void load_book(void) {
    total = 0;
    const char *home = getenv("HOME");
    if (snprintf(path, sizeof path, "%s/.lil-bbs", home && *home ? home : "/root") >=
        (int)sizeof path) {
        path[0] = 0;
        return;
    }
    FILE *f = fopen(path, "r");
    if (!f)
        return;
    char line[310], key[262];
    while (total < LIMIT && fgets(line, sizeof line, f)) {
        char *title = strchr(line, '\t');
        if (!title || !strchr(line, '\n'))
            continue;
        *title++ = 0;
        title[strcspn(title, "\r\n")] = 0;
        if (!valid_title(title) || !parse(line, key) || saved_index(key) >= 0)
            continue;
        strcpy(fav[total].address, key);
        strcpy(fav[total++].title, title);
    }
    fclose(f);
}
static int store_book(void) {
    char tmp[540];
    if (!*path)
        return 0;
    snprintf(tmp, sizeof tmp, "%s.XXXXXX", path);
    int file = mkstemp(tmp);
    if (file < 0)
        return 0;
    FILE *f = fdopen(file, "w");
    if (!f) {
        close(file);
        unlink(tmp);
        return 0;
    }
    int ok = 1;
    for (int i = 0; i < total; i++)
        if (fprintf(f, "%s\t%s\n", fav[i].address, fav[i].title) < 0)
            ok = 0;
    if (fflush(f) || fsync(file))
        ok = 0;
    if (fclose(f))
        ok = 0;
    if (ok && !rename(tmp, path))
        return 1;
    unlink(tmp);
    return 0;
}
static Board entry(int i) {
    if (i < BASE)
        return book[i];
    Saved *s = &fav[i - BASE];
    return (Board){CUSTOM, *s->title ? s->title : "Custom BBS", s->address, "Your saved entry"};
}
static int number(const char *s) {
    if (!*s || strlen(s) > 2 || strspn(s, "0123456789") != strlen(s))
        return -1;
    int n = atoi(s) - 1;
    if (n < 0 || n >= BASE + total)
        return -1;
    if (n >= BASE && builtin(fav[n - BASE].address) >= 0)
        return -1;
    return n;
}
static const char *change(int remove, char *arg) {
    while (*arg == ' ')
        arg++;
    char *title = strchr(arg, ' ');
    if (title)
        *title++ = 0;
    else
        title = "";
    int n = number(arg);
    char key[262];
    if (n < 0 && strspn(arg, "0123456789") == strlen(arg))
        return "Choose a listed number.";
    if (!parse(n >= 0 ? entry(n).address : arg, key))
        return "Use + number or + host:port Name";
    int k = saved_index(key);
    if (remove) {
        if (k < 0)
            return "That entry is not a favorite.";
        --total;
        memmove(fav + k, fav + k + 1, (total - k) * sizeof *fav);
    } else {
        if (k >= 0)
            return "Already a favorite.";
        if (total == LIMIT)
            return "Favorites full. Remove one with - number.";
        if (!valid_title(title))
            return "Use up to 23 printable characters for a name.";
        strcpy(fav[total].address, key);
        strcpy(fav[total++].title, title);
    }
    if (!store_book()) {
        load_book();
        return "Could not save favorites.";
    }
    return remove ? "Favorite removed." : "Favorite saved.";
}
static int contains(const char *s) {
    for (; *s; s++)
        if (!strncasecmp(s, search, strlen(search)))
            return 1;
    return 0;
}
static void directory(const char *note) {
    int ids[BASE + LIMIT], count = 0;
    for (int i = 0; i < BASE + total; i++) {
        Board b = entry(i);
        if (i >= BASE && builtin(b.address) >= 0)
            continue;
        if (filter == FAVORITES ? saved_index(b.address) < 0 : filter && filter != b.group)
            continue;
        if (*search && !contains(b.title) && !contains(b.address) && !contains(b.description))
            continue;
        ids[count++] = i;
    }
    if (page * PER_PAGE >= count)
        page = 0;
    printf(CLEAR "\n  " C "tangUX   /   BBS TERMINAL" R "       DIAL DIRECTORY       " Y "%s" R
                 "    %d found    %d/%d favorites\n\n",
           labels[filter], count, total, LIMIT);
    const char *keys = "asgrctf";
    for (int i = 0; i <= FAVORITES; i++)
        printf("  %s[%c] %s" R, filter == i ? Y : C, toupper(keys[i]), labels[i]);
    printf("\n\n  " C " NO    BOARD                    SECTION     TELNET ADDRESS                  "
           "WHAT'S INSIDE" R "\n");
    for (int j = page * PER_PAGE; j < count && j < (page + 1) * PER_PAGE; j++) {
        int i = ids[j];
        Board b = entry(i);
        printf("  " Y "%3d" R " %s  %-23.23s  " C "%-10s" R "  %-30.30s  %.48s\n", i + 1,
               saved_index(b.address) >= 0 ? "\033[92m*" R : " ", b.title, labels[b.group],
               b.address, b.description);
    }
    if (!count)
        puts(
            "  No entries here. Type a for all boards or + host:port Name to save a custom board.");
    printf("\033[23;3H" C "Page %d/%d" R "    n/p pages    /word search all    + number save    - "
           "number remove    + host:port Name    q quit",
           page + 1, count ? (count + PER_PAGE - 1) / PER_PAGE : 1);
    printf(
        "\033[25;3H" Y "Ctrl+]" R
        " hang up    Dial by number or host:port    Telnet is unencrypted. Never reuse passwords.");
    printf("\033[27;3H" C "%.85s" R, note);
    if (*search)
        printf("   Match %.30s", search);
    printf("\033[29;3HDial > ");
    fflush(stdout);
}
static int choose(char *buf, const char **note) {
    *note = "";
    if (!*buf)
        return 0;
    if (!buf[1]) {
        int c = tolower((unsigned char)*buf);
        const char *keys = "asgrctf", *p = strchr(keys, c);
        if (p) {
            filter = p - keys;
            page = 0;
            *search = 0;
            return 0;
        }
        if (c == 'n' || c == 'p') {
            if (c == 'n')
                page++;
            else if (page)
                page--;
            return 0;
        }
        if (c == 'q')
            return -1;
    }
    if (*buf == '/') {
        if (strlen(buf + 1) >= sizeof search ||
            strspn(buf + 1,
                   "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ._:-'") !=
                strlen(buf + 1)) {
            *note = "Use a short search term.";
            return 0;
        }
        strcpy(search, buf + 1);
        filter = page = 0;
        return 0;
    }
    if (*buf == '+' || *buf == '-') {
        *note = change(*buf == '-', buf + 1);
        return 0;
    }
    int n = number(buf);
    if (n < 0 && strspn(buf, "0123456789") == strlen(buf)) {
        *note = "Choose a listed number.";
        return 0;
    }
    char key[262];
    if (!parse(n >= 0 ? entry(n).address : buf, key)) {
        *note = "Invalid address or port.";
        return 0;
    }
    strcpy(buf, key);
    return 1;
}
