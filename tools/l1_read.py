"""Drive split read qualifiers using the parent LUT in the actual mapped design."""
import re, sys
from pathlib import Path

def derive(net):
    parent, = [m for m in net.split('endmodule') if 'Ram_1w_1rs ways_0_data (' in m]
    inst=parent.split('Ram_1w_1rs ways_0_data (')[1].split(');')[0]
    pins=dict(re.findall(r'\.(\w+)\((\w+)\)',inst))
    name=pins['when_DataCache_l664']
    (cell,inputs,init), = re.findall(
        r"LUT2\s+(\w+)\s*\(\s*\.F\("+re.escape(name)+r"\),([^;]+)\);\s*defparam\s+\1\.INIT=4'h([0-9a-fA-F]);",parent)
    nets=dict(re.findall(r'\.I([01])\((\w+)\)',inputs))
    ports=['when_DataCache_l664_5','execute_to_memory_IS_DBUS_SHARING_8']
    if set(nets.values()) != {pins[p] for p in ports} or len(set(nets.values()))!=2:
        raise ValueError((pins,nets))
    cases=[[],[]]
    for n in range(4):
        values={nets[str(i)]:(n>>i)&1 for i in range(2)}
        cases[(int(init,16)>>n)&1].append(''.join(str(values[pins[p]]) for p in ports))
    if not all(cases):raise ValueError('constant read enable')
    print('Parent read LUT',cell,nets,init,cases,file=sys.stderr)
    return cases

def write_pin(net):
    # With the store mask asserted and refill low, both pin states
    # must give complementary results, consistently on all four lanes.
    ram=net.split('module Ram_1w_1rs (')[1].split('endmodule')[0]
    polarity=set()
    for i in range(4):
        out=re.escape(f'\\lane[{i}].write_lane')
        (inputs,bits),=re.findall(r"LUT4\s+\S+\s*\(\s*\.F\("+out+r"\s*\),([^;]+)\);\s*defparam\s+\S+\s*\.INIT=16'h([0-9a-fA-F]+);",ram)
        pins={name:1<<int(j) for j,name in re.findall(r'\.I([0123])\(([^)]+)\)',inputs)}
        mask=pins[f'dataCache_1_io_mem_cmd_payload_mask[{i}]']
        (port,)=[p for p in pins if re.fullmatch('stage0_dataColisions_0_[56]',p)]
        gate=pins[port]
        a,b=[(int(bits,16)>>idx)&1 for idx in (mask,mask|gate)]
        if a==b:raise ValueError('ambiguous write gate')
        polarity.add('wr' if b else '!wr')
    pin,=polarity
    print('Mapped CPU store pin',pin,file=sys.stderr)
    return pin

if __name__=='__main__':
    net=Path(sys.argv[1]).read_text()
    ram=net.split('module Ram_1w_1rs (')[1].split('endmodule')[0]
    (store,)=re.findall(r'input (stage0_dataColisions_0_[56]);',ram)
    print('`define STORE_PORT '+store)
    print('`define STORE_PIN '+write_pin(net))
    if '--split' not in sys.argv:sys.exit(0)
    low,high=derive(net)
    for i in range(2):
        def expr(values):
            v=[x[i] for x in values]
            return '('+''.join(f"checks%{len(v)}=={j}?1'b{b}:" for j,b in enumerate(v[:-1]))+f"1'b{v[-1]})"
        print(f"`define READ_PIN{i} (rd ? {expr(high)} : {expr(low)})")
