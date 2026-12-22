from pathlib import Path
d=Path('.work/cardwrite')
s=(d/'boot.cpp').read_text().replace('card_model.h','card_rw_model.h')
i=s.index('switch(card.step++)')
j=s.index('pending|=2;',i)
s=s[:i]+r'''switch(card.step++){
                            case 0:rx="exec 3>/dev/tlcard\r";break;
                            case 1:card.save=true;card.stage=5;break;
                            case 2:rx="exec 3>&-; exec 3</dev/tlcard; cat /proc/cmdline /proc/sys/vm/dirty_bytes /proc/sys/vm/dirty_expire_centisecs /proc/sys/vm/dirty_writeback_centisecs\r";break;
                            case 3:card.save=true;card.stage=7;break;
                            case 4:rx="exec 3<&-; mount -t ext2 /dev/tlcard /mnt && cat /mnt/proof\r";break;
                            case 5:rx="echo before > /mnt/first && head -3 /proc/meminfo\r";break;
                            case 6:card.save=true;card.stage=1;card.since=t;break;
                            case 7:rx="reboot -f\r";card.stage=4;break;
                            default:throw std::runtime_error("unexpected prompt");
                            }
                            '''+s[j:].replace("pending|=2;", "if(!rx.empty())pending|=2;",1)
i=s.index('        c.eval();\n        c.debugCd_external_clk=1;')
s=s[:i]+r'''
        if(card.stage==5 && card.p.released)throw std::runtime_error("raw writer released");
        if(card.stage==5 && card.p.flags==17){
            if(card.p.generation!=1 || card.writes)throw std::runtime_error("unexpected raw state");
            std::cerr<<"PASS open raw disk refused release\n";card.cancel=true;card.stage=6;
        }else if(card.stage==6 && card.p.flags==1){
            card.stage=0;rx="echo resumed\r";pending|=2;
        }else if(card.stage!=6 && (card.p.flags&16))throw std::runtime_error("transition failure");
        if(card.stage==7 && card.p.released){
            if(card.p.generation!=2 || card.writes)throw std::runtime_error("reader release");
            std::cerr<<"PASS raw reader permits release\n";
            card.cancel=true;card.stage=6;
        }
        if(card.stage==1 && card.p.released){
            if(!card.writes || card.p.completed!=card.writes || card.checks!=card.writes || !card.p.engine_idle)throw std::runtime_error("false ACK");
            std::cerr<<"frozen "<<t-card.since<<" cycles, generation "<<int(card.p.generation)<<"\n";
            card.snapshot("frozen.ext2");card.stage=2;card.since=t;
        }
        if(card.stage==2 && t-card.since==50000){card.cancel=true;card.stage=3;}
        if(card.stage==3 && card.p.flags==1){
            std::cerr<<"thawed "<<t<<"\n";
            card.stage=0;rx="echo after >> /mnt/first && cat /mnt/first\r";pending|=2;
        }
        if(card.stage==4 && card.p.released && (card.p.flags&32)){
            if(card.p.completed!=card.writes || card.checks!=card.writes || card.p.generation!=4)throw std::runtime_error("bad reboot ACK");
            card.snapshot("shutdown.ext2");
            std::cerr<<"PASS saved, thawed, reboot release "<<t<<" writes "<<card.writes<<"\n";
            return 0;
        }
'''+s[i:]
(d/'boot.cpp').write_text(s)
