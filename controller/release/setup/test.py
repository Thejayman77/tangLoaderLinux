"""Use a temporary mock S3 store and the current guest installation assets."""
import hashlib
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zlib

main = Path(sys.argv[1]).resolve() / 'main'
test = Path(__file__).resolve().with_name('test.c')
with tempfile.TemporaryDirectory() as temp:
    d = Path(temp)
    package = Path(sys.argv[3] if len(sys.argv)>3 else '.work/distro59/INSTALL.TLX').read_bytes()
    assert len(package)>20 and zlib.crc32(package[4:])==int.from_bytes(package[:4],'little')
    (d/'proof').write_bytes(hashlib.sha256(package).digest()+package[:4])
    with Path(sys.argv[2] if len(sys.argv)>2 else '.work/distro59/root.ext4').open('rb') as f:
        f.seek(1024)
        (d/'sb').write_bytes(f.read(1024))
    sp.run(['cc','-std=gnu11','-Wall','-Werror','-I',main,'-fsanitize=address,undefined',
            f'-DINSTALL_LENGTH={len(package)}','-DLEASE_DIR="."',test,main/'lease.c','-o',d/'test'],check=True)
    sp.run(['./test','sb','proof'],cwd=d,check=True)

    # Reuse the existing reset model against the staged recovery and lease code.
    mocks = test.parents[2]/'shutdown'
    code = (mocks/'recovery_test.c').read_text()
    code = code.replace('#include "recovery.c"', '''
static bool shell_creg_block_read(int a,uint8_t *out,int n){
    assert(a==0xb40 && n==32);
    for(int i=0;i<n;i++){int v=regs[a+i];if(v<0)return false;out[i]=v;}
    return true;
}
#include "recovery.c"''')
    code = code.replace('    original();','''    original();
    stage();
    unlink(PATH);
    lease_boot(true);
    check_image installer={.base=16777216,.count=33554432,.length=INSTALL_LENGTH};
    FILE *f=fopen("proof","rb");
    assert(f && fread(installer.digest,1,32,f)==32 && fread(&installer.body,1,4,f)==4);
    fclose(f);
    regs[0xb18]=1;regs[0xb67]=0x40;regs[0xb1b]=1;
    for(int i=0;i<4;i++){
        regs[0xb1c+i]=(installer.body>>(8*i))&255;
        regs[0xb04+i]=(installer.length>>(8*i))&255;
    }
    assert(session_check_stage(card,&installer));
    lease_boot(true);
    card[0]++;
    uc++;assert(!session_recover(1,&flags,false));uc--;
    assert(lease_active() && session_recover(1,&flags,false));
    lease_boot(true);
    assert(lease_dirty() && lease_installer() && !lease_active());
    puts("PASS replaced card requires verified menu and leaves installer dirty");
''')
    (d/'reset.c').write_text(code)
    sp.run(['cc','-std=gnu11','-fsanitize=address,undefined','-I',main,'-I',mocks,
            f'-DINSTALL_LENGTH={len(package)}','-DLEASE_DIR="."',d/'reset.c','-o',d/'reset'],check=True)
    sp.run(['./reset'],cwd=d,check=True)
