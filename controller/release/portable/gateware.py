"""Collect the routed project's inputs, recording later edits explicitly."""
import hashlib, shutil, subprocess as sp, sys, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from package import ROOT, WORK, require, core_header

stage=Path(sys.argv[1]).resolve()
gw=WORK/'net46/gateware'
fabric=WORK/'platform/fabric'
project=gw/'impl/gwsynthesis/project.prj'
fs=gw/'impl/pnr/project.fs'
core_header((WORK/'net46/linux.tlc').read_bytes())
files=[Path(e.attrib['path']) for e in ET.parse(project).iter('File')]
with tempfile.TemporaryDirectory(dir=stage) as name:
    temp=Path(name)
    out=temp/'source'
    out.mkdir()
    def add(src,dest):
        path=out/dest
        require(not path.exists() and src.is_file(),str(src))
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,path)
    def relative(src):
        for base,folder in ((gw,''),(ROOT/'rtl','rtl'),(fabric,'fabric'),(WORK/'card-ro','shell')):
            if src.is_relative_to(base):
                return (Path(folder)/src.relative_to(base)).as_posix()
        raise ValueError(src)
    newer=[]
    for f in files:
        add(f,relative(f))
        if f.stat().st_mtime>fs.stat().st_mtime: newer.append(relative(f))
    require(set(newer)<={'rtl/keyboard.v'},'changed FPGA sources '+str(newer))
    for f in ('term.sdc','session.cst','sipeed_tang_nano_20k_mem.init','sipeed_tang_nano_20k_rom.init'):
        add(gw/f,f)
    for f in ('video/hdmi_audio.tcl','video/hdmi/LICENSE','usb/vendor/LICENSE.host',
              'usb/vendor/LICENSE.phy','osd/font8x16.hex','osd/terminus/OFL.TXT','osd/terminus/README.txt'):
        add(fabric/f,'fabric/'+f)
    for f in ['litex','litedram','litex-boards']:
        add(WORK/f/'LICENSE','notices/'+f+'.txt')
    for f in ('check_route.py','check_capture.py','check_ram.py','ram_mux.py','setup.sh'):
        add(ROOT/'tools'/f,'tools/'+f)
    for f in ('atomic.h','full_ram.h','stream.c'):add(ROOT/'boot'/f,'boot/'+f)
    (out/'defines.v').write_text((gw/'defines.v').read_text().replace(str(fabric),'fabric'))
    lines=[]
    for line in (gw/'combined.tcl').read_text().splitlines():
        op,_,arg=line.partition(' ')
        if op in ('source','add_file'):
            line=op+' '+relative((gw/arg).resolve())
        lines.append(line)
    (out/'combined.tcl').write_text('\n'.join(lines)+'\n')
    # Resolve the nested HDMI Tcl in the export itself, without launching Gowin.
    script="""proc set_device args {}
proc set_option args {}
proc add_file args { puts [lindex $args end] }
proc run args {}
source combined.tcl
"""
    paths=sp.run(['tclsh'],cwd=out,input=script,capture_output=True,text=True,check=True)
    require(not paths.stderr,paths.stderr)
    entries=paths.stdout.splitlines()
    require(all((out/p).is_file() for p in entries),'unresolved FPGA input')
    require(sorted(entries)==sorted(['term.sdc','session.cst']+[relative(f) for f in files]),'unexpected synthesis inputs')
    (out/'README.txt').write_text("""Internal Linux SD source review. Target GW2AR-18C, Nano 20K.
From this folder run gw_sh combined.tcl in the project Gowin environment.
Then run python3 tools/check_route.py impl/pnr/project.tr,
python3 tools/check_capture.py impl and
python3 tools/check_ram.py impl/gwsynthesis/project.vg.
The Tcl and font references were made relative. The routed 2193 core
in the kit predates forward Delete support in rtl/keyboard.v. These are
current sources for the next build. Recheck timing and refresh controller
pins before substituting any new image. No dev console is included.
See tools/setup.sh for the pinned CPU and SoC generators.
""")
    paths=sorted(p for p in out.rglob('*') if p.is_file())
    (out/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(out))+'\n' for p in paths))
    archive=Path(shutil.make_archive(str(temp/'gateware'),'zip',out))
    with zipfile.ZipFile(archive) as z: require(z.testzip() is None,'bad FPGA archive')
    archive.replace(stage/'gateware-review.zip')
    print('PASS',len(entries),'Gowin inputs resolved, post-route edits',newer)
