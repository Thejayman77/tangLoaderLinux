#!/bin/bash
set -euo pipefail
test -d .work/boot43
mkfile -n 32m .work/boot43/out.raw
bash kernel/send.sh
sed 's/rw40/boot43/g;s/-smp 5/-smp 3/' kernel/vm40.sh >kernel/vm43.sh
exec expect <<'EOF'
set timeout 1200
spawn bash kernel/vm43.sh
expect -re {(/|~) # }
send "cd /; tar xf /dev/vdb; sh /kernel/speed43.sh && echo REAL_DONE\r"
expect {
    -re {BUILD_OK[\r\n]+REAL_DONE} {send "poweroff -f\r"}
    -re {(/|~) # $} {send "poweroff -f\r";expect eof;exit 1}
    timeout {exit 2}
}
expect eof
EOF
