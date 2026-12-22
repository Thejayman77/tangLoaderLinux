"""Apply only to the ephemeral Linux 6.12 source in the build guest."""
from pathlib import Path
def change(name,a,b):
    p=Path(name)
    s=p.read_text()
    assert s.count(a)==1,a
    p.write_text(s.replace(a,b))
def fat(a,b):change('fs/fat/inode.c',a,b)
change('fs/fat/fat.h',' flush:1,',' tl_fastdir:1,\n\t\t flush:1,')
fat('Opt_obsolete, Opt_flush,','Opt_obsolete, Opt_tl_fastdir, Opt_flush,')
fat('fsparam_flag\t("flush",','fsparam_flag\t("tl_fastdir", Opt_tl_fastdir),\n\tfsparam_flag\t("flush",')
fat('case Opt_flush:', '''case Opt_tl_fastdir:
		opts->tl_fastdir = 1;
		break;
	case Opt_flush:''')
fat('if (opts->flush)','if (opts->tl_fastdir)\n\t\tseq_puts(m, ",tl_fastdir");\n\tif (opts->flush)')
fat('sbi = kzalloc(sizeof(struct msdos_sb_info), GFP_KERNEL);','''/* Omit expensive link counts only for the read-only USB disk. */
	if (opts->tl_fastdir && (!opts->isvfat || !sb_rdonly(sb) ||
	    !bdev_read_only(sb->s_bdev) ||
	    strcmp(sb->s_bdev->bd_disk->disk_name, "tlusb")))
		return -EINVAL;
	sbi = kzalloc(sizeof(struct msdos_sb_info), GFP_KERNEL);''')
fat('if (new_rdonly != sb_rdonly(sb))', '''if (sbi->options.tl_fastdir && !new_rdonly)
		return -EROFS;
	if (new_rdonly != sb_rdonly(sb))''')
fat('if (dir->i_nlink < 2)', '''/* 1 means unknown in tl_fastdir. Still validate i_start below. */
	if (dir->i_nlink < 2 && !MSDOS_SB(sb)->options.tl_fastdir)''')
fat('set_nlink(inode, fat_subdirs(inode));','set_nlink(inode, sbi->options.tl_fastdir ? 1 : fat_subdirs(inode));')
fat('set_nlink(inode, fat_subdirs(inode)+2);','set_nlink(inode, sbi->options.tl_fastdir ? 1 : fat_subdirs(inode)+2);')
change('block/tlusb.c','static u32 usb_seq,','static atomic_t usb_reads = ATOMIC_INIT(0);\nstatic u32 usb_seq,')
change('block/tlusb.c','flush_dcache_page(page);','flush_dcache_page(page);\n        atomic_inc(&usb_reads);')
change('block/tlusb.c','static DEVICE_ATTR_WO(drive);','''static ssize_t drive_show(struct device *dev,struct device_attribute *attr,char *buf)
{
    return sysfs_emit(buf,"%u\\n",(unsigned)atomic_read(&usb_reads));
}
static DEVICE_ATTR_RW(drive);''')
