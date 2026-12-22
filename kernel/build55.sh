#!/bin/bash
set -euo pipefail
test -d .work/usb55
mkfile -n 32m .work/usb55/out.raw
bash kernel/send.sh
sed 's/rw40/usb55/g;s/-smp 5/-smp 3/' kernel/vm40.sh >kernel/vm55.sh
exec expect <<'EOF'
set timeout 1200
spawn bash kernel/vm55.sh
expect -re {(/|~) # }
send "cd /; tar xf /dev/vdb; sh /kernel/usb55.sh && echo REAL_DONE\r"
expect {
    -re {BUILD_OK[\r\n]+REAL_DONE} {send "poweroff -f\r"}
    -re {(/|~) # $} {send "poweroff -f\r";expect eof;exit 1}
    timeout {exit 2}
}
expect eof
EOF
