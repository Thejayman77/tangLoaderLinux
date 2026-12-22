"""Recreate the trial from a private baseline and export a reviewable delta."""
import difflib, shutil, subprocess, sys, tempfile
from pathlib import Path
base=Path(sys.argv[1])
out=Path(sys.argv[2])
src=Path('controller')
files=['main/'+n for n in ['CMakeLists.txt','web/index.html','sd.c','web.c','menu.c','cardfs.c','ops.c','storage.c','main.c']]
with tempfile.TemporaryDirectory(dir='.work') as tmp:
    snap=Path(tmp)
    for n in files:
        (snap/n).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy(base/n,snap/n)
    def apply(path):
        subprocess.run(['git','apply',str(path.resolve())],cwd=snap,check=True)
    files+=['main/'+n for n in ['sdplan.c','sdplan.h','manage.h','manage.inc','backup.inc','web.inc','menu.inc','recovery.c','recovery.h','writer.inc','remount.inc','metadata.c','metadata.h','tools26.inc','endpoint.inc','repair.inc','jobs.inc','journal.c','journal.h']]
    patch=src/('partitions-write.patch' if out.name.endswith('-write') else 'partitions.patch')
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
