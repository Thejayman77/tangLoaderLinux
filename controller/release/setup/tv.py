"""Exercise the actual staged home-menu confirmation code with fake hardware."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

main = Path(sys.argv[1]).resolve()/'main'
s = (main/'menu.c').read_text()
def extract(start, end):
    i = s.index(start)
    return s[i:s.index(end,i)]
end = '        const char *app = shortcut_' if 'shortcut_list()' in s else '        launch(id, TL_NORMAL'
preview = extract('        if(s_view_setup){',end)
confirm = extract('    if(setup_prompt.step){','    if (!s_focus_r)')
assert 'act(local_input?k:-k)' in s and 'xQueueSend(s_keys, &(int){-k}, 0)' in s
test = r'''
#include <assert.h>
#include "linux_setup.h"
enum { MENU_KEY_RIGHT=6, MENU_KEY_SELECT=3, MENU_KEY_BACK=4, L_CORE=0 };
static int64_t now;
static int normal, ok_preview=1, count, s_lsel, s_mx, s_nl=1;
static bool local_input=true, s_view_setup=true, s_focus_r=true, s_active=true;
static struct {int core; bool linux_start;} s_left[]={{5,true}};
static struct {uint8_t cid[16];int id,step;int64_t expires,earliest;} setup_prompt;
static char s_msg[120];
#define portMAX_DELAY 1
static void xSemaphoreTake(int x,int y){}
static void xSemaphoreGive(int x){}
static int64_t esp_timer_get_time(void){return now;}
static int card_setup_preview(uint8_t cid[16],char *msg,size_t n){
    memset(cid,7,16);return ok_preview;
}
static void launch(int id,const char *path,int slot){
    assert(id==5 && !strcmp(path,TL_NORMAL));normal++;
}
static void launch_target(int id,const char *path,int slot,const uint8_t *cid){
    assert(id==5 && !strcmp(path, TL_INSTALL) && slot==-1 && cid[15]==7);
    count++;
}
static void start(int id){
''' + preview + '''
}
static void key(int k){
    int kind=L_CORE;
''' + confirm + '''
}
int main(void){
    local_input=false;start(5);assert(!setup_prompt.step);
    local_input=true;ok_preview=false;start(5);assert(!setup_prompt.step);
    ok_preview=true;start(5);key(MENU_KEY_RIGHT);assert(!setup_prompt.step);
    start(5);now+=600000;key(MENU_KEY_SELECT);assert(!setup_prompt.step);
    start(5);now+=600000;key(MENU_KEY_RIGHT);assert(setup_prompt.step==2);
    now+=600000;key(MENU_KEY_BACK);assert(!setup_prompt.step);
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=30000000;key(MENU_KEY_SELECT);
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;
    local_input=false;key(MENU_KEY_SELECT);local_input=true;
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;
    s_left[0].core=6;key(MENU_KEY_SELECT);s_left[0].core=5;
    assert(!count);
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;key(MENU_KEY_SELECT);
    key(MENU_KEY_SELECT);
    assert(count==1 && !setup_prompt.step);
    ok_preview=2;start(5);assert(normal==1 && count==1 && !setup_prompt.step);
    puts("PASS menu preview, cancel, expiry, queued keys, remote input, changed slot, one local approval");
}
'''
with tempfile.TemporaryDirectory() as temp:
    d = Path(temp)
    (d/'tv.c').write_text(test)
    sp.run(['cc','-std=gnu11','-Wall','-Werror','-fsanitize=address,undefined','-I',main,
            'tv.c','-o','tv'],cwd=d,check=True)
    sp.run(['./tv'],cwd=d,check=True)

# Exercise the staged card preview without a physical SPI path.
s = (main/'cardfs.c').read_text()
preview = extract('static bool blank_header(', 'static bool launch_file(')
source = r'''
#include <assert.h>
#include "linux_setup.h"
#include "extent.h"
#include "journal.h"
static sd_snapshot s_sd;
static bool dirty,pending,installer;
static bool lease_installer(void){return installer;}
static bool lease_active(void){return false;}
static uint8_t volume[1024];
static int core=1,damage=-1,calls,swap;
static bool lease_dirty(void){return dirty;}
bool journal_pending(void){return pending;}
static bool begin(char *m,size_t n){return true;}
static void end(void){}
#define SH_STATUS 1
static bool shell_cmd(int a,int b,uint32_t *r){*r=core<<24;return true;}
static bool sd_extent_identity(uint8_t *out){
    memcpy(out,s_sd.cid,16);
    if(++calls==swap)out[2]++;
    return true;
}
static bool sd_native_read(uint32_t lba,uint8_t *out){
    memset(out,0,512);
    if(!lba)memcpy(out,s_sd.mbr,512);
    else if(lba==63)memcpy(out,s_sd.boot,512);
    else if(lba>=SD_LINUX_START && lba<SD_LINUX_START+8){
        if(lba==SD_LINUX_START+2 || lba==SD_LINUX_START+3)
            memcpy(out,volume+512*(lba-SD_LINUX_START-2),512);
        if(lba-SD_LINUX_START==damage)out[511]=1;
    }else assert(lba==1 || lba==s_sd.sectors-1);
    return true;
}
#include "native.inc"
''' + preview + r'''
static int attempt(void){
    uint8_t cid[16];
    char msg[120];
    calls=0;
    int a=card_setup_preview(cid,msg,sizeof msg);
    if(a)assert(cid[0]==s_sd.cid[0]);
    return a;
}
int main(void){
    s_sd.sectors=125042688;s_sd.cid[0]=42;
    memcpy(s_sd.mbr+446,(uint8_t[]){128,1,1,0,12,254,255,255,63,0,0,0,213,234,255,0},16);
    uint8_t *b=s_sd.boot;
    s_sd.mbr[510]=b[510]=85;s_sd.mbr[511]=b[511]=170;
    b[12]=2;b[13]=64;b[14]=32;b[16]=2;b[28]=63;
    b[32]=213;b[33]=234;b[34]=255;b[37]=8;b[44]=2;
    uint8_t mbr[512];
    assert(!attempt() && sd_propose(&s_sd,mbr));
    memcpy(s_sd.mbr,mbr,512);
    assert(attempt());
    for(damage=0;damage<8;damage++)assert(!attempt());
    damage=-1;
    dirty=true;assert(!attempt());dirty=false;
    pending=true;assert(!attempt());pending=false;
    core=10;assert(!attempt());core=1;
    for(swap=2;swap<=5;swap++)assert(!attempt());
    swap=0;assert(attempt());
    assert(setup_stage(s_sd.cid) && attempt()==1);
    dirty=true;assert(!attempt());installer=true;assert(attempt()==1);
    damage=1;assert(attempt()==1);damage=-1;
    FILE *f=fopen("sb","rb");assert(f && fread(volume,1,1024,f)==1024);fclose(f);
    assert(attempt()==2);
    volume[1023]^=1;assert(attempt()==1);
    volume[104]^=1;assert(!attempt());volume[104]^=1;volume[1023]^=1;
    s_sd.cid[0]=43;assert(!attempt());
    memset(volume,0,1024);assert(attempt()==1);
    uint8_t old[16];assert(setup_pending(old) && old[0]==42);
    assert(setup_stage(s_sd.cid) && setup_pending(old) && old[0]==43);
    assert(!linux_identity(old,volume));
    puts("PASS preview, layout, all eight header sectors, dirty state, journal, active core, CID changes, blank/torn retry, intact boot, replacement");
}
'''
with tempfile.TemporaryDirectory() as temp:
    d = Path(temp)
    with Path(sys.argv[2] if len(sys.argv)>2 else '.work/distro59/root.ext4').open('rb') as f:
        f.seek(1024)
        (d/'sb').write_bytes(f.read(1024))
    (d/'preview.c').write_text(source)
    sp.run(['cc','-std=gnu11','-Wall','-Werror','-DLINUX_ID_PATH="id"',
            '-fsanitize=address,undefined','-I',main,'preview.c',main/'sdplan.c','-o','preview'],cwd=d,check=True)
    sp.run(['./preview'],cwd=d,check=True)
