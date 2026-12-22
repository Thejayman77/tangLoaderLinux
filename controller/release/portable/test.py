"""Run the staged writer against mock SPI, including non-legacy DOS geometry."""
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

here=Path(__file__).resolve().parent
parts=here.parents[1]/'partitions'
main=Path(sys.argv[1]).resolve()/'main'
fixture=sys.argv[2:]
def run(src, files):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for h in ['ops.h','esp_timer.h','esp_random.h']:
            (d/h).touch()
        for h in ['manage.inc','writer.inc','tools26.inc','jobs.inc','repair.inc']:
            (d/h).write_bytes((main/h).read_bytes())
        (d/'test.c').write_text(src)
        sp.run(['cc','-std=gnu11','-Wall','-Werror','-fsanitize=address,undefined',
                '-DJOURNAL_ROOT="."','-I',d,'-I',main,'-I',parts,'test.c',
                *[main/f for f in files.split()],'-o','test'],cwd=d,check=True)
        sp.run(['./test'],cwd=d,check=True)

for first in (63,8192):
    offset=first-63
    base=16777216 if not offset else 16785408
    text=(parts/'test.c').read_text()
    text=text.replace('#include "meta_test.inc"',re.sub(r'\b(63|64|95|96|2143|4191|4195|4511|4575)\b',
        lambda m:str(int(m[0])+offset),(parts/'meta_test.inc').read_text()))
    text=text.replace('#include "exercise.inc"',(parts/'exercise.inc').read_text())
    text=text.replace('sector==63','sector=='+str(first)).replace('sector==96','sector=='+str(first+33)).replace('last_lba==96','last_lba=='+str(first+33))
    text=text.replace('b[28]=63;',f'le(b+28,{first});le(orig.mbr+454,{first});')
    text=text.replace('SD_LINUX_START',str(base)).replace('74711040',str(125042688-base-33554432))
    text=text.replace('const sd_info_t *i){','const sd_info_t *i,uint32_t start){assert(start=='+str(first)+');')
    # Variable CHS and disk capacity are legal. The empty slot must still be empty.
    text=text.replace('i=446;i<512','i=478;i<512').replace('card.sectors--;','card.sectors='+str(base+33554431)+';')
    text=text.replace("card.boot[fields[i]]=0","card.boot[fields[i]]=0;if(fields[i]==28)le(card.boot+28,0)")
    text=text.replace('66 MBR mutations','slot 3/4 and signature mutations')
    text=text.replace('le(card.mbr+470,64)',f'le(card.mbr+470,{first+1})')
    run('#include "portable.h"\nstatic bool lease_active(void){return false;}\nstatic bool lease_dirty(void){return false;}\n'+text,
        'sdplan.c table_recovery.c metadata.c journal.c')

# Test both page variants with the existing DOM harness.
with tempfile.TemporaryDirectory() as tmp:
    disabled=Path(tmp)/'preview.html'
    disabled.write_text((parts/'tools.html').read_text().replace('WRITE_ENABLED','false'))
    sp.run(['node',parts/'tools_test.js',disabled,main/'web/index.html'],check=True)

run((parts/'jobs_test.c').read_text().replace('#include "jobs.inc"',
     '#include "jobs.inc"\n_Static_assert(sizeof(recovery_only)>0,"recovery");'),
    'sdplan.c journal.c')

# Re-run the actual TV decision tree with a non-legacy card and sector base.
tv=(here.parent/'setup/tv.py').read_text()
tv=tv.replace('cid[16]','cid[32]').replace('memset(cid,7,16)','memset(cid,7,32)').replace('cid[15]==7','cid[31]==7')
tv=tv.replace('#include "native.inc"','#include "native.inc"\n#include "binding.h"')
tv=tv.replace('lba==63','lba==8192').replace('SD_LINUX_START','16785408')
tv=tv.replace('b[28]=63;', 'b[29]=32;s_sd.mbr[454]=0;s_sd.mbr[455]=32;')
tv=tv.replace('125042688','64000000')
tv=tv.replace('    assert(setup_stage(s_sd.cid) && attempt()==1);','''
    struct extent e={0};
    memcpy(e.cid,s_sd.cid,16);
    assert(native_begin(&e,s_sd.sectors) && e.base==16785408 && native_confirm(&e));
    uint8_t approval[32];
    location_key(approval,&e);
    assert(location_approved(&e,approval));
    e.base+=8192;
    assert(!native_confirm(&e) && !location_approved(&e,approval));
    e.base-=8192;
    assert(setup_stage(s_sd.cid) && !attempt()); // old pending record has no bound extent
    assert(location_ok(&e,true,false) && attempt()==1);
    s_sd.mbr[SD_SLOT+9]+=32; // same card, different aligned slot 3
    assert(!native_confirm(&e) && !attempt());
    s_sd.mbr[SD_SLOT+9]-=32;
    assert(attempt()==1);
    puts("PASS changed consent, relocated slot, unbound retry and stale extent refused");
''')
# Exercise the exact final post-stream condition, including short-circuit order.
line, = (x.strip() for x in (main/'cardfs.c').read_text().splitlines()
         if 'setup_match(trial.cid,sb,true)' in x)
condition=line.rstrip('){')+')'
assert 'setup_match(trial.cid,sb,true)' in condition and 'location_ok(&trial,true,false)' in condition
tv=tv.replace('    assert(attempt()==2);', """
    assert(attempt()==2);
    struct extent trial=e;
    const uint8_t *sb=volume;
    trial.base+=8192;
    assert(setup_match(trial.cid,sb,false));
    assert("""+condition+""");
    assert(setup_absent(LINUX_ID_PATH) && !setup_absent(TL_PENDING));
    trial.base=e.base;
    assert(!("""+condition+"""));
    assert(!setup_absent(LINUX_ID_PATH) && setup_absent(TL_PENDING));
    assert(!rename(LINUX_ID_PATH,TL_PENDING));
    puts("PASS moved extent leaves setup pending, original extent promotes");
""")
assert 'PASS moved extent' in tv
if (main/'reinstall.inc').exists():
    approval=next(line for line in (main/'cardfs.h').read_text().splitlines() if line.endswith('} linux_approval;'))
    tv=tv.replace('        if(s_view_setup){','        bool reinstall=reinstall_row(s_rsel);')
    tv=tv.replace('#include "linux_setup.h"', '#include "linux_setup.h"\n'+approval)
    tv=tv.replace('struct {uint8_t cid[32];','struct {linux_approval request;')
    tv=tv.replace('static int card_setup_preview(uint8_t cid[32],', """
static int s_rsel;
static bool reinstall_row(int i){return !s_view_setup && i==4;}
static bool setup_selected(bool r){return r?reinstall_row(s_rsel):s_view_setup && !s_rsel;}
static int card_setup_preview(linux_approval *request,""")
    tv=tv.replace('memset(cid,7,32)','memset(request->key,7,32)')
    tv=tv.replace('const uint8_t *cid){','const linux_approval *r){')
    tv=tv.replace('cid[31]==7','r->key[31]==7 && r->reinstall==!s_view_setup')
    early='    ok_preview=true;start(5);key(MENU_KEY_RIGHT);assert(!setup_prompt.step);'
    assert early in tv
    tv=tv.replace(early, """
    ok_preview=true;start(5);key(MENU_KEY_RIGHT);assert(setup_prompt.step==1);
    key(MENU_KEY_BACK);assert(!setup_prompt.step && !count);
    """)
    tv=tv.replace('    puts("PASS menu preview',"""
    ok_preview=1;s_view_setup=false;s_rsel=4;
    local_input=false;start(5);assert(!setup_prompt.step);local_input=true;
    start(5);
    int64_t deadline=setup_prompt.expires;
    now+=499999;key(MENU_KEY_RIGHT);
    assert(setup_prompt.step==1 && setup_prompt.expires==deadline);
    now++;key(MENU_KEY_RIGHT);assert(setup_prompt.step==2);
    now+=499999;key(MENU_KEY_SELECT);
    assert(setup_prompt.step==2 && setup_prompt.expires==deadline && count==1);
    now++;assert(setup_prompt.step==2 && count==1);
    key(MENU_KEY_BACK);assert(!setup_prompt.step && count==1);
    start(5);local_input=false;key(MENU_KEY_RIGHT);local_input=true;
    assert(!setup_prompt.step && count==1);
    start(5);now+=500000;key(MENU_KEY_RIGHT);key(MENU_KEY_SELECT);
    now=setup_prompt.expires;key(MENU_KEY_SELECT);
    assert(!setup_prompt.step && count==1);
    puts("PASS early local confirmations ignored, Back immediate, remote and expiry refused");
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;
    s_rsel=0;key(MENU_KEY_SELECT);assert(count==1);
    s_rsel=4;start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;
    local_input=false;key(MENU_KEY_SELECT);assert(count==1);local_input=true;
    start(5);now+=600000;key(MENU_KEY_RIGHT);now+=600000;key(MENU_KEY_SELECT);
    assert(count==2 && !setup_prompt.step);
    puts("PASS local reinstall, changed selection and remote refusal");
    puts("PASS menu preview""")
    tv=tv.replace('    int a=card_setup_preview(cid,msg,sizeof msg);',"""
    linux_approval request={0};
    int a=card_setup_preview(&request,msg,sizeof msg);
    memcpy(cid,request.key,32);""")
    tv=tv.replace('#include "native.inc"',"""
static bool sd_clear_linux_superblock(uint32_t b,uint32_t n,const uint8_t *cid){abort();}
#include "native.inc" """.rstrip())
    tv=tv.replace('static int attempt(void){','static int attempt(void){\n    (void)commit_setup;')
    tv=tv.replace('#include <assert.h>','#include <assert.h>\n#include <stdlib.h>')
    # Run the actual post-flush guard in the staged TV harness. Ordinary
    # transitions get a completed redraw and an idle sample after 600 ms.
    menu=(main/'menu.c').read_text()
    if 'static void setup_screen_poll(' in menu:
        guard=menu[menu.index('static void setup_screen_poll('):menu.index('static bool s_view_setup;')]
        tv=tv.replace('int64_t expires,earliest;', 'int64_t expires,earliest;bool armed;')
        tv=tv.replace('static void start(int id){',guard+'static void start(int id){')
        tv=tv.replace('now+=600000;', 'setup_screen_poll(true,true);now+=600000;setup_screen_poll(true,true);')
        tv=tv.replace('now+=500000;', 'setup_screen_poll(true,true);now+=500000;setup_screen_poll(true,true);')
        tv=tv.replace('now+=499999;', 'setup_screen_poll(true,true);now+=499999;setup_screen_poll(true,true);')
        tv=tv.replace('now++;key(MENU_KEY_RIGHT);','now++;setup_screen_poll(true,true);key(MENU_KEY_RIGHT);')
        tv=tv.replace('    int64_t deadline=setup_prompt.expires;', """
    now+=800000;setup_screen_poll(false,true);key(MENU_KEY_RIGHT);
    assert(setup_prompt.step==1 && !setup_prompt.earliest);
    setup_screen_poll(true,true);now+=500000;setup_screen_poll(true,true);
    key(MENU_KEY_RIGHT);assert(setup_prompt.step==2 && !setup_prompt.armed);
    now+=800000;key(MENU_KEY_SELECT);assert(count==1 && setup_prompt.step==2);
    setup_screen_poll(false,true);now+=800000;key(MENU_KEY_SELECT);
    assert(count==1 && !setup_prompt.earliest);
    setup_screen_poll(true,false);now+=800000;setup_screen_poll(true,false);
    key(MENU_KEY_SELECT);assert(count==1 && setup_prompt.step==2);
    setup_screen_poll(true,true);assert(setup_prompt.armed && count==1);
    key(MENU_KEY_BACK);assert(!setup_prompt.step && count==1);
    puts("PASS stalled redraw, failed write and held confirmation");
    start(5);
    int64_t deadline=setup_prompt.expires;""")
with tempfile.TemporaryDirectory() as tmp:
    script=Path(tmp)/'tv.py'
    script.write_text(tv)
    sp.run([sys.executable,script,main.parent,*fixture],check=True)
sp.run([sys.executable,here.parent/'setup/test.py',main.parent,*fixture],check=True)

# Compare the integrated writer and boot validator with the independent
# CP65 exhaustive search, including unordered slots and interior gaps.
layout=(here.parent/'layout/test.c').read_text()
layout=layout.replace('#include "inspect.inc"','''#include "inspect.inc"
#include "extent.h"
#include "native.inc"''')
layout=layout.replace('    assert(want==p.start && largest==p.largest);','''
    assert(want==p.start && largest==p.largest);
    memcpy(s.boot,boot[0],512);
    sd_layout plan=sd_plan(&s);
    assert(plan.proposed==want);
    uint8_t mbr[512];
    assert(sd_propose(&s,mbr)==!!want);
    if(!want)return;
    assert(!memcmp(s.mbr,mbr,478) && !memcmp(s.mbr+494,mbr+494,18));
    memcpy(card.mbr,mbr,512);
    struct extent e={0};
    memcpy(e.cid,card.cid,16);
    locked=true;
    assert(native_begin(&e,card.sectors) && e.base==want && e.count==33554432);
    assert(native_confirm(&e));
    card.mbr[440]^=1;
    assert(!native_confirm(&e));
    card.mbr[440]^=1;
    boot[3][510]^=1;
    assert(!native_confirm(&e));
    boot[3][510]^=1;
    locked=false;
    memcpy(card.mbr,s.mbr,512);
''')
run(layout,'sdplan.c')
