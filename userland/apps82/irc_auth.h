// Optional SASL PLAIN over the already verified TLS stream. Never send
// credentials in PRIVMSG, persist them in favorites, or retry as a guest.
static char account[64], password[130];
enum auth_state { GUEST, WAIT_CAP, WAIT_PLUS, WAIT_RESULT, IDENTIFIED };
static enum auth_state auth;
static void wipe(void *ptr, size_t n) {
    volatile unsigned char *p = ptr;
    while (n--)
        *p++ = 0;
}
static bool authenticating(void) { return auth != GUEST && auth != IDENTIFIED; }
static int auth_fail(void) {
    wipe(password, sizeof password);
    puts("  Account sign-in failed or unavailable. Check your account and network, or reconnect as "
         "guest.");
    return -1;
}
static int auth_reply(const char *verb, const char *args, int code) {
    if (auth == WAIT_CAP && !strcmp(verb, "CAP")) {
        const char *p = strchr(args, ' ');
        if (!p || (strcmp(p, " ACK :sasl") && strcmp(p, " ACK sasl")))
            return auth_fail();
        auth = WAIT_PLUS;
        return sendline("AUTHENTICATE PLAIN");
    }
    if (auth == WAIT_PLUS && !strcmp(verb, "AUTHENTICATE") && !strcmp(args, "+")) {
        // Empty authorization identity, account, password. Fits one SASL frame.
        static const char alphabet[] =
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        unsigned char raw[200] = {0};
        size_t n = strlen(account) + 2 + strlen(password);
        memcpy(raw + 1, account, strlen(account));
        memcpy(raw + 2 + strlen(account), password, strlen(password));
        wipe(password, sizeof password);
        char wire[300] = "AUTHENTICATE ";
        size_t pos = strlen(wire);
        for (size_t i = 0; i < n; i += 3) {
            unsigned v = (raw[i] << 16) | (raw[i + 1] << 8) | raw[i + 2];
            wire[pos++] = alphabet[v >> 18];
            wire[pos++] = alphabet[(v >> 12) & 63];
            wire[pos++] = i + 1 < n ? alphabet[(v >> 6) & 63] : '=';
            wire[pos++] = i + 2 < n ? alphabet[v & 63] : '=';
        }
        wipe(raw, sizeof raw);
        wire[pos++] = '\r';
        wire[pos++] = '\n';
        int rc = wire_write(wire, pos);
        wipe(wire, sizeof wire);
        auth = WAIT_RESULT;
        return rc;
    }
    if (auth == WAIT_RESULT && code == 903) {
        auth = IDENTIFIED;
        puts("  Account accepted.");
        return sendline("CAP END");
    }
    if (code == 1 || code == 410 || code == 421 || (code >= 904 && code <= 907))
        return auth_fail();
    return 0;
}
#ifndef IRC_TEST
static bool login_prompt(void) {
    printf("  Account (Enter for guest) > ");
    if (input(account, sizeof account) != 1)
        return false;
    if (!*account)
        return true;
    if (strchr(account, ' ') || !isatty(0))
        return false;
    struct termios original, hidden;
    if (tcgetattr(0, &original))
        return false;
    hidden = original;
    hidden.c_lflag &= ~(ECHO | ECHONL);
    if (tcsetattr(0, TCSAFLUSH, &hidden))
        return false;
    printf("  Password for %s on %s (hidden) > ", account, server.host);
    int rc = input(password, sizeof password);
    int reset = tcsetattr(0, TCSAFLUSH, &original);
    puts("");
    if (rc != 1 || !*password || reset) {
        wipe(password, sizeof password);
        return false;
    }
    auth = WAIT_CAP;
    return true;
}
#endif
