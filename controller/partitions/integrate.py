from pathlib import Path
import sys,shutil
here=Path(__file__).resolve().parent
main=Path(sys.argv[1]).resolve()/'main'
assert main.parent.parent==here.parents[1]/'.work'
def edit(file,old,new):
    p=main/file
    s=p.read_text()
    assert s.count(old)==1,old
    p.write_text(s.replace(old,new))
for f in ['sdplan.c','sdplan.h','manage.h','backup.inc','manage.inc','menu.inc','web.inc','recovery.c','recovery.h','writer.inc','remount.inc','metadata.c','metadata.h','tools26.inc','endpoint.inc','repair.inc','jobs.inc','journal.c','journal.h']:
    shutil.copy(here/f,main/f)
ext=here.parent/'extent'
checks=(ext/'extent.c').read_text().split('static uint32_t le16')[0].split('#include <string.h>')[1]
identity=(ext/'extent_sd.inc').read_text().split('bool sd_extent_fresh')[0]
with (main/'sd.c').open('a') as f:
    f.write('\n'+checks+identity+'\n#include "manage.inc"\n')
edit('CMakeLists.txt','"sd.c"','"sd.c" "sdplan.c" "recovery.c"')
def menu(old,new): edit('menu.c',old,new)
menu('S_CARD1, S_REFRESH','S_CARD1, S_PART, S_REFRESH')
menu('case S_REFRESH: snprintf','case S_PART: snprintf(t,n,"SD partitions + backup"); break;\n    case S_REFRESH: snprintf')
menu('static void home_render(void)\n{','#include "menu.inc"\n\nstatic void home_render(void)\n{')
menu('    /* the list */\n    int n = right_n();','''    if (kind == L_SET && part_open) {
        put(gr0,g0,"SD partitions",A_PATH,gw);
        for(int i=0;i<10;i++) put(gr0+1+i,g0,part_report.lines[i],A_ITEM,gw);
        put(gr0+12,g0,"Back to settings",A_SEL,gw);
        return;
    }
    /* the list */
    int n = right_n();''')
menu('int r = gr0 + S_N + 1;', 'int r = gr0 + S_N;')
menu('    case S_REFRESH:\n','    case S_PART: inspect_card(); break;\n    case S_REFRESH:\n')
menu('static void home_key(int k)\n{','''static void home_key(int k)
{
    if(part_open) {
        if(k==MENU_KEY_BACK || k==MENU_KEY_LEFT || k==MENU_KEY_SELECT) part_open=false;
        return;
    }''')
menu('static void home_reset(void)\n{','static void home_reset(void)\n{\n    part_open=false;')
edit('web.c','static esp_err_t h_card(httpd_req_t *req)','#include "web.inc"\nstatic esp_err_t h_card(httpd_req_t *req)')
edit('web.c','cfg.max_uri_handlers = 36;', 'cfg.max_uri_handlers = 37;')
edit('web.c','        {.uri = "/api/card",','        {.uri = "/api/partition", .method = HTTP_POST, .handler = h_partition},\n        {.uri = "/api/card",')
edit('web/index.html','    <h3>Network name</h3>',(here/'panel.html').read_text()+'    <h3>Network name</h3>')
with (main/'sd.c').open('a') as f:
    f.write('#include "freertos/FreeRTOS.h"\n#include "freertos/task.h"\n#include "writer.inc"\n')
card=(main/'cardfs.c').read_text()
start=card.index('bool card_begin_for(')
body=card.index('    static bool registered;',start)
stop=card.index('    if (ops_session_try(',body)
edit('cardfs.c',card[start:stop],'static void ensure_disk_registered(void)\n{\n'+card[body:stop]+'}\n\n'+card[start:body]+'    ensure_disk_registered();\n')
with (main/'cardfs.c').open('a') as f:
    f.write('\n#include "remount.inc"\n')
edit('cardfs.c','    ensure_disk_registered();\n    if (ops_session_try(user, 1500, msg, n) != OPS_OK) return false;', '    if (ops_session_try(user, 1500, msg, n) != OPS_OK) return false;\n    ensure_disk_registered();')
import os
write=os.environ.get('TL_MBR_WRITE')=='1'
edit('CMakeLists.txt','"recovery.c"','"recovery.c" "metadata.c"')
edit('CMakeLists.txt','REQUIRES console','REQUIRES mbedtls console')
if write:
    with (main/'CMakeLists.txt').open('a') as f:
        f.write('\ntarget_compile_definitions(${COMPONENT_LIB} PRIVATE TL_MBR_WRITE=1)\n')
with (main/'sd.c').open('a') as f:
    f.write('#include "tools26.inc"\n')
edit('web.c','#include "web.inc"','#include "web.inc"\n#include "endpoint.inc"')
edit('web.c','cfg.max_uri_handlers = 37;', 'cfg.max_uri_handlers = 38;')
edit('web.c','        {.uri = "/api/partition",','        {.uri = "/api/sd-tools", .method = HTTP_POST, .handler = h_tools},\n        {.uri = "/api/partition",')
edit('web/index.html','    <h3>Network name</h3>',(here/'tools.html').read_text().replace('WRITE_ENABLED',str(write).lower())+'    <h3>Network name</h3>')
edit('web.c','cfg.stack_size = 8192;', 'cfg.stack_size = 12288;')
edit('web.c','#include "web.inc"','#include "jobs.inc"\n#include "web.inc"')
edit('web.c','cfg.max_uri_handlers = 38;', 'cfg.max_uri_handlers = 39;')
edit('web.c','        {.uri = "/api/sd-tools",','        {.uri = "/api/sd-job", .method = HTTP_GET, .handler = h_sd_status},\n        {.uri = "/api/sd-tools",')
if write:
    # The HTTP task can now receive unrelated commands while a job owns SD.
    edit('web.c','    if (!next) return send_result(req, false, "this board',
         '    if (atomic_load(&job_phase)==RUNNING) return send_result(req,false,"Card operation running",-1);\n    if (!next) return send_result(req, false, "this board')
    edit('web.c','static esp_err_t h_link_post(httpd_req_t *req)\n{',
         'static esp_err_t h_link_post(httpd_req_t *req)\n{\n    if (atomic_load(&job_phase)==RUNNING) return send_result(req,false,"Card operation running",-1);')
    # After an uncertain write a damaged MBR may itself prevent mounting.
    # Require an inspection attempt, then allow explicit recovery only.
    edit('jobs.inc','static bool inspect_required;', 'static bool inspect_required, recovery_only;')
    edit('web.inc','    if(!report.lines[9][0]) return send_result(req,false,report.lines[0],-1);\n    if(report.saved || !strncmp(report.lines[9],"DOS mounted.",12))inspect_required=false;', '''    if(report.lines[9][0] || !strcmp(report.lines[0],"SDHC/SDXC identity or read check failed")){
        recovery_only=strncmp(report.lines[9],"DOS mounted.",12)!=0;
        inspect_required=false;
    }
    if(!report.lines[9][0])return send_result(req,false,report.lines[0],-1);''')
    edit('endpoint.inc','    if(!strcmp(q,"backup")){','''    if(recovery_only && strncmp(q,"RESTORE-ORIGINAL&",17) && strncmp(q,"REPAIR-DOS&",11))
        return send_result(req,false,"Inspect DOS or restore the verified original",-1);
    if(!strcmp(q,"backup")){''')
edit('CMakeLists.txt','"metadata.c"','"metadata.c" "journal.c"')
edit('storage.c','.format_if_mount_failed = 1,','.format_if_mount_failed = 0,')
edit('main.c','    storage_init();','    extern void sd_jobs_init(bool);\n    sd_jobs_init(storage_init());')
for f in ('ops.c','sd.c','cardfs.c'):
    p=main/f
    p.write_text('#include "journal.h"\n'+p.read_text())
for op in ('ops_load','ops_flash_write','ops_reload','ops_erase','ops_user_scan'):
    raw=(main/'ops.c').read_text()
    i=raw.index('bool '+op+'(')
    j=raw.index('return false;',raw.index('if (!take(',i))+len('return false;')
    limit='len' if op=='ops_user_scan' else 'n'
    edit('ops.c',raw[i:j],raw[i:j]+'''
    if (journal_pending()) {
        snprintf(msg, '''+limit+''', "Inspect SD card before continuing");
        give();
        return false;
    }''')
edit('cardfs.c','    ensure_disk_registered();\n    shell_reset_state();','''    if(journal_pending()){
        snprintf(msg,n,"Inspect SD card before continuing");
        ops_session_end();
        return false;
    }
    ensure_disk_registered();
    shell_reset_state();''')
for signature in ['bool sd_write(uint32_t lba, const uint8_t *buf)','bool sd_write_buf(uint32_t lba)']:
    edit('sd.c',signature+'\n{',signature+'\n{\n    if(journal_pending())return false;')
edit('web.c','    if (!next) return send_result(req, false, "this board','    if (journal_pending()) return send_result(req,false,"SD recovery pending",-1);\n    if (!next) return send_result(req, false, "this board')
