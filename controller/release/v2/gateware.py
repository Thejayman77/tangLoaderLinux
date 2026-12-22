"""Flatten the shipped Linux core's Gowin project into one self-contained tree.

Usage: python3 -B controller/release/v2/gateware.py OUT

Reads the CP79 project in .work/color79/gateware (the one that routed the
shipped core/Linux.tlc), resolves every Gowin input through its Tcl, copies
the inputs into OUT with relative paths and records, for each file that came
from another repository, the commit whose blob is byte-identical. Writes
OUT/SOURCES.tsv and OUT/SHA256SUMS. Does not run Gowin.
"""
import hashlib, re, shutil, subprocess as sp, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT/'.work'
GW = WORK/'color79/gateware'
HOME = Path.home()
REPOS = {  # prefix of an absolute input path -> (label, repo, path inside repo)
    str(WORK/'platform/fabric'): ('tangLoader', HOME/'gen_dev/tangLoader', 'fabric'),  # placement label only
    str(HOME/'gen_dev/JSJ-DOSPGA-1.0/gowin/usb'): ('JSJ-DOSPGA-1.0', HOME/'gen_dev/JSJ-DOSPGA-1.0', 'gowin/usb'),
    str(ROOT/'rtl'): ('tangLoaderLinux', ROOT, 'rtl'),
}


BUILD_SH = """#!/bin/bash
# Build core/Linux.tlc from this tree. Needs Gowin V1.9.12.04 and a tangLoader
# checkout (for tools/fs2core.py): TANGLOADER=/path/to/tangLoader bash build.sh
set -euo pipefail
cd "$(dirname "$0")"
tree=$(pwd -P)
sed "s#@TREE@#$tree#" project/defines.v.in > project/defines.v
IDE=${GOWIN_EDA:-/Applications/GowinIDE.app/Contents/Resources/Gowin_EDA}/IDE
export DYLD_LIBRARY_PATH="$IDE/lib" DYLD_FRAMEWORK_PATH="$IDE/lib"
rm -rf impl
"$IDE/bin/gw_sh" combined.tcl > route.log 2>&1 || { grep -n ERROR route.log | head; exit 1; }
if grep -q "Cannot open file" route.log; then grep "Cannot open file" route.log; exit 1; fi
python3 "${TANGLOADER:-$HOME/gen_dev/tangLoader}/tools/fs2core.py" impl/pnr/project.fs --name 'Linux SD' -o Linux.tlc
shasum -a 256 Linux.tlc
"""


def fail(msg):
    sys.exit('FAIL ' + msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def blob(data):
    return sp.run(['git', 'hash-object', '--stdin'], input=data, capture_output=True, check=True).stdout.decode().strip()


FABRIC_BASE = '9857d20'  # tangLoader commit the .work/platform copy was pinned to


def fabric_edits():
    """tools/fabric.py's replace() calls, read without running the script."""
    import ast
    tree = ast.parse((ROOT/'tools/fabric.py').read_text())
    return [[a.value for a in n.args] for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'replace']


def derived_fabric(unit, shell=False):
    """Bytes of tangLoader FABRIC_BASE:fabric/unit after tools/fabric.py (and card_shell.py)."""
    s = sp.run(['git', '-C', HOME/'gen_dev/tangLoader', 'show', f'{FABRIC_BASE}:fabric/{unit}'],
               capture_output=True, text=True, check=True).stdout
    for u, old, new in fabric_edits():
        if u == unit:
            if s.count(old) != 1:
                fail(f'fabric.py edit does not apply to {unit}')
            s = s.replace(old, new)
    if shell:
        body = (ROOT/'tools/card_shell.py').read_text().split("s=p.read_text()\n", 1)[1].split("out=Path('.work/card-ro')")[0]
        g = {'s': s}
        exec(body, g)
        s = g['s']
    return s.encode()


def origin(path, data):
    """Return (label, commit, path-in-repo, at head) of the newest commit holding these bytes."""
    plat = str(WORK/'platform/fabric') + '/'
    if str(path).startswith(plat):
        unit = str(path)[len(plat):]
        if derived_fabric(unit) != data:
            fail(f'{path}: not tangLoader {FABRIC_BASE} + tools/fabric.py')
        edited = any(u == unit for u, _, _ in fabric_edits())
        return ('tangLoader', FABRIC_BASE + (' + tools/fabric.py' if edited else ''), 'fabric/' + unit, True)
    for prefix, (label, repo, sub) in REPOS.items():
        if str(path).startswith(prefix + '/'):
            rel = sub + str(path)[len(prefix):]
            want = blob(data)
            revs = sp.run(['git', '-C', repo, 'rev-list', 'HEAD', '--', rel], capture_output=True, text=True, check=True).stdout.split()
            for rev in revs:
                got = sp.run(['git', '-C', repo, 'rev-parse', f'{rev}:{rel}'], capture_output=True, text=True)
                if got.returncode == 0 and got.stdout.strip() == want:
                    head = sp.run(['git', '-C', repo, 'rev-parse', f'HEAD:{rel}'], capture_output=True, text=True).stdout.strip()
                    return label, rev[:12], rel, head == want
            fail(f'{path}: no commit in {label} holds these bytes')
    return None


def inputs():
    """Ask tclsh which files combined.tcl adds, with Gowin's commands stubbed."""
    stub = 'proc set_device args {}\nproc set_option args {}\nproc run args {}\n' \
           'proc add_file args { puts [file normalize [lindex $args end]] }\nsource combined.tcl\n'
    out = sp.run(['tclsh'], cwd=GW, input=stub, capture_output=True, text=True, check=True)
    if out.stderr:
        fail(out.stderr)
    return [Path(p) for p in out.stdout.split()]


def main(out):
    out = Path(out).resolve()
    if out.exists():
        fail(f'{out} exists')
    rows, names = [], {}
    def place(src):
        s = str(src)
        if src.is_relative_to(GW):
            return 'project/' + str(src.relative_to(GW))
        if src.is_relative_to(WORK/'card-ro'):
            return 'shell/' + src.name
        for prefix, (label, _, sub) in REPOS.items():
            if s.startswith(prefix + '/'):
                return label + '/' + sub + s[len(prefix):]
        fail(f'unmapped input {src}')
    files = inputs()
    font = Path(re.search(r'TL_FONT_HEX "([^"]+)"', (GW/'defines.v').read_text())[1])
    extra = [GW/n for n in ('sipeed_tang_nano_20k_mem.init', 'sipeed_tang_nano_20k_rom.init',
                            'sipeed_tang_nano_20k_sram.init')] + [font]
    for src in files + extra:
        dest = place(src)
        if dest == 'project/defines.v':
            rows.append('project/defines.v.in\tproject\t-\t-\tbuild.sh writes defines.v from it')
            continue
        if dest in names:
            fail(f'duplicate {dest}')
        data = src.read_bytes()
        names[dest] = src
        (out/dest).parent.mkdir(parents=True, exist_ok=True)
        (out/dest).write_bytes(data)
        o = origin(src, data)
        if o:
            rows.append(f'{dest}\t{o[0]}\t{o[1]}\t{o[2]}\t{"head" if o[3] else "older"}')
        elif dest.startswith('shell/'):
            if derived_fabric('shell/tl_shell.v', shell=True) != data:
                fail('shell/tl_shell.v is not 9857d20 + fabric.py + card_shell.py')
            rows.append(f'{dest}\ttangLoader\t{FABRIC_BASE} + tools/fabric.py + tools/card_shell.py\tfabric/shell/tl_shell.v\tderived')
        else:
            rows.append(f'{dest}\tproject\t-\t-\tgenerated or patched project file')
    # Rewrite the Tcl, the nested HDMI Tcl and defines.v to relative paths.
    tcl = []
    for line in (GW/'combined.tcl').read_text().splitlines():
        op, _, arg = line.partition(' ')
        if op in ('add_file', 'source'):
            src = (GW/arg).resolve() if not arg.startswith('/') else Path(arg)
            line = f'{op} {place(src)}'
        tcl.append(line)
    (out/'combined.tcl').write_text('\n'.join(tcl) + '\n')
    hdmi = WORK/'platform/fabric/video/hdmi_audio.tcl'
    (out/place(hdmi)).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(hdmi, out/place(hdmi))
    rows.append(f'{place(hdmi)}\t{"\t".join(map(str, origin(hdmi, hdmi.read_bytes())[:3]))}\tnested Tcl')
    # Gowin resolves $readmemh paths neither from the Tcl's folder nor from the
    # source file, so build.sh writes the absolute path into defines.v.
    defines = (GW/'defines.v').read_text().replace(str(font), '@TREE@/' + place(font))
    (out/'project/defines.v.in').write_text(defines)
    (out/'build.sh').write_text(BUILD_SH)
    (out/'build.sh').chmod(0o755)
    # The project folder keeps the generated LiteX init files next to the
    # netlist, where sipeed_tang_nano_20k.v reads them by bare name; Gowin
    # runs from OUT, so place copies there too.
    for n in ('sipeed_tang_nano_20k_mem.init', 'sipeed_tang_nano_20k_rom.init', 'sipeed_tang_nano_20k_sram.init'):
        shutil.copyfile(GW/n, out/n)
    (out/'SOURCES.tsv').write_text('file\tfrom\tcommit\tpath\tnote\n' + '\n'.join(sorted(rows)) + '\n')
    sums = sorted(p for p in out.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
    (out/'SHA256SUMS').write_text(''.join(f'{sha(p.read_bytes())}  {p.relative_to(out)}\n' for p in sums))
    print(f'PASS {len(files)} Gowin inputs, {len(rows)} recorded')


if __name__ == '__main__':
    main(sys.argv[1])
