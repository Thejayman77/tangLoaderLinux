"""Assemble CP66 only in the throwaway CP65 stage."""
from pathlib import Path
import shutil
import sys

src = Path(__file__).resolve().parent
manager = src.parents[1] / 'partitions'
out = Path(sys.argv[1]).resolve()
assert out.parent == src.parents[2] / '.work' and out.name.startswith('stage61.')
main = out / 'main'

def edit(name, old, new, count=1):
    path = main / name
    text = path.read_text()
    assert text.count(old)==count, (name, old, text.count(old))
    path.write_text(text.replace(old,new))

def append(name, text):
    with (main / name).open('a') as f:
        f.write('\n'+text+'\n')

for name in ('manage.h backup.inc manage.inc web.inc writer.inc remount.inc metadata.c '
             'metadata.h tools26.inc endpoint.inc repair.inc jobs.inc recovery.c recovery.h').split():
    shutil.copyfile(manager/name,main/name.replace('recovery.','table_recovery.'))
for name in ['native.inc','portable.h','binding.h']:
    shutil.copyfile(src/name,main/name)
for name in ['table_recovery.c','writer.inc','metadata.h']:
    if '"recovery.h"' in (main/name).read_text():
        edit(name,'"recovery.h"','"table_recovery.h"')
edit('sdplan.h','SD_LINUX_START = 16777216, ','')
edit('sdplan.h','length[4], free_sectors','length[4], proposed, free_sectors')
p=main/'sdplan.c'
t=p.read_text()
p.write_text('#include "portable.h"\n'+t[:t.index('    if(a.type[2]==0x83')]+
             (src/'plan.inc').read_text()+t[t.index('\nbool sd_propose'):])
edit('sdplan.c','put32(p+8,SD_LINUX_START);','put32(p+8,sd_plan(s).proposed);')
edit('table_recovery.c','SD_LINUX_START','sd_plan(s).proposed')
edit('tools26.inc','SD_LINUX_START','sd_plan(&ticket.approved).proposed')
edit('tools26.inc','lba==63','lba==sd_plan(&ticket.approved).start[0]')
edit('tools26.inc','if(!ops_session_begin(why,sizeof why))return false;',
     'if(!ops_session_begin(why,sizeof why))return false;\n    if(lease_active() || lease_dirty()){ops_session_end();return false;}')
edit('manage.inc','    uint8_t end[16];','''    if(p.eligible && !portable_volumes(s,read_checked))return false;
    uint8_t end[16];''')
edit('manage.inc','sd_plan(&a).valid && sd_plan(&a).start[0]==63 &&\n                sd_plan(&a).type[0]==12','sd_dos(&a)')
edit('manage.inc','strcpy(row[8],"Proposed LBAs 16777216 to 50331647");',
     'snprintf(row[8],60,"Proposed LBAs %u to %u",(unsigned)p.proposed,(unsigned)(p.proposed+SD_LINUX_LENGTH-1));')
for name,var in [('manage.inc','sd_plan(&a).start[0]'),('writer.inc','dos_lba'),('repair.inc','repair_first')]:
    edit(name,'card_partition_remount(&s_info)',f'card_partition_remount(&s_info,{var})')
    if name!='repair.inc':
        edit(name,'card_partition_remount(const sd_info_t *info)','card_partition_remount(const sd_info_t *info,uint32_t base)')
edit('remount.inc','const sd_info_t *info)','const sd_info_t *info,uint32_t base)')
edit('remount.inc','dos.volbase==63','dos.volbase==base')
edit('writer.inc','static bool table_snapshot','''static uint32_t dos_lba;
static bool recovery_record(sd_snapshot *,bool);
static bool table_snapshot''')
edit('writer.inc','    return read_checked(63,s->boot) && sd_extent_identity(end) && !memcmp(s->cid,end,16);','''    // A torn MBR cannot supply a trusted boot sector address.
    if(allow_ecc){
        static sd_snapshot saved_table;
        saved_table=*s;
        if(!recovery_record(&saved_table,false))return false;
        dos_lba=sd_plan(&saved_table).start[0];
    }else dos_lba=sd_plan(s).start[0];
    return dos_lba>=2 && read_checked(dos_lba,s->boot) &&
           (allow_ecc || portable_volumes(s,read_checked)) &&
           sd_extent_identity(end) && !memcmp(s->cid,end,16);''')
edit('writer.inc','    requested_write=saw_ecc=saw_data=false;',
     '    if(lease_active() || lease_dirty())goto end;\n    requested_write=saw_ecc=saw_data=false;')
edit('lease.c','#include "lease.h"','#include "lease.h"\n#include "portable.h"')
for var,n in [('image',1),('p',2)]:
    edit('lease.c',f'{var}->base==16777216 && {var}->count==33554432',
         f'portable_extent({var}->base,{var}->count)',n)
edit('extent_trial.inc','if (!native_confirm(e)', '''if ((proof && (proof->base!=e->base || proof->count!=e->count)) ||
        !native_confirm(e)''')
edit('cardfs.c','#include "linux_setup.h"','#include "binding.h"')
edit('cardfs.c','fs->volbase != 63 ||\n        !native_begin(e, s_sd.sectors)',
     '!native_begin(e, s_sd.sectors) ||\n        fs->volbase != sd_plan(&initial).start[0]')
edit('cardfs.c','    if(setup_new())return','    if(!location_ok(e,false,false))return 0;\n    if(setup_new())return')
edit('cardfs.c','    if(setup_volume(sb))return 2;','''    if(setup_volume(sb))return 2;
    if(!location_ok(e,false,true))return 0;''')
edit('cardfs.c','if(ok)memcpy(cid,e.cid,16);','if(ok)location_key(cid,&e);')
edit('cardfs.c','memcmp(trial.cid,approved,16)','!location_approved(&trial,approved)')
edit('cardfs.c','!setup_stage(approved)','!location_ok(&trial,true,false) || !setup_stage(approved)')
for val in ['false','true']:
    edit('cardfs.c',f'!setup_match(trial.cid,sb,{val})',
         f'!location_ok(&trial,{val},false) || !setup_match(trial.cid,sb,{val})')
for f in ['cardfs.c','cardfs.h']:
    for fun in ['card_setup_preview(','card_setup_install(const ']:
        edit(f,fun+'uint8_t cid[16]',fun+'uint8_t cid[32]')
edit('menu.c','uint8_t cid[16];','uint8_t cid[32];',2)
edit('menu.c','uint8_t approved[16];','uint8_t approved[32];')
edit('menu.c','setup_prompt.cid,cid,16','setup_prompt.cid,cid,32')
edit('menu.c','approved,setup_prompt.cid,16','approved,setup_prompt.cid,32')
p=main/'cardfs.c'
s=p.read_text()
a=s.index('static bool begin_session(')
b=s.index('    static bool registered;',a)
c=s.index('    if (ops_session_try(',b)
d=s.index('    shell_reset_state();',c)
p.write_text(s[:a]+'static void ensure_disk_registered(void)\n{\n'+s[b:c]+'}\n\n'+s[a:b]+s[c:d]+'    ensure_disk_registered();\n'+s[d:])
append('cardfs.c','#include "remount.inc"')
append('sd.c','''#include "portable.h"
#include "manage.inc"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "writer.inc"
#include "tools26.inc"''')
edit('CMakeLists.txt','"journal.c"','"journal.c" "table_recovery.c" "metadata.c"')
append('CMakeLists.txt','target_compile_definitions(${COMPONENT_LIB} PRIVATE TL_MBR_WRITE=1)')
edit('main.c','extern void journal_boot(bool);','extern void sd_jobs_init(bool);')
edit('main.c','journal_boot(mounted);','sd_jobs_init(mounted);')
edit('web.c','static esp_err_t h_card(httpd_req_t *req)','''#include "jobs.inc"
#include "web.inc"
#include "endpoint.inc"
static esp_err_t h_card(httpd_req_t *req)''')
edit('web.c','cfg.stack_size = 8192;', 'cfg.stack_size = 12288;')
edit('web.c','cfg.max_uri_handlers = 42;', 'cfg.max_uri_handlers = 48;')
edit('web.c','        {.uri="/api/linux-layout",','''        {.uri="/api/sd-job",.method=HTTP_GET,.handler=h_sd_status},
        {.uri="/api/sd-tools",.method=HTTP_POST,.handler=h_tools},
        {.uri="/api/partition",.method=HTTP_POST,.handler=h_partition},
        {.uri="/api/linux-layout",''')
edit('web.c','    if (!next) return send_result(req, false, "this board',
     '    if(journal_pending() || atomic_load(&job_phase)==RUNNING)return send_result(req,false,"Card operation pending",-1);\n    if (!next) return send_result(req, false, "this board')
edit('web.c','static esp_err_t h_link_post(httpd_req_t *req)\n{',
     'static esp_err_t h_link_post(httpd_req_t *req)\n{\n    if(journal_pending() || atomic_load(&job_phase)==RUNNING)return send_result(req,false,"Card operation pending",-1);')
edit('jobs.inc','static bool inspect_required;', 'static bool inspect_required, recovery_only;')
edit('web.inc','    if(!report.lines[9][0]) return send_result(req,false,report.lines[0],-1);\n    if(report.saved || !strncmp(report.lines[9],"DOS mounted.",12))inspect_required=false;', '''    if(report.lines[9][0] || !strcmp(report.lines[0],"SDHC/SDXC identity or read check failed")){
        recovery_only=strncmp(report.lines[9],"DOS mounted.",12)!=0;
        inspect_required=false;
    }
    if(!report.lines[9][0])return send_result(req,false,report.lines[0],-1);''')
edit('endpoint.inc','    if(!strcmp(q,"backup")){','''    if(recovery_only && strncmp(q,"RESTORE-ORIGINAL&",17) && strncmp(q,"REPAIR-DOS&",11))
        return send_result(req,false,"Inspect DOS or restore the verified original",-1);
    if(!strcmp(q,"backup")){''')
edit('web/index.html','    <h3>Network name</h3>',(manager/'panel.html').read_text()+
     (manager/'tools.html').read_text().replace('WRITE_ENABLED','true')+'    <h3>Network name</h3>')
# The release has no /api/tlro. Keep the physical handoff observable on serial.
begin='    if (!begin_session(OPS_OTHER,msg,n,ro ? &trial : NULL)) return false;'
edit('cardfs.c',begin,begin+r'''
    if(writing) printf("Linux launch %s before seal active=%d dirty=%d installer=%d\n",
                       path,lease_active(),lease_dirty(),lease_installer());''')
seal='        if (ok && ro && !trial_seal(&trial,writing?&checked:NULL)) {'
edit('cardfs.c',seal,r'''        if(ok && writing) printf("Linux %s bound at LBA %lu before seal\n",
                                 install?"setup":"identity",(unsigned long)trial.base);
'''+seal)
for p in main.iterdir():
    if p.suffix in ('.c','.h','.inc'):
        assert not any(k in p.read_text() for k in ['SD_LINUX_START','16777216','125042688']),p

# Linux owns one folder. Retain read compatibility with installed CP61 units.
edit('linux_setup.h','0:/ROMS/ARCADE/','0:/ROMS/LINUX/',3)
shutil.copyfile(src/'bundles.inc',main/'bundles.inc')
edit('cardfs.c','#include "binding.h"','#include "binding.h"\n#include "bundles.inc"')
def replace_span(file,start,end,replacement):
    data=(main/file).read_text()
    a=data.index(start)
    b=data.index(end,a)
    edit(file,data[a:b],replacement)

replace_span('cardfs.c','    bool ro = !nofile','    if(install !=', '''    check_image checked={0};
    bool request_rw=!strcasecmp(path,TL_NORMAL);
    bool checking=request_rw && lease_next_check();
    bool install=!strcasecmp(path,TL_INSTALL);
''')
edit('cardfs.c','    if(writing)ro=true;','    bool ro=writing;')
edit('cardfs.c','    if(checking){path="0:/ROMS/ARCADE/CHECK.TLX";ro=true;}','    if(checking)path=TL_CHECK;')
line='        if (r == FR_OK && !nofile) r = f_open(&f, path, FA_READ);'
edit('cardfs.c',line,'        if (r == FR_OK && writing) r = linux_bundle_path(install,checking,&path);\n'+line)
replace_span('menu.c','    /* Allow time for the bundle and CRC-checked reference sectors.',
             '    bool got = xSemaphoreTake(s_req_done,', '''    bool trial = !strcasecmp(rom,TL_NORMAL) || !strcasecmp(rom,TL_INSTALL);
''')
replace_span('menu.c','           (strcasecmp(s_last_rom,"0:/ROMS/ARCADE/TLRW.TLX")',
             '           (lease_dirty()', '           strcasecmp(s_last_rom,TL_NORMAL) ||\n')
