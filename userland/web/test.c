#define main browser_main
#include "web.c"
#undef main
#include <assert.h>
int main(void) {
  static Page p;
  char u[URL];
  strcpy(p.address, "http://example.org:8080/a/b?c");
  assert(resolve(u, p.address, "../next?x=2#more") &&
         !strcmp(u, "http://example.org:8080/next?x=2"));
  assert(resolve(u, p.address, "//other.test") &&
         !strcmp(u, "http://other.test/"));
  assert(resolve(u, p.address, "?page=4") &&
         !strcmp(u, "http://example.org:8080/a/b?page=4"));
  assert(resolve(u, p.address, "/../") &&
         !strcmp(u, "http://example.org:8080/"));
  assert(!resolve(u, p.address, "javascript:alert(1)"));
  assert(!resolve(u, p.address, "file:///etc/passwd"));
  assert(!resolve(u, p.address, "https://foo@bar/path"));
  assert(!resolve(u, p.address, "/path\033[2J"));
  assert(typed(u, "example.com") && !strcmp(u, "https://example.com/"));
  char html[] = "\n<!DOCTYPE html><title>The &amp; "
                "test</title>\n<style>bad</style><script>bad</script>"
                "<!-- bad > --> <h1>Home</h1><a class='test' href = "
                "'../ok?a=1&amp;b=2'>Continue</a> "
                "<a href='mailto:x'>Contact</a>\033&#27;[J";
  FILE *f = fmemopen(html, strlen(html), "r");
  assert(f);
  render(&p, f);
  fclose(f);
  assert(!strcmp(p.lines[0], "The & test"));
  assert(!strcmp(p.lines[1], "# Home"));
  assert(p.count == 1 &&
         !strcmp(p.targets, "http://example.org:8080/ok?a=1&b=2"));
  assert(strstr(p.lines[2], "[1] Continue") && !strchr(p.lines[2], 27));
  memset(&p, 0, sizeof p);
  width = 46;
  f = tmpfile();
  assert(f);
  for (int i = 0; i < 320; i++)
    fputs("<p>abcdefgh &lt; hello</p>", f);
  rewind(f);
  render(&p, f);
  fclose(f);
  assert(p.clipped && p.row == ROWS - 1);
  puts("URLs, HTML, link targets, terminal controls and bounds passed");
}
