#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/irc83
cc -Wall -Wextra -Werror -o .work/irc83/test userland/irc83/test.c
printf '+ irc.example.org #retro\n5\nneo\n' | .work/irc83/test > .work/irc83/test.log
tail -1 .work/irc83/test.log
