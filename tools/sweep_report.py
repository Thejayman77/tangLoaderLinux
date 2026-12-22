"""Compare zero settings and bracket the first observed errors per data bit."""
import csv
import sys


def summarize(records, output):
    groups={}
    phases=set()
    for row in csv.DictReader(records):
        phases.add(row['phase'])
        key=(row['sample'],int(row['islands']))
        tap=int(row['tap']) if row['delay']=='dynamic' else -1
        group=groups.setdefault(key,{})
        if tap in group:
            raise ValueError('duplicate sample')
        group[tap]=[int(row[f'DQ{i}']) for i in range(32)]
    if len(phases)!=1 or set(groups)!={(s,h) for s in ('early','falling') for h in (0,1)}:
        raise ValueError('expected one full temperature run')
    writer=csv.writer(output)
    writer.writerow(['phase','sample','islands','bit','static_zero','dynamic_zero','first_bad_tap',
                     'first_bad_nominal_ps','clean_taps_after_error','leading_edge_observation'])
    for (sample,islands),group in groups.items():
        if set(group)!=set(range(-1,128)):
            raise ValueError('incomplete sweep')
        for bit in range(32):
            bad=[t for t in range(128) if group[t][bit]]
            first=bad[0] if bad else None
            clean=128-first-len(bad) if bad else 0
            if not bad:
                note='clean through nominal 2286 ps'
            elif clean:
                note='nonmonotonic, repeat before interpreting'
            elif first==0:
                note='already failing at zero'
            else:
                note=f'first error between taps {first-1} and {first}'
            writer.writerow([next(iter(phases)),sample,islands,bit,group[-1][bit],group[0][bit],
                             first,18*first if bad else None,clean,note])


if __name__=='__main__':
    with open(sys.argv[1]) as data:
        summarize(data,sys.stdout)
