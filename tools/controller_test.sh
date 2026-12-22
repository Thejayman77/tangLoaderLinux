#!/bin/bash
set -eu
cd "$(dirname "$0")/../.work/${CONTROLLER_BUILD:-controller}"
# Compile the patched decision directly against the pinned shell constants.
cat >decision.c <<'C'
#include <assert.h>
#include <stdio.h>
#include "shell.h"
enum {OSD_NONE,OSD_EXIT,OSD_RESET};
static int cleared,forgot,ended;
static bool ok;
static int regval=1,probes;
static int64_t now;
int shell_version(void){return 4;}
static uint32_t generation, faults;
static uint32_t ops_generation(void){return generation;}
static uint32_t ops_fault_generation(void){return faults;}
int shell_creg_r8(uint16_t addr){assert(addr==0xb0b);probes++;if(regval==-2)faults++;return regval;}
#define esp_timer_get_time() now
static bool shellcmd(uint8_t op,uint32_t arg,uint32_t *p){
    assert(op==SH_FLAGS_CLR && arg==1 && !p);cleared++;return ok;
}
#define shell_cmd shellcmd
#define ops_session_end() ended++
#define osd_forget() forgot++
#define card_launch_core_id() owner
C
sed -n '/^static int64_t reload_times/,/^static char s_last_rom/{ /^static char s_last_rom/!p; }' main/menu.c >>decision.c
cat >>decision.c <<'C'
static int choose(bool have_st,uint32_t st,int owner,const char *s_last_rom){
    int act=OSD_NONE;
C
sed -n '/const char \*exit_reason = " ";/,/} else if (osd_is_open())/p' main/menu.c | sed '$d' >>decision.c
cat >>decision.c <<'C'
    }
    return act;
}
int main(void){
    const uint32_t req=0x37000104;
    ok=true;
    assert(choose(1,req^4,55,"file")==OSD_NONE);
    assert(choose(0,req,55,"file")==OSD_NONE);
    assert(probes==0);
    regval=-1;
    for(int i=0;i<100;i++)assert(choose(1,req,55,"file")==OSD_NONE);
    assert(probes==1);
    generation++;
    regval=-2;
    assert(choose(1,req,55,"file")==OSD_NONE);
    assert(choose(1,req,55,"file")==OSD_NONE);
    assert(probes==3 && faults==2);
    for(regval=0;regval<=2;regval++)
        if(regval!=1)assert(choose(1,req|0x800000,55,"file")==OSD_NONE);
    assert(probes==5);
    puts("PASS 100 unsupported menu events cost one probe, reload invalidates, transport faults retry, zero remains live");
    regval=1;
    assert(choose(1,req,55,"")==OSD_EXIT);
    assert(choose(1,req,9,"other")==OSD_EXIT);
    ok=false;
    assert(choose(1,req,55,"file")==100);
    assert(cleared==3 && forgot==2 && ended==1 && reload_count==0);
    ok=true;
    for(int i=0;i<3;i++){
        now=i*10000000;
        assert(choose(1,req,55,"file")==OSD_RESET);
    }
    now=59999999;assert(choose(1,req,55,"file")==OSD_EXIT);
    now++;assert(choose(1,req,55,"file")==OSD_RESET);
    now++;assert(choose(1,req,55,"file")==OSD_EXIT);
    reload_count=0;
    assert(choose(1,0x0a000104,10,"linux.tlx")==OSD_RESET);
    puts("PASS optional register, event gating, owner, missing file, clear failure, rolling limit, new launch");
}
C
cc -Wall -Werror -Imain decision.c -o decision
./decision
