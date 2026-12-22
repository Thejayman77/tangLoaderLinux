"""Quick local checks using a disposable command directory."""
import gzip
import subprocess
import tempfile
from catalog import Path, catalog

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    base=root/'lil'
    (base/'repo').mkdir(parents=True)
    (base/'installed').mkdir()
    for name,data in catalog().items():
        (base/name).write_bytes(data)
    # macOS ln has no -T. The on-board check exercises BusyBox ln -T.
    script=(base/'pkg').read_text().replace('bin=/usr/tl59',f'bin={root}').replace(
        'ln -sT ', 'ln -s ').replace('ln -T ', 'ln ').replace('command -v "$name"', 'false').replace(
        '            sync','            :')
    def run(*args,ok=True):
        p=subprocess.run(['sh','-c',script,'pkg',*args],capture_output=True,text=True)
        assert (p.returncode==0)==ok,(args,p.stdout,p.stderr)
        return p.stdout
    assert 'available' in run('list')
    # Fake the transport only. The normal hash gate and install path still run.
    # wget arguments are -T 30 -q -O DEST URL
    script = 'wget() { cp "${6#http://mirror}" "$5"; }\n' + script
    mirror=root/'raw'
    mirror.write_bytes(b'wrong download')
    run('get','spark','http://mirror'+str(mirror),ok=False)
    assert not (root/'spark').exists()
    mirror.write_bytes(gzip.decompress((base/'repo/spark.gz').read_bytes()))
    run('get','spark','http://mirror'+str(mirror))
    run('verify','spark')
    run('remove','spark')
    run('install','../cal',ok=False)
    run('remove','lua',ok=False)
    run('install','cal')
    run('install','cal')
    run('verify','cal')
    assert '29' in subprocess.check_output(['lua',root/'cal','2','2028'],text=True)
    assert 'current' in run('update','cal')
    run('update','lua',ok=False)
    import hashlib
    index=base/'repo/index'
    prev=base/'repo/index.previous'
    prev.write_bytes(index.read_bytes())
    old=(root/'cal').read_bytes()
    new=old+b'\n-- test update\n'
    index.write_text(index.read_text().replace('cal optional 1.0 '+hashlib.sha256(old).hexdigest(),
        'cal optional 1.1 '+hashlib.sha256(new).hexdigest()))
    run('update','cal',ok=False)
    assert (root/'cal').read_bytes()==old
    (base/'repo/cal.gz').write_bytes(gzip.compress(new))
    (root/'cal').write_bytes(b'local')
    run('update','cal',ok=False)
    assert (root/'cal').read_bytes()==b'local'
    (root/'cal').write_bytes(old)
    assert 'Updated' in run('update','cal')
    run('verify','cal')
    run('remove','cal')
    assert not (root/'cal').is_symlink()
    (root/'cal').write_text('occupied')
    run('install','cal',ok=False)
    assert (root/'cal').read_text()=='occupied'
    (base/'repo/guess.gz').write_bytes(gzip.compress(b'changed'))
    run('install','guess',ok=False)
    assert not (root/'guess').is_symlink()
    run('install','mandel')
    (root/'mandel').write_text('edited')
    run('remove','mandel',ok=False)
    assert (root/'mandel').read_text()=='edited'
    print('Catalog, install, verify, remove, conflicts and checksum checks passed')
