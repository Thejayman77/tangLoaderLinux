"""Inventory every mapped RAM. Reject all unaudited block output pipelines."""
from pathlib import Path
import re,sys
from ram_mux import muxes

ram=re.compile(r'^  (SDPBX9|SDPB|DPBX9|DPB|SPX9|SP|pROMX9|pROM|ROMX9|ROM|RAM16\w*)\s+(\S+)\s*\(\n(.*?)^\);[^\n]*\n((?:defparam [^\n]+\n)*)',re.M|re.S)
mode=re.compile(r"\.READ_MODE_?([01]?)\s*=\s*([^;]+)")
def inventory(net):
    result=[]
    for m in ram.finditer(net):
        kind,name,ports,params=m.groups()
        modes=mode.findall(params)
        if kind.startswith('RAM16'):continue
        pipeline=any(v.strip() not in ('0',"1'b0","1'h0") for n,v in modes)
        stem=re.sub(r'_\d+_\d+_s$','',name)
        base=stem.lstrip(chr(92))
        if len(base)%2 and base[:len(base)//2]==base[len(base)//2+1:]:
            base=base[:len(base)//2]
        # Array depth is the penultimate suffix, width the last.
        select=base+'_ADBREG_G' 
        risk='pipeline' if pipeline else 'direct'
        if pipeline and (select in net or re.search(r'_[1-9]\d*_\d+_s$',name)):
            risk='selector'
        result.append((kind,name,risk,ports,params))
    flags=muxes(net,result)
    return [(k,n,'mux' if n in flags else r,c,p) for k,n,r,c,p in result]
def check(path):
    net=Path(path).read_text()
    rows=inventory(net)
    assert len(rows)==len(re.findall(r'^  (?:SDPB|DPB|SP|pROM|ROM)(?:X9)?\s+',net,re.M)), 'unparsed block RAM'
    assert len(rows)>0
    for kind,name,risk,ports,params in rows:
        print(kind,name,risk)
        if risk!='direct':
            # Only the single, full-depth OSD attribute RAM is approved.
            assert name=='att_mem_att_mem_0_0_s' and kind=='SDPB' and risk=='pipeline',name
            assert '.CEB(VCC)' in ports and '.OCE(VCC)' in ports and 'at2[7:0]' in ports
            assert net.count('SDPB att_mem_')==1 and 'att_mem_ADBREG' not in net
    from scan_byte_enables import scan
    risks=list(scan(net))
    assert not risks,risks
    for suffix,k,flags in [('l1_byte','SDPB',['.BIT_WIDTH_0=8;','.BIT_WIDTH_1=8;']),('boot_byte','SP',['.BIT_WIDTH=8;',".WRITE_MODE=2'b01;"])]:
        lanes=[r for r in rows if r[1].endswith('.'+suffix)]
        assert len(lanes)==4
        for h,(kind,name,risk,ports,params) in enumerate(lanes):
            assert kind==k and name==f'\\lane[{h}].{suffix}' and risk=='direct'
            assert all(flag in params for flag in flags)
            assert f'[{8*h+7}:{8*h}]' in ports
            if k=='SDPB':
                assert '.ADB({GND,dataCache_1_io_cpu_execute_address[11:2],GND,GND,GND})' in ports
                assert f'.CEA(\\lane[{h}].write_lane )' in ports
            else:assert f'.WRE(soc_probe_ram_we[{h}])' in ports
    stages=re.findall(r'  DFFE stageB_dataReadRsp_0_(\d+)_s\d+ \(\s*\.Q\([^)]+\),\s*\.D\(ways_0_data_rd_data\[(\d+)\]\),\s*\.CLK\(clk48\),\s*\.CE\((\w+)\)',net)
    assert len(stages)==32 and len({s[-1] for s in stages})==1,stages
    assert sorted(int(i) for i,b,_ in stages if i==b)==list(range(32))
    print('PASS',len(rows),'block RAMs, no independent in-block masks, four lanes each in SRAM and L1, 32 external stage B DFFEs')
if __name__=='__main__':
    if sys.argv[1]=='--scan':
        for name in Path(sys.argv[2]).read_text().splitlines():
            net=Path(name).read_text(errors='replace')
            rows=inventory(net)
            count=len(re.findall(r'^  (?:SDPB|DPB|SP|pROM|ROM)(?:X9)?\s+',net,re.M))
            assert count==len(rows),(name,count,len(rows))
            print(name,len(rows),*(r[1]+':'+r[2] for r in rows if r[2]!='direct'),sep='\t',flush=True)
    else:check(sys.argv[1])
