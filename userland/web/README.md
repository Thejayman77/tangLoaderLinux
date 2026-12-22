# web

A small text browser for tangUX. Run `web` for the start screen,
`web example.com` to open an address, or `web --dump https://example.com/`
to print the text and numbered destinations to stdout. Addresses without a scheme default to HTTPS. For HTTP, include `http://`.

Version 1.2 keeps the title and shortcuts on a dark background. Yellow marks the shortcut keys and cyan marks link numbers. Run `NO_COLOR=1 web` for plain text.

Type each command at the web prompt and press Enter.

| Input | Action |
| --- | --- |
| 1, 2, … | Follow a numbered link |
| l | Show or hide destinations before following a link |
| Enter or n | Next screen |
| p | Previous screen |
| b | Back, retaining reading position without another download |
| g example.com | Open an address |
| /word | Find text without regard to case. Repeat to search again |
| r | Fetch this page again |
| h | Return to the start screen and clear history |
| q | Quit |

## Limits

The browser uses the installed certificate-checking `fetch` for HTTPS
on port 443. It requires a direct 200 response and a compatible certificate
chain. The clock needs to be set. Try `wifi` if the clock or DNS is wrong.
Plain HTTP goes through the board's BusyBox wget. HTTP redirects can change
the page location without updating the base address used for relative links.
Use the final URL directly in that case.

The reader handles static HTML and text, with ASCII output, simplified
layout, common entities and relative links. No images, scripts, styles,
login forms, cookies, compressed bodies or bookmarks. The reader limits
downloads to 128 KiB, text to 256 rows, and destinations to 96 links and
12 KiB of URL storage. A [-] marker means the destination did not fit.
Page files live in a private directory on /tmp and are deleted after parsing.
Up to two previous rendered pages stay in RAM. No Mac helper is needed
for browsing.

## Build and check

From the project root, use the prepared musl toolchain and the existing
[offline catalog](../pkg/README.md).

    bash userland/web/build.sh
    cc -Wall -Wextra -Werror -Os userland/web/test.c -o .work/web/test
    .work/web/test
    python3 -B userland/pkg/test.py
    python3 -B userland/pkg/deploy.py --expand
    userland/apps/connect 'pkg install web'

With Unit 1 paired, `python3 userland/web/live.py` serves two fixed test
pages to the board during the navigation check and closes the listener
afterwards. Run only one SSH session at a time.
