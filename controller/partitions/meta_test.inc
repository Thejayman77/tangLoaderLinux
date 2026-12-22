static int width=64,meta_mode,meta_writes;
static bool damaged;
static bool source_sector(uint32_t lba,uint8_t *data){
    memset(data,0,512);
    if(!lba)memcpy(data,card.mbr,512);
    else if(lba==63)memcpy(data,card.boot,512);
    else if(lba==64 && meta_mode==5)data[0]++;
    else if(lba==96 && meta_mode==6)data[1]=11;
    else if(lba==95 || lba==2143){
        le(data+8,meta_mode==1?2:meta_mode==2?0:7);
        le(data+28,0x0fffffff);
        if(meta_mode==3 && lba==2143)data[7]++;
    }else if(lba==4191 && damaged)data[2]=42;
    else if(lba==4195 && meta_mode==4)return false;
    else assert(lba<4191+64 || (lba>=4511 && lba<4575));
    return true;
}
static bool repair(uint32_t lba,const uint8_t *data){
    assert(lba==96 && data[1]==0);meta_mode=0;meta_writes++;return true;
}
