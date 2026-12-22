"""Materialize only pinned Git inputs, never a working tree or a previous ZIP."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import subprocess as sp
from zipfile import ZipFile

LOADER = Path(os.environ.get('TANGLOADER', Path.home()/'gen_dev/tangLoader')).resolve()
PROFILE = 'f5d36d97cac61b6784c861cc4b14fbf019760ea6'
BASES = {
    'rc67': '9857d20c7a9b4b8bcfafd8e694c49e4581ae2abb',
    'rc97': '8790189a0778865a11fe3f8ff4e0a6287a01bb3a',
    'cp101': 'c03b9deb9a5509e231ee6d7d847f68d4aedc0a3d',
    # V2: portable profile folded into main (a46f608), V2 installer pins, DOS helper.
    'v2': 'e7fed7a593bdf1ebfc6e1568654f5456700c1c13',
}
INPUTS = ('main','CMakeLists.txt','partitions.csv','sdkconfig.defaults',
          'sdkconfig.defaults.esp32s3','sdkconfig.defaults.esp32p4','dependencies.lock')


def export(root, rev, *paths):
    data = sp.check_output(['git','-C',LOADER,'archive','--format=zip',rev,'--',*paths])
    with ZipFile(BytesIO(data)) as z:
        z.extractall(root)


def materialize(root, profile, portable=True):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError(f'Expected an empty build directory: {root}')
    export(root, BASES[profile], *INPUTS)
    if portable and profile not in ('rc67', 'v2'):
        for part in ('common', profile):
            patch = sp.check_output(['git','-C',LOADER,'show',
                                     f'{PROFILE}:release/linux-portable/{part}.patch'])
            # Do not let git apply discover the enclosing Linux repository.
            sp.run(['git','apply','--whitespace=error','-'],input=patch,cwd=root,
                   env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(root.parent)),check=True)


def compare(project, expected):
    def files(root):
        return {p.relative_to(root):p.read_bytes() for p in (root/'main').rglob('*') if p.is_file()}
    actual, wanted = files(project), files(expected)
    for key in actual.keys() | wanted.keys():
        if actual.get(key) != wanted.get(key):
            raise ValueError(f'Controller differs from Git profile: {key}')
    for name in INPUTS[1:-1]:
        if (project/name).read_bytes() != (expected/name).read_bytes():
            raise ValueError(f'Project setting differs from Git: {name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',choices=BASES)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--unit',action='store_true',help='Unmodified controller for Unit 1')
    args = parser.parse_args()
    materialize(args.directory,args.profile,portable=not args.unit)
