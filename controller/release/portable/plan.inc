    a.message="Inspection only for this layout";
    for(int i=0;i<4;i++){
        if(!a.type[i])continue;
        if(a.start[i]<2 || (i!=2 && a.type[i]!=11 && a.type[i]!=12))return a;
    }
    if(!a.type[0])return a;
    uint64_t floor=(uint64_t)a.start[0]+a.length[0];
    if(a.type[2]){
        a.installed=a.type[2]==0x83 && !s->mbr[SD_SLOT] && a.start[2]>=floor &&
                    portable_extent(a.start[2],a.length[2]);
        a.message=a.installed?"Linux partition present":"Slot 3 is occupied";
        return a;
    }
    if(!dos_boot(s,a))return a;
    for(int i=0;i<4;i++){
        if(!a.length[i])continue;
        uint64_t end=(uint64_t)a.start[i]+a.length[i];
        uint64_t begin=(end+8191)/8192*8192;
        if(begin<floor || begin>=s->sectors)continue;
        uint64_t limit=s->sectors;
        for(int j=0;j<4;j++){
            uint64_t left=a.start[j],right=left+a.length[j];
            if(right>begin && left<limit)limit=left;
        }
        if(begin+SD_LINUX_LENGTH<=limit && (!a.proposed || begin<a.proposed))
            a.proposed=(uint32_t)begin;
    }
    a.eligible=a.proposed!=0;
    a.message=a.eligible?"Add 16 GiB Linux in slot 3":"No aligned 16 GiB gap after partition 1";
    return a;
}
