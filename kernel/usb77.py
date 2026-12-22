# CP77: keep every usb71 layer (FAT tl_fastdir and freeze marker, tlnet and
# tlcard hooks), then replace the S3 frame transport with the DOSPGA engine.
exec(open('/kernel/usb71.py').read())
import shutil
shutil.copyfile('/kernel/usb77/tlusb.c','block/tlusb.c')
shutil.copyfile('/kernel/usb77/msc.inc','block/msc.inc')

# CP78: the clean marker and the final block-device sync must both reach the
# stick, or freeze_fs fails and freeze_super unwinds its writer locks. Other FAT
# volumes keep FAT's behaviour. An already dirty volume is not marked clean.
change('fs/fat/inode.c', '''static int tl_fat_freeze(struct super_block *sb)
{
    if (!sb_rdonly(sb) && !strcmp(sb->s_bdev->bd_disk->disk_name,"tlusb"))
        fat_set_state(sb, 0, 0);
    return 0;
}''', '''static int tl_fat_freeze(struct super_block *sb)
{
    struct msdos_sb_info *sbi = MSDOS_SB(sb);
    struct buffer_head *bh;
    int err;
    if (sb_rdonly(sb) || strcmp(sb->s_bdev->bd_disk->disk_name,"tlusb"))
        return 0;
    if (!sbi->dirty) {
        bh = sb_bread(sb, 0);
        if (!bh)
            return -EIO;
        if (is_fat32(sbi))
            ((struct fat_boot_sector *)bh->b_data)->fat32.state &= ~FAT_STATE_DIRTY;
        else
            ((struct fat_boot_sector *)bh->b_data)->fat16.state &= ~FAT_STATE_DIRTY;
        mark_buffer_dirty(bh);
        err = sync_dirty_buffer(bh);
        brelse(bh);
        if (err)
            return err;
    }
    return sync_blockdev(sb->s_bdev);
}''')
