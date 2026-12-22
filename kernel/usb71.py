exec(open('/kernel/usb55.py').read())
# RW exposes a volume-relative disk. Only the S3 selects its physical LBAs.
usb('static bool usb_bad;', '''static bool usb_bad,usb_rw,usb_stopping,usb_frozen,usb_parked;
static u8 usb_tx_frame[UH+512];''')
usb('usb_request(bool read_sector,','usb_request(unsigned op,')
usb("    u8 buf[UH]={ 'U','S','5','1' };",'''    bool read_sector=op==2, writing=op==4;
    unsigned size=writing ? UH+512 : UH;
    u8 *buf=usb_tx_frame;''')
usb('    mode=READ_ONCE(tune55);','''    memset(buf,0,UH);
    memcpy(buf,"US51",4);
    if (writing) {
        void *src=kmap_local_page(page);
        memcpy(buf+UH,src+offset,512);
        kunmap_local(src);
    }
    mode=READ_ONCE(tune55);''')
usb('buf[4]=second ? 3 : (read_sector ? 2 : 1);','buf[4]=second ? 3 : op;')
usb('if (read_sector) put_unaligned','if (read_sector || writing) put_unaligned')
usb('usb_crc(buf,UH)','usb_crc(buf,size)')
usb('for(i=0;i<UH;i++)','for(i=0;i<size;i++)')
usb('writel(UH,NIC+8);','writel(size,NIC+8);')
usb('    if (read_sector) {','''    if (writing) {
        if (usb_reply_len!=UH || memcmp(buf+12,usb_reply+12,8)) goto out;
    } else if (read_sector) {''')
usb('usb_request(true,sector','usb_request(bio_op(bio)==REQ_OP_WRITE ? 4 : 2,sector')
usb('} else if (bv.bv_len-i>=1024)', '} else if (bio_op(bio)==REQ_OP_READ && bv.bv_len-i>=1024)')
usb('if (bio && head && bio->bi_bdev', 'if (bio && head && bio_op(bio)==REQ_OP_READ && bio_op(head)==REQ_OP_READ && bio->bi_bdev')
usb('if (bio_op(bio)!=REQ_OP_READ || start>=size', '''if ((bio_op(bio)!=REQ_OP_READ && (bio_op(bio)!=REQ_OP_WRITE || !usb_rw)) ||
        !bio_sectors(bio) || start>=size''')
usb('!=usb_disk || READ_ONCE(usb_bad)', '!=usb_disk || usb_parked || READ_ONCE(usb_bad)')
usb('static const struct block_device_operations usb_disk_ops={','''static int usb_open(struct gendisk *disk,blk_mode_t mode)
{
    return usb_stopping || disk!=usb_disk ? -EBUSY : 0;
}
static const struct block_device_operations usb_disk_ops={
    .open=usb_open,''')
usb('    u32 blocks=0;', '''    bool rw=sysfs_streq(buf,"scan-rw");
    u32 blocks=0;''')
usb('    if (n>=6','    if (usb_stopping) {ret=-EBUSY;goto out;}\n    if (n>=6')
usb('if (!g) {ret=-ENODEV;goto out;}', '''if (!g) {ret=-ENODEV;goto out;}
        mutex_lock(&g->open_mutex);
        if (disk_openers(g)) {
            mutex_unlock(&g->open_mutex);
            ret=-EBUSY;
            goto out;
        }''')
usb('        flush_work(&usb_worker);\n        del_gendisk', '''        mutex_unlock(&g->open_mutex);
        flush_work(&usb_worker);
        del_gendisk''')
usb('        put_disk(g);\n        ret=0;', '''        put_disk(g);
        ret=usb_rw && READ_ONCE(usb_bad) ? -EIO : 0;
        usb_rw=false;''')
usb('else if (sysfs_streq(buf,"scan"))','else if (rw || sysfs_streq(buf,"scan"))')
usb('usb_request(false,0,','usb_request(rw ? 5 : 1,0,')
usb('set_disk_ro(g,true);','''if (rw) g->flags |= GENHD_FL_NO_PART;
        usb_rw=rw;
        set_disk_ro(g,!rw);''')
def card(a,b): change('block/tlcard.c',a,b)
card('static int save_disk(void)', '''static int usb_quiesce(bool cancel);
static int save_disk(void)''')
card('if (!frozen) {','''ret=usb_quiesce(false);
    if (ret) return ret;
    if (!frozen) {''')
card('stopping = false;\n\tmutex_unlock(&volume->open_mutex);\n\treturn 0;', 'stopping = false;\n\tmutex_unlock(&volume->open_mutex);\n\treturn usb_quiesce(true);')
with open('block/tlusb.c','a') as f:f.write(open('/kernel/net/quiesce71.inc').read())
# Normal Exit freezes filesystems before replacing the FPGA. Mirror FAT's
# unmount marker only for this writable USB volume. Thaw restores it before
# allowing writers back in. Preserve FAT's rule for an already dirty volume.
fat('static const struct super_operations fat_sops = {','''static int tl_fat_freeze(struct super_block *sb)
{
    if (!sb_rdonly(sb) && !strcmp(sb->s_bdev->bd_disk->disk_name,"tlusb"))
        fat_set_state(sb, 0, 0);
    return 0;
}

static int tl_fat_thaw(struct super_block *sb)
{
    if (!sb_rdonly(sb) && !strcmp(sb->s_bdev->bd_disk->disk_name,"tlusb"))
        fat_set_state(sb, 1, 0);
    return 0;
}

static const struct super_operations fat_sops = {
    .freeze_fs = tl_fat_freeze,
    .unfreeze_fs = tl_fat_thaw,''')
