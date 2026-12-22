#!/bin/bash
set -euo pipefail
test -d .work/usb51
mkfile -n 32m .work/usb51/out.raw
bash kernel/send.sh
sed 's/rw40/usb51/g;s/-smp 5/-smp 3/' kernel/vm40.sh >kernel/vm51.sh
exec expect <<'EOF'
set timeout 1200
spawn bash kernel/vm51.sh
expect -re {(/|~) # }
send "cd /; tar xf /dev/vdb; sh /kernel/usb51.sh && echo REAL_DONE\r"
expect {
    -re {BUILD_OK[\r\n]+REAL_DONE} {send "poweroff -f\r"}
    -re {(/|~) # $} {send "poweroff -f\r";expect eof;exit 1}
    timeout {exit 2}
}
expect eof
EOF
