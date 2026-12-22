#!/bin/bash
set -eu
dir=.work/expanded
if [[ ${1:-} == --vga ]]; then dir=.work/expanded-vga; fi
mkdir -p "$dir"
cd "$dir"
python3 - <<'PY'
from pathlib import Path
s=Path('../../sim/boot.cpp').read_text()
s=s.replace('bool sent=false;', 'unsigned stage=0, last=0, due=0; std::string keys;').replace('t<200000000','t<650000000')
s=s[:s.index('                        if(!sent')]+'                        last=t;\n'+s[s.index('                        if(log.find'):]
s=s.replace('        c.debugCd_external_reset',r'''
        if(!keys.empty() && rx.empty() && t>=due){ rx=keys.substr(0,1);keys.erase(0,1);pending|=2;due=t+1200000;last=t; }
        if(keys.empty() && rx.empty() && t-last>(stage==6?6000000:1800000) && !log.empty()){
            std::string cmd;
            switch(stage){
            case 0: if(log.ends_with("# "))cmd="head -3 /proc/meminfo; printf abc >/tmp/a; find /tmp -name a; grep abc /tmp/a; md5sum /tmp/a; nano /tmp/n\r";break;
            case 1: if(log.find("GNU nano")!=std::string::npos)cmd="Hello\017";break;
            case 2: if(log.find("Write to File")!=std::string::npos)cmd="\r";break;
            case 3: if(log.find("Wrote")!=std::string::npos)cmd="\030";break;
            case 4: if(log.ends_with("# "))cmd="cat /tmp/n; vi /tmp/v\r";break;
            case 5: if(log.find("/tmp/v")!=std::string::npos && log.find("\033[")!=std::string::npos)cmd="iWorld\033";break;
            case 6: cmd=":wq\r";break;
            case 7: if(log.ends_with("# "))cmd="grep ^Hello$ /tmp/n && grep ^World$ /tmp/v && echo EDITORS-OK\r";break;
            case 8: if(log.ends_with("# ") && log.find("\nEDITORS-OK\r")!=std::string::npos)return 0;break;
            }
            if(!cmd.empty()){if(stage==5 || stage==6){keys=cmd;due=t;}else{rx=cmd;pending|=2;}last=t;log.clear();std::cerr<<stage++<<" "<<t<<std::endl;}
        }
        c.debugCd_external_reset''').replace('log.size()>200','log.size()>8000')
Path('boot.cpp').write_text(s)
PY
src=(../fit4/gateware/Vex*.v)
verilator --cc --exe --build -j 4 -Wno-fatal --top-module "$(basename "${src[0]}" .v)" --prefix Vcpu -CFLAGS "-std=c++20" "${src[0]}" ../cpu/pythondata_cpu_vexriscv_smp/verilog/Ram_1w_1rs_Generic.v boot.cpp >compile.log 2>&1
obj_dir/Vcpu >boot.log 2>stats.log
grep -q 900150983cd24fb0d6963f7d28e17f72 boot.log
