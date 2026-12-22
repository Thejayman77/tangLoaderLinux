"""Run the loader's existing regressions against the integrated S3 sources."""
import os, subprocess as sp, sys, tempfile
from pathlib import Path

stage=Path(sys.argv[1]).resolve()
bundle=sys.argv[2] if len(sys.argv)>2 else 'TLU55.TLX'
if bundle not in ('TLU55.TLX','TLU77.TLX'): raise ValueError(bundle)
loader=Path(os.environ.get('TANGLOADER',Path.home()/'gen_dev/tangLoader'))
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    # Copy the tested sources. The upstream scripts resolve their own paths.
    import shutil
    shutil.copytree(stage/'main',root/'main')
    tools=root/'tools'
    tools.mkdir()
    for name in ('menu_contention_test.py','menu_poll_test.py','phase1_page_test.js','rominfo_batch_test.js'):
        data=(loader/'tools'/name).read_text()
        if name=='menu_contention_test.py' and bundle=='TLU77.TLX' and 'static bool importing;' not in data:
            data=data.replace('static ops_result_t result_next;', """
#include <stdlib.h>
typedef struct { int unused; } app_list, dos_list;
static dos_list *games;
static bool have_dos_game, importing;
#define card_importing() importing
#define set_apps(p) ((void)(p))
#define read_apps() NULL
#define read_dos() NULL
#define dos_installed() false
static ops_result_t result_next;""")
            data=data.replace('ms == 200','ms == (importing ? 10 : 200)')
            data=data.replace('    s_art.on=true; s_art.shown=2;', """
    importing=true; busy=false;
    assert(poll_start(&busy)==20 && busy && s_gone_polls==1);
    importing=false;
    s_art.on=true; s_art.shown=2;""")
        if name=='rominfo_batch_test.js':
            # The manager adds inline scripts before the main web script.
            data=data.replace("html.split('<script>')[1]", "html.split('<script>').find(s=>s.includes('const ART_W='))")
        if name=='menu_poll_test.py':
            # Preserve V2 assertions for non-Linux cores. Stub only new dependencies.
            data=data.replace('#define shell_cmd(a,b,c) ((void)0)', '''#define shell_cmd(a,b,c) true
#define ops_session_end() ((void)0)
#define osd_forget() ((void)0)
#define reload_requested(id) false
#define allow_reload(t) false
#define reload_count 0u
#define live_flags 0
#define lease_checking() false
#define lease_dirty() false
#define lease_next_check() 0
#define osd_sd_active() false
#define osd_sd_tick(a) (a)
#define tl_bridge_poll(...) false
#define tl_bridge_stop() ((void)0)
#define fast55 false
#define TL_NORMAL "0:/ROMS/LINUX/TLU55.TLX"
#define OSD_RESET 3
#define OSD_SAVE_EXIT 4
#define ops_generation() generation
#define tl_launch_finished() false
#define lease_active() false
static bool dos_direct;
static uint32_t dos_generation;''')
        (tools/name).write_text(data.replace('TLU55.TLX',bundle))
        sp.run([sys.executable if name.endswith('.py') else 'node',tools/name],cwd=root,check=True)
    path_test=r'''
#include <assert.h>
#include <string.h>
#include "linux_setup.h"
typedef struct { int fattrib; } FILINFO;
typedef enum { FR_OK, FR_DISK_ERR, FR_NO_PATH, FR_NO_FILE, FR_INVALID_OBJECT } FRESULT;
#define AM_DIR 16
static int mode;
static FRESULT f_stat(const char *name,FILINFO *info){
    assert(!strcmp(name,"0:/ROMS/LINUX"));
    info->fattrib=mode==4 ? 0 : AM_DIR;
    return mode==4 ? FR_OK : mode;
}
#include "bundles.inc"
int main(void){
    assert(!strcmp(TL_NORMAL,"0:/ROMS/LINUX/TLU55.TLX"));
    assert(!strcmp(TL_CHECK,"0:/ROMS/LINUX/CHECK.TLX"));
    for(mode=0;mode<=4;mode++)for(int check=0;check<2;check++){
        const char *p=NULL;
        assert(linux_bundle_path(true,check,&p)==FR_OK && !strcmp(p,"0:/ROMS/LINUX/INSTALL.TLX"));
        p=NULL;
        FRESULT r=linux_bundle_path(false,check,&p);
        if(mode==1 || mode==4) {assert(r==mode && p==NULL);continue;}
        assert(!r);
        if(mode==0)assert(!strcmp(p,check?TL_CHECK:TL_NORMAL));
        else assert(!strcmp(p,check?"0:/ROMS/ARCADE/CHECK.TLX":"0:/ROMS/ARCADE/TLU55.TLX"));
    }
    puts("PASS Linux folder, existing boot/check, installer isolation, ambiguous media refused");
}
'''
    sp.run(['cc','-I',root/'main','-x','c','-','-o','routes'],input=path_test.replace("TLU55.TLX",bundle),text=True,cwd=root,check=True)
    sp.run(['./routes'],cwd=root,check=True)
