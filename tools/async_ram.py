"""Cross-reference mapped blocks and inferred source arrays. Screening, not an HDL parser."""
from pathlib import Path
import collections, functools, re, sys
from check_ram import ram

@functools.lru_cache(maxsize=512)
def source(path):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(errors='replace'),flags=re.S)

@functools.lru_cache(maxsize=None)
def classify(path,name):
    if not path.is_file():return 'missing'
    if path.suffix.lower() not in ('.v','.sv','.vh','.svh'):return 'language'
    text=source(path)
    # Only positively identify straightforward nonblocking array reads.
    expr=re.compile(r'\b'+re.escape(name)+r'\s*\[')
    reads=[]
    for line in re.split(r'[;\n]',text):
        match=expr.search(line)
        if not match:continue
        left=line[:match.start()]
        if re.search(r'\b(reg|logic|wire|bit)\b',left) and '=' not in left:continue
        if re.search(r'<=\s*$',left):reads.append('nba')
        elif '=' in left.replace('==','').replace('!=',''):reads.append('async?' if re.search(r'\b(assign|wire)\b',left) else 'inspect')
        elif not re.search(r'\]\s*(?:<=|=(?!=))',line):reads.append('inspect')
    return next((x for x in ('async?','inspect','nba') if x in reads),'unknown')

def screen(net):
    log=net.with_suffix('.log')
    refs=collections.defaultdict(set)
    if log.exists():
        for n,p in re.findall(r"""Extracting (?:RAM|ROM) for identifier '([^']+)'\("([^"]+)":""",log.read_text(errors='replace')):
            refs[n].add(Path(p))
    blocks=collections.Counter()
    text=net.read_text(errors='replace')
    modules=list(re.finditer(r'^module (\S+)',text,re.M))
    idx=0
    for m in ram.finditer(text):
        while idx+1<len(modules) and modules[idx+1].start()<m.start():idx+=1
        mod=modules[idx][1]
        kind,inst=m.group(1,2)
        if kind.startswith('RAM16'):continue
        stem=re.sub(r'_\d+_\d+_s$','',inst.lstrip(chr(92)))
        n=next((n for n in refs if stem==n+'_'+n),None)
        if n:
            matches=[]
            for path in refs[n]:
                if not path.is_file():continue
                for decl,body in re.findall(r'\bmodule\s+(\w+)\b(.*?)\bendmodule',source(path),re.S):
                    if re.fullmatch(re.escape(decl)+r'(?:_\d+)?',mod) and re.search(r'\b'+re.escape(n)+r'\s*\[',body):
                        matches.append(path)
            if len(matches)==1:
                path=matches[0]
                blocks[n,classify(path,n),str(path)]+=1
            elif len(refs[n])==1:
                path=next(iter(refs[n]))
                blocks[n,'unconfirmed-'+classify(path,n),str(path)]+=1
            else:blocks[n,'ambiguous',mod]+=1
        else:blocks[stem,'unresolved','-']+=1
    return blocks

if __name__=='__main__':
    if sys.argv[1]=='--gate':
        net=Path(sys.argv[2])
        seen=set()
        for (name,category,path),count in screen(net).items():
            if re.fullmatch(r'lane\[[0-3]\]\.(?:l1_byte|boot_byte)|slice\[[0-5]\]\.hist_ram|probe\[(?:[0-9]|1[012])\]\.event_ram',name):continue
            if name=='ram' and category=='nba' and Path(path).resolve()==Path('rtl/card_ro.sv').resolve():
                text=net.read_text()
                if count!=1 or any(f'defparam ram_ram_0_0_s.{field};' not in text
                        for field in ('BIT_WIDTH_0=8','BIT_WIDTH_1=8',"READ_MODE=1'b0")):
                    raise ValueError('review SD sector buffer mapping')
                continue
            if name=='RegFilePlugin_regFile':
                if category!='async?':raise ValueError((name,category,path))
                seen.add(name)
            elif category!='nba' or name not in 'att_mem banks_0 buf_mem cells chr_mem font map rep rom tail_bytes ways_0_tags'.split():
                raise ValueError(('unreviewed inferred RAM',name,category,path))
        if len(seen)!=1:raise ValueError(('mapped tests need review',seen))
        print('Mapped reads requiring equivalence tests:',sorted(seen))
        sys.exit()
    if sys.argv[1]=='--peers':
        root=Path(sys.argv[2])
        files=[root/l.split('\t')[0] for l in Path('evidence/boot3/scan.tsv').read_text().splitlines()]
    else:files=[Path(sys.argv[1])]
    for net in files:
        for (name,category,path),count in sorted(screen(net).items()):
            print(net,name,category,count,path,sep='\t')
