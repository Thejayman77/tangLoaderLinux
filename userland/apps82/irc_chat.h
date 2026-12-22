// tl128 uses 128 columns by 32 rows. Keep the last column free to avoid wrap.
enum { ROWS = 25, USERS = 512, MSG = 96 };
static char members[USERS][33], topic[384], draft[410];
static int present, first, used_rows, draft_len, escaped;
static bool partial_names, names_ready, dirty, full_screen;
static struct {
    char text[MSG];
    int color, hour, minute;
} history[ROWS];
static struct termios original_tty;
static volatile sig_atomic_t stopping;
static void stop_chat(int sig) {
    (void)sig;
    stopping = 1;
}
static int member_index(const char *name) {
    for (int i = 0; i < present; i++)
        if (!strcasecmp(members[i], name))
            return i;
    return -1;
}
static void member_add(const char *name) {
    name += strspn(name, "~&@%+");
    if (!*name || strlen(name) >= sizeof members[0] || member_index(name) >= 0)
        return;
    if (present >= USERS) {
        partial_names = true;
        return;
    }
    strcpy(members[present++], name);
    dirty = true;
}
static bool member_remove(const char *name) {
    int i = member_index(name);
    if (i < 0)
        return false;
    --present;
    if (i < present)
        memmove(members + i, members + i + 1, (present - i) * sizeof members[0]);
    if (first >= present)
        first = first >= ROWS ? first - ROWS : 0;
    dirty = true;
    return true;
}
static void chat_line(int color, const char *fmt, ...) {
    char buf[620];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    time_t now = time(NULL);
    struct tm tm = {0};
    gmtime_r(&now, &tm);
    const char *p = buf;
    while (*p) {
        if (used_rows == ROWS) {
            memmove(history, history + 1, (ROWS - 1) * sizeof history[0]);
            --used_rows;
        }
        size_t n = strlen(p);
        if (n >= MSG) {
            n = MSG - 1;
            while (n > MSG / 2 && p[n] != ' ')
                n--;
            if (n == MSG / 2)
                n = MSG - 1;
        }
        history[used_rows].color = color;
        history[used_rows].hour = tm.tm_hour;
        history[used_rows].minute = tm.tm_min;
        memcpy(history[used_rows].text, p, n);
        history[used_rows++].text[n] = 0;
        p += n;
        while (*p == ' ')
            p++;
    }
    dirty = true;
}
static void chat_start(void) {
    topic[0] = draft[0] = 0;
    used_rows = present = first = draft_len = escaped = 0;
    names_ready = partial_names = false;
    member_add(nick);
    chat_line(92, "Joined %s as %s. New messages will appear here.", room, nick);
    chat_line(37, "Type a message below and press Enter to send. /help shows commands.");
}
static void chat_prompt(void) {
    int offset = draft_len > 111 ? draft_len - 111 : 0;
    printf("\033[32;1H" KEY "  Say %s " END "%s\033[K", offset ? "..." : ">", draft + offset);
    fflush(stdout);
}
static void chat_draw(void) {
    if (!full_screen || browsing || !*room)
        return;
    if (dirty) {
        printf("\033[?25l\033[H" CY "  %.50s" END "   /   %.35s    "
               "\033[92mConnected" END "  %s  %s\033[K",
               room, server.host, server.plain ? "PLAIN" : "TLS",
               auth == IDENTIFIED ? "Signed in" : "Guest");
        printf("\033[2;1H  " KEY "Topic" END "  %.116s\033[K", *topic ? topic : "No topic set");
        printf("\033[3;1H  " CY "CHAT   /   UTC\033[3;105H" KEY "Members  %d%s" END "\033[K",
               present,
               partial_names ? "+"
               : names_ready ? ""
                             : " ...");
        for (int i = 0; i < ROWS; i++) {
            printf("\033[%d;1H\033[K", i + 4);
            if (i < used_rows)
                printf(" %02d:%02d  \033[%dm%s" END, history[i].hour, history[i].minute,
                       history[i].color, history[i].text);
            if (i + first < present) {
                const char *m = members[first + i];
                printf("\033[%d;105H\033[%dm%.22s" END, i + 4, !strcasecmp(nick, m) ? 92 : 96, m);
            }
        }
        printf("\033[29;1H\033[K\033[30;1H  " CY "%.31s" END "   " KEY "/names" END
               " next members   " KEY "/channels   /save   /help   /quit" END "\033[K",
               nick);
        printf("\033[31;1H\033[K\033[?25h");
        dirty = false;
    }
    chat_prompt();
}
static void restore_tty(void) {
    if (!full_screen)
        return;
    tcsetattr(0, TCSAFLUSH, &original_tty);
    full_screen = false;
    printf(END "\033[?25h\033[32;1H\033[K\n");
    fflush(stdout);
}
static void update_view(void) {
    if (!*room || browsing) {
        restore_tty();
        return;
    }
    if (!full_screen) {
        if (tcgetattr(0, &original_tty))
            return;
        struct termios raw = original_tty;
        raw.c_lflag &= ~(ICANON | ECHO);
        raw.c_cc[VMIN] = 1;
        raw.c_cc[VTIME] = 0;
        if (tcsetattr(0, TCSANOW, &raw))
            return;
        full_screen = dirty = true;
        printf(CLEAR);
    }
    if (dirty)
        chat_draw();
}
static void feedback(const char *s) {
    if (*room && !browsing)
        chat_line(93, "%s", s);
    else
        printf("  %s\n", s);
}
// Returns a complete line only on Enter. Network events can redraw while typing.
static int edit_key(char *out) {
    unsigned char c;
    if (read(0, &c, 1) != 1)
        return -1;
    if (c == 27) {
        escaped = 1;
        return 0;
    }
    if (escaped) {
        if (escaped == 1 && (c == '[' || c == 'O'))
            escaped = 2;
        else if (escaped == 1 || c >= 64)
            escaped = 0;
        return 0;
    }
    if (c == '\n' || c == '\r') {
        strcpy(out, draft);
        draft_len = 0;
        draft[0] = 0;
        chat_prompt();
        return 1;
    }
    if (c == 127 || c == 8) {
        if (draft_len)
            draft_len--;
    } else if (c == 21)
        draft_len = 0;
    else if (c == 4 && !draft_len)
        return -1;
    else if (c >= 32 && c <= 126 && draft_len < (int)sizeof draft - 1)
        draft[draft_len++] = c;
    draft[draft_len] = 0;
    chat_prompt();
    return 0;
}
