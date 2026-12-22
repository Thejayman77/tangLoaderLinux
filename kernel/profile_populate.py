"""Create a populated private regular-file clone using the ext4 allocator."""
import os,subprocess as sp,re
from pathlib import Path
root=Path('.work/rw39').resolve()
tools=Path(os.getenv('E2FSPROGS',root.parent/'native/e2fsprogs/1.47.4'))
os.environ['DYLD_LIBRARY_PATH']=str(tools/'lib')+':/opt/homebrew/opt/gettext/lib'
os.chdir(root)
assert Path('blank.ext4').is_file() and not Path('blank.ext4').is_symlink()
os.mkdir('pop')
sp.run(['cp','-c','blank.ext4','pop/pop.ext4'],check=True)
os.chdir('pop')
def debug(args):
    return sp.check_output([tools/'sbin/debugfs','-w',*args,'pop.ext4'],text=True)
Path('small').write_text('Linux storage profile 39\n')
Path('empty').touch()
with open('commands','w') as f:
    for i in range(12):
        print('mkdir deep\ncd deep',file=f)
    for i in range(100):
        print(f'mkdir d{i}',file=f)
        for j in range(200):print(f'write small d{i}/file-{j:03}',file=f)
    print("cd /",file=f)
    for i in range(4):print(f'write empty /large{i}',file=f)
    for b in range(0,1024,16):
        for i in range(4):
            for j in range(b,b+16):print(f'bmap -a /large{i} {j}',file=f)
    for i in range(4):print(f'sif /large{i} size 4194304',file=f)
result=debug(['-f','commands'])
assert result.count('Allocated inode:')==20004
mapping=re.findall(r'bmap -a /large(\d) (\d+)\n(\d+)',result)
assert len(mapping)==4096,len(mapping)
with open('pop.ext4','r+b') as out:
    used=set()
    for i,j,block in mapping:
        b=int(block)
        assert 1<=b<4194304 and b not in used
        used.add(b)
        out.seek(b*4096)
        out.write((f'{i}-{j}'.encode()).ljust(4096,b'.'))
for i in range(4):
    blocks=[int(b) for k,j,b in mapping if int(k)==i]
    runs=1+sum(a+1!=b for a,b in zip(blocks,blocks[1:]))
    print('large',i,'blocks',len(blocks),'physical runs',runs)
    assert runs>=16
sp.run([tools/'sbin/e2fsck','-fn','pop.ext4'],check=True)
