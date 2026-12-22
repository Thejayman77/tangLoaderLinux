// A small, read-only web client. Page data is never passed to a shell.
#define _GNU_SOURCE
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

enum { URL = 640, WIDTH = 100, ROWS = 256, LINKS = 96, LIMIT = 128 * 1024 };
typedef struct {
  char address[URL], lines[ROWS][WIDTH + 1], targets[12288];
  int offset[LINKS], count, used, row, col, top;
  bool space, clipped;
} Page;
static int width = WIDTH, height = 23;
static volatile sig_atomic_t cancelled;
static void cancel(int sig) {
  (void)sig;
  cancelled = 1;
}

static int scheme(const char *s) {
  if (!strncasecmp(s, "https://", 8))
    return 8;
  if (!strncasecmp(s, "http://", 7))
    return 7;
  return 0;
}
// Accept hostnames and IPv4, no credentials. Normalize path segments only.
static bool resolve(char result[URL], const char *base, const char *ref) {
  char temp[URL * 2], host[URL], path[URL];
  int n = scheme(base), prefix = 0;
  if (!*ref || *ref == '#' || strlen(ref) >= URL)
    return false;
  for (const unsigned char *p = (const unsigned char *)ref; *p; p++)
    if (*p <= 32 || *p >= 127 || *p == '\\')
      return false;
  if (!scheme(ref)) {
    if (!n || ref[strcspn(ref, ":/?#")] == ':')
      return false;
    const char *slash = strchr(base + n, '/');
    if (!slash)
      return false;
    if (!strncmp(ref, "//", 2))
      prefix = n - 2;
    else if (*ref == '/')
      prefix = slash - base;
    else {
      prefix = strcspn(base, "?#");
      if (*ref != '?')
        while (prefix && base[prefix - 1] != '/')
          prefix--;
    }
  }
  if (snprintf(temp, sizeof temp, "%.*s%s", prefix, base, ref) >= URL)
    return false;
  temp[strcspn(temp, "#")] = 0;
  n = scheme(temp);
  if (!n)
    return false;
  char *a = temp + n;
  size_t len = strcspn(a, "/?");
  if (!len || len >= sizeof host)
    return false;
  memcpy(host, a, len);
  host[len] = 0;
  char *port = strchr(host, ':');
  if (port) {
    if (n == 8 || !port[1] ||
        strspn(port + 1, "0123456789") != strlen(port + 1))
      return false;
    long value = strtol(port + 1, NULL, 10);
    if (value < 1 || value > 65535)
      return false;
    *port = 0;
  }
  if (!*host || *host == '-' || strlen(host) > 253 ||
      strspn(
          host,
          "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-") !=
          strlen(host))
    return false;
  if (port)
    *port = ':';
  char *query = strchr(a + len, '?');
  if (query)
    *query++ = 0;
  char *cursor = a + len, *seg;
  int j = 0;
  while ((seg = strsep(&cursor, "/")) != NULL) {
    if (!strcmp(seg, "..")) {
      while (j && path[--j] != '/') {
      }
    } else if (*seg && strcmp(seg, ".")) {
      path[j++] = '/';
      memcpy(path + j, seg, strlen(seg));
      j += strlen(seg);
    }
    if (!cursor && (!*seg || !strcmp(seg, ".") || !strcmp(seg, "..")))
      path[j++] = '/';
  }
  path[j] = 0;
  return snprintf(result, URL, "%s%s%s%s%s", n == 8 ? "https://" : "http://",
                  host, path, query ? "?" : "", query ? query : "") < URL;
}
static bool typed(char out[URL], const char *input) {
  if (scheme(input))
    return resolve(out, "", input);
  char buf[URL];
  return snprintf(buf, sizeof buf, "https://%s", input) < URL &&
         resolve(out, "", buf);
}
static void newline(Page *p, bool blank) {
  if (!p->col && !blank)
    return;
  if (p->row + 1 == ROWS) {
    p->clipped = true;
    return;
  }
  p->row++;
  p->col = 0;
  p->space = false;
}
static void word(Page *p, const char *s) {
  if (p->clipped || !*s)
    return;
  if (p->col && p->col + p->space + (int)strlen(s) > width)
    newline(p, true);
  if (p->clipped)
    return;
  if (p->col && p->space)
    p->lines[p->row][p->col++] = ' ';
  p->space = false;
  while (*s) {
    if (p->col >= width)
      newline(p, true);
    if (p->clipped)
      return;
    p->lines[p->row][p->col++] = *s++;
  }
}
static void linkto(Page *p, const char *href) {
  char url[URL], num[16];
  if (!resolve(url, p->address, href))
    return;
  int n = strlen(url) + 1;
  if (p->count >= LINKS || p->used + n > (int)sizeof p->targets) {
    word(p, "[-]");
    return;
  }
  p->offset[p->count++] = p->used;
  memcpy(p->targets + p->used, url, n);
  p->used += n;
  snprintf(num, sizeof num, "[%d]", p->count);
  p->space = true;
  word(p, num);
  p->space = true;
}
static int entity(const char *s) {
  if (!strcmp(s, "amp"))
    return '&';
  if (!strcmp(s, "lt"))
    return '<';
  if (!strcmp(s, "gt"))
    return '>';
  if (!strcmp(s, "quot"))
    return '"';
  if (!strcmp(s, "apos") || !strcmp(s, "rsquo") || !strcmp(s, "lsquo"))
    return 39;
  if (!strcmp(s, "nbsp"))
    return ' ';
  if (!strcmp(s, "ndash") || !strcmp(s, "mdash"))
    return '-';
  if (*s == '#') {
    char *end;
    bool hex = s[1] == 'x' || s[1] == 'X';
    long c = strtol(s + 1 + hex, &end, hex ? 16 : 10);
    if (!*end && c >= 32 && c < 127)
      return c;
  }
  return '?';
}
static char *attribute(char *s, const char *want) {
  while (*s) {
    s += strspn(s, " \t\r\n/");
    if (!*s)
      break;
    char *key = s;
    s += strcspn(s, "= \r\n\t");
    bool match =
        (size_t)(s - key) == strlen(want) && !strncasecmp(key, want, s - key);
    s += strspn(s, " \r\n\t");
    if (*s != '=')
      continue;
    s++;
    s += strspn(s, " \r\n\t");
    int q = (*s == '"' || *s == 39) ? *s++ : 0;
    char *val = s;
    while (*s && (q ? *s != q : !isspace((unsigned char)*s)))
      s++;
    if (*s)
      *s++ = 0;
    if (match) {
      char *a = val;
      while ((a = strstr(a, "&amp;"))) {
        memmove(a + 1, a + 5, strlen(a + 5) + 1);
        a++;
      }
      return val;
    }
  }
  return NULL;
}
static void render(Page *p, FILE *f) {
  char token[WIDTH + 1], tag[1024], skip[16] = "";
  int len = 0, c;
  bool pre = false, html = false;
  while (!p->clipped && (c = fgetc(f)) != EOF) {
    if (c == '<') {
      int d = fgetc(f);
      if (d != EOF)
        ungetc(d, f);
      if (isalpha(d) || d == '/' || d == '!' || d == '?') {
        token[len] = 0;
        word(p, token);
        len = 0;
        int k = 0, quote = 0;
        while ((c = fgetc(f)) != EOF) {
          if (c == '>' && !quote)
            break;
          if (c == quote)
            quote = 0;
          else if (!quote && (c == 39 || c == '"'))
            quote = c;
          if (k < 1023)
            tag[k++] = c;
          if (k == 3 && !memcmp(tag, "!--", 3)) {
            int x = 0, y = 0;
            while ((c = fgetc(f)) != EOF) {
              if (x == '-' && y == '-' && c == '>')
                break;
              x = y;
              y = c;
            }
            break;
          }
        }
        if (k == 1023 || !k)
          continue;
        tag[k] = 0;
        char *name = tag + (tag[0] == '/'),
             *attrs = name + strcspn(name, " /\t\r\n");
        if (*attrs)
          *attrs++ = 0;
        for (char *t = name; *t; t++)
          *t = tolower((unsigned char)*t);
        bool close = tag[0] == '/';
        if (*skip) {
          if (close && !strcmp(skip, name))
            *skip = 0;
          continue;
        }
        html = true;
        if (!close && (!strcmp(name, "script") || !strcmp(name, "style") ||
                       !strcmp(name, "svg") || !strcmp(name, "template"))) {
          strcpy(skip, name);
          continue;
        }
        if (!close && !strcmp(name, "a")) {
          char *href = attribute(attrs, "href");
          if (href)
            linkto(p, href);
        }
        if (!strcmp(name, "pre"))
          pre = !close;
        if (!strcmp(name, "td") || !strcmp(name, "th"))
          p->space = true;
        if (!strcmp(name, "p") || !strcmp(name, "br") || !strcmp(name, "div") ||
            !strcmp(name, "li") || !strcmp(name, "pre") ||
            !strcmp(name, "tr") || !strcmp(name, "hr") ||
            !strcmp(name, "title") || !strcmp(name, "section") ||
            !strcmp(name, "article") ||
            (name[0] == 'h' && isdigit((unsigned char)name[1]))) {
          newline(p, false);
          if (!close && !strcmp(name, "li")) {
            word(p, "*");
            p->space = true;
          }
          if (!close && name[0] == 'h' && isdigit((unsigned char)name[1])) {
            word(p, "#");
            p->space = true;
          }
        }
        continue;
      }
    }
    if (*skip)
      continue;
    if (c == '&') {
      char e[16];
      int n = 0, d = EOF;
      while (n < 15 && (d = fgetc(f)) != EOF && (isalnum(d) || d == '#'))
        e[n++] = d;
      if (n < 15 && d == ';') {
        e[n] = 0;
        c = entity(e);
      } else {
        if (n < 15 && d != EOF)
          ungetc(d, f);
        if (n) {
          token[len] = 0;
          word(p, token);
          len = 0;
          e[n] = 0;
          word(p, "&");
          word(p, e);
          continue;
        }
      }
    }
    if (isspace(c)) {
      token[len] = 0;
      word(p, token);
      len = 0;
      if (c == '\n' && (pre || !html) && (p->row || p->col))
        newline(p, true);
      else if (pre && c == ' ')
        word(p, " ");
      else
        p->space = true;
    } else if (c >= 32 && c != 127 && (c < 128 || c >= 192)) {
      token[len++] = c < 127 ? c : '?';
      if (len == width) {
        token[len] = 0;
        word(p, token);
        len = 0;
      }
    }
  }
  token[len] = 0;
  word(p, token);
  while (p->row && !p->lines[p->row][0])
    p->row--;
}
static bool load(Page *p, const char *url) {
  char dir[] = "/tmp/web.XXXXXX", file[64];
  if (!mkdtemp(dir)) {
    perror("web");
    return false;
  }
  snprintf(file, sizeof file, "%s/page", dir);
  bool tls = scheme(url) == 8, ok = false;
  pid_t pid = fork();
  if (pid == 0) {
    struct rlimit lim = {LIMIT, LIMIT};
    if (setrlimit(RLIMIT_FSIZE, &lim))
      _exit(126);
    signal(SIGINT, SIG_DFL);
    alarm(70);
    int null = open("/dev/null", O_RDWR);
    if (null < 0 || dup2(null, 2) < 0 || dup2(null, 1) < 0)
      _exit(126);
    if (tls)
      execl("/usr/tl59/fetch", "fetch", url, file, (char *)NULL);
    else
      execl("/usr/tl59/wget", "wget", "-T", "25", "-q", "-O", file, url,
            (char *)NULL);
    _exit(127);
  }
  int status = 0;
  if (pid > 0) {
    pid_t r;
    do {
      r = waitpid(pid, &status, 0);
      if (r < 0 && cancelled)
        kill(pid, SIGTERM);
    } while (r < 0 && errno == EINTR);
    if (r == pid && WIFEXITED(status) && !WEXITSTATUS(status) && !cancelled) {
      FILE *f = fopen(file, "rb");
      if (f) {
        unsigned char head[128];
        size_t n = fread(head, 1, sizeof head, f);
        if (n && !memchr(head, 0, n) &&
            !(n > 1 && head[0] == 31 && head[1] == 139)) {
          rewind(f);
          strcpy(p->address, url);
          render(p, f);
          ok = !ferror(f) && p->lines[0][0];
        }
        fclose(f);
      }
    }
  } else
    perror("fork");
  DIR *d = opendir(dir);
  if (d) {
    struct dirent *e;
    while ((e = readdir(d)))
      if (!strncmp(e->d_name, "page", 4))
        unlinkat(dirfd(d), e->d_name, 0);
    closedir(d);
  }
  rmdir(dir);
  if (!ok)
    fprintf(
        stderr, "web: %s\n",
        cancelled ? "cancelled"
        : tls ? "Cannot read page. HTTPS needs a trusted certificate, a direct "
                "200 response and <=128 KiB. Check wifi."
              : "Cannot read page. Check the address, wifi and 128 KiB limit.");
  return ok;
}
static void home(Page *p) {
  strcpy(p->address, "Home");
  word(p, "tangUX    /    Web");
  newline(p, true);
  newline(p, true);
  word(p, "Open a site with g followed by its address, or type a link number.");
  newline(p, true);
  word(p, "Example: g example.com       Plain HTTP: g http://host:port/page");
  newline(p, true);
  newline(p, true);
  word(p, "Starting points");
  newline(p, true);
  linkto(p, "https://example.com/");
  word(p, "Example Domain   /   basic HTTPS check");
  newline(p, true);
  linkto(p, "https://www.iana.org/help/example-domains");
  word(p, "IANA   /   example domains");
  newline(p, true);
  linkto(p, "http://neverssl.com/");
  word(p, "NeverSSL   /   plain HTTP");
  newline(p, true);
  newline(p, true);
  word(p, "Static text only. No forms, scripts or images. Enter l to inspect "
          "link destinations.");
  newline(p, true);
  word(p, "Use /word to find text or r to reload. Up to two previous pages "
          "stay in RAM.");
}
// Only emit our own ANSI codes. The renderer has already removed controls.
static void color_line(const char *s) {
  printf("  ");
  if (*s == '#') printf("\033[93m");
  while (*s) {
    if (*s == '[' && isdigit((unsigned char)s[1])) {
      size_t n = strspn(s + 1, "0123456789");
      if (s[n + 1] == ']') {
        printf("\033[96m%.*s\033[0m", (int)n + 2, s);
        s += n + 2;
        continue;
      }
    }
    putchar(*s++);
  }
  puts("\033[0m");
}
static void show(Page *p, bool tty, bool links) {
  bool color = tty && !getenv("NO_COLOR");
  if (tty)
    printf("\033[H\033[2J");
  int total = links ? p->count : p->row + 1;
  int end = p->top + height;
  if (end > total)
    end = total;
  printf("%s  WEB   /   %s%.*s%s\n\n", color ? "\033[0;96;40m" : "",
         color ? "\033[97m" : "", width - 12,
         p->address, color ? "\033[K\033[0m" : "");
  for (int i = p->top; i < end; i++) {
    if (links)
      printf("  %s[%d]%s %.*s\n", color ? "\033[96m" : "", i + 1,
             color ? "\033[0m" : "", width - 8, p->targets + p->offset[i]);
    else if (color)
      color_line(p->lines[i]);
    else
      printf("  %s\n", p->lines[i]);
  }
  if (tty)
    printf("\033[%d;1H", height + 4);
  else
    puts("");
  printf("  %d-%d/%d   %d links%s%s\n", total ? p->top + 1 : 0, end, total,
         p->count, links ? "   Link list" : "",
         p->clipped ? "   Text truncated" : "");
  static const char *const shortcuts[][2] = {
    {"#", " open"}, {"Enter", " next"}, {"p", " prev"}, {"b", " back"},
    {"g", " URL"}, {"l", " links"}, {"/", "find"}, {"h", " home"}, {"q", " quit"}
  };
  for (size_t i = 0; i < sizeof shortcuts / sizeof shortcuts[0]; i++)
    printf("%s%s%s%s%s", i ? "   " : "  ", color ? "\033[93m" : "",
           shortcuts[i][0], color ? "\033[0m" : "", shortcuts[i][1]);
  putchar('\n');
}
static int readcmd(char *line) {
  if (!fgets(line, URL, stdin))
    return 0;
  if (!strchr(line, '\n') && !feof(stdin)) {
    int c;
    while ((c = getchar()) != EOF && c != '\n') {
    }
    line[0] = '?';
    line[1] = 0;
  }
  line[strcspn(line, "\r\n")] = 0;
  return 1;
}
int main(int argc, char **argv) {
  bool dump = argc > 1 && !strcmp(argv[1], "--dump"),
       tty = isatty(0) && isatty(1);
  if (argc > 2 + dump || (dump && argc != 3) ||
      (argc > 1 && !strcmp(argv[1], "--help"))) {
    puts(
        "web [URL]     web --dump URL   (static HTTP or HTTPS, up to 128 KiB)");
    return argc == 2 && !dump ? 0 : 2;
  }
  struct winsize w = {0};
  if (tty && !ioctl(1, TIOCGWINSZ, &w)) {
    if (w.ws_col >= 40 && w.ws_col < WIDTH + 4)
      width = w.ws_col - 4;
    if (w.ws_row >= 12 && w.ws_row < 32)
      height = w.ws_row - 8;
  }
  struct sigaction sa = {0};
  sa.sa_handler = cancel;
  sigemptyset(&sa.sa_mask);
  sigaction(SIGINT, &sa, NULL);
  Page *hist[3] = {0};
  char url[URL] = "", cmd[URL];
  if (argc > 1 && !typed(url, argv[1 + dump])) {
    fprintf(stderr, "Invalid web address.\n");
    return 2;
  }
  bool links = false, refresh = false;
  int previous = 0, rc = 0;
  const char *note = "";
  for (;;) {
    if (*url || !hist[0]) {
      if (*url && !dump) {
        printf("  Loading %s ...\n", url);
        fflush(stdout);
      }
      Page *next = calloc(1, sizeof *next);
      cancelled = 0;
      bool ok = next != NULL;
      if (ok) {
        if (*url)
          ok = load(next, url);
        else
          home(next);
      }
      if (!ok) {
        free(next);
        if (dump || !hist[0]) {
          rc = 1;
          break;
        }
        note = cancelled
                   ? "Load cancelled."
                   : "Load failed. Direct text pages only, up to 128 KiB.";
        cancelled = 0;
      } else {
        if (refresh)
          free(hist[0]);
        else {
          free(hist[2]);
          hist[2] = hist[1];
          hist[1] = hist[0];
        }
        hist[0] = next;
        links = false;
      }
      url[0] = 0;
      refresh = false;
    }
    Page *p = hist[0];
    if (dump) {
      for (int i = 0; i <= p->row; i++)
        puts(p->lines[i]);
      if (p->clipped)
        puts("[text truncated]");
      for (int i = 0; i < p->count; i++)
        printf("[%d] %s\n", i + 1, p->targets + p->offset[i]);
      break;
    }
    show(p, tty, links);
    printf("  %s\n  web> ", note);
    fflush(stdout);
    note = "";
    if (cancelled || !readcmd(cmd) || !strcmp(cmd, "q"))
      break;
    if (!*cmd || !strcmp(cmd, "n")) {
      if (p->top + height < (links ? p->count : p->row + 1))
        p->top += height;
      else
        note = "End of page.";
    } else if (!strcmp(cmd, "p"))
      p->top = p->top < height ? 0 : p->top - height;
    else if (!strcmp(cmd, "l")) {
      if (!p->count) {
        note = "No links.";
        continue;
      }
      if (links)
        p->top = previous;
      else {
        previous = p->top;
        p->top = 0;
      }
      links = !links;
    } else if (!strcmp(cmd, "h") || !strcmp(cmd, "b")) {
      if (!hist[1] && !strcmp(cmd, "b")) {
        note = "No earlier page.";
        continue;
      }
      if (links)
        p->top = previous;
      links = false;
      do {
        free(hist[0]);
        hist[0] = hist[1];
        hist[1] = hist[2];
        hist[2] = NULL;
      } while (!strcmp(cmd, "h") && hist[0]);
    } else if (!strcmp(cmd, "r")) {
      if (scheme(p->address)) {
        strcpy(url, p->address);
        refresh = true;
      }
    } else if (cmd[0] == '/' && cmd[1]) {
      if (links) {
        links = false;
        p->top = previous;
      }
      note = "No match.";
      for (int i = 1; i <= p->row + 1; i++) {
        int line = (i + p->top) % (p->row + 1);
        if (strcasestr(p->lines[line], cmd + 1)) {
          p->top = line;
          note = "Match on first line.";
          break;
        }
      }
    } else if (!strncmp(cmd, "g ", 2) || !strcmp(cmd, "g") || scheme(cmd)) {
      char *addr = cmd;
      if (!strcmp(cmd, "g")) {
        printf("  Address: ");
        fflush(stdout);
        if (!readcmd(cmd))
          break;
      } else if (!strncmp(cmd, "g ", 2))
        addr += 2;
      if (!*addr || !typed(url, addr)) {
        url[0] = 0;
        note = "Invalid address. Try g example.com";
      }
    } else {
      char *end;
      long choice = strtol(cmd, &end, 10);
      if (*end || choice < 1 || choice > p->count)
        note = "Enter a link number or g followed by a URL.";
      else {
        if (links) {
          p->top = previous;
          links = false;
        }
        strcpy(url, p->targets + p->offset[choice - 1]);
      }
    }
  }
  for (int i = 0; i < 3; i++)
    free(hist[i]);
  return rc;
}
