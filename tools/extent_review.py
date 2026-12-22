"""Recreate the trial from a private baseline and export a reviewable delta."""
import difflib, shutil, subprocess, sys, tempfile
from pathlib import Path
base=Path(sys.argv[1])
out=Path(sys.argv[2])
src=Path('controller')
native=out.name=='extent-s3-native'
files=['main/'+n for n in ['CMakeLists.txt','cardfs.c','sd.c','sd.h','menu.c','ops.c']]+['docs/CORE_PROTOCOL.md','docs/SHELL.md']
if native: files+=['main/main.c','main/web.c','main/storage.c']
with tempfile.TemporaryDirectory(dir='.work') as tmp:
    snap=Path(tmp)
    for n in files:
        (snap/n).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy(base/n,snap/n)
    def apply(path):
        subprocess.run(['git','apply',str(path.resolve())],cwd=snap,check=True)
    apply(src/'reboot.patch')
    files+=['main/'+n for n in ['extent.c','extent.h','extent_trial.inc','extent_file.inc','extent_sd.inc']]
    if native:
        files.remove('main/extent_file.inc')
        files+=['main/'+n for n in ['native.inc','references.inc','journal.c','journal.h','sdplan.c','sdplan.h']]
    patch=src/('native.patch' if native else 'extent.patch')
    with patch.open('w') as f:
        for n in files:
            old=(snap/n).read_text().splitlines(True) if (snap/n).exists() else []
            diff=list(difflib.unified_diff(old,(out/n).read_text().splitlines(True),'a/'+n if old else '/dev/null','b/'+n))
            if diff:
                f.write('diff --git a/'+n+' b/'+n+'\n')
                if not old:f.write('new file mode 100644\n')
                f.writelines(diff)
    apply(patch)
    for n in files:assert (snap/n).read_bytes()==(out/n).read_bytes(),n
    print('PASS review patch reproduces build inputs')
