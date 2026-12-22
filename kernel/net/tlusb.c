// SPDX-License-Identifier: GPL-2.0
// Private, non-IP frames on the existing SoC mailbox. One read outstanding.
// Device discovery is explicit. Unmount and detach before swapping media.
#include <linux/crc32.h>
#include <linux/mutex.h>
#include <linux/unaligned.h>
#define UH 24
static DEFINE_SPINLOCK(usb_tx_lock);
static DEFINE_MUTEX(usb_admin);
static DEFINE_MUTEX(usb_rpc);
static DEFINE_SPINLOCK(usb_rx_lock);
static DECLARE_COMPLETION(usb_done);
static u8 usb_reply[UH+512],usb_frame[UH+512];
static unsigned usb_reply_len;
static u32 usb_seq,usb_wait,usb_cookie;
static struct gendisk *usb_disk;
static DEFINE_SPINLOCK(usb_io_lock);
static struct bio_list usb_pending;
static bool usb_bad;

static u32 usb_crc(u8 *data, unsigned n)
{
    return ~crc32_le(crc32_le(~0U, data, 20),data+UH,n-UH);
}

// Called by the tl0 receive worker. Invalid frames never enter the IP stack.
static void usb_receive(unsigned n)
{
    unsigned i;
    u8 *b=usb_frame;
    if (n!=UH && n!=UH+512) return;
    b[0]='U';
    for (i=1;i<n;i++) b[i]=readl(NIC+4);
    if (memcmp(b,"US51",4) || get_unaligned_le32(b+20)!=usb_crc(b,n)) return;
    spin_lock(&usb_rx_lock);
    if (usb_wait && get_unaligned_le32(b+8)==usb_wait) {
        memcpy(usb_reply,b,n);
        usb_reply_len=n;
        usb_wait=0;
        complete(&usb_done);
    }
    spin_unlock(&usb_rx_lock);
}

static int usb_request(bool read_sector,u32 sector,u32 *capacity,struct page *page,unsigned offset)
{
    u8 buf[UH]={ 'U','S','5','1' };
    unsigned i;
    int err=-ETIMEDOUT;
    unsigned long end;
    mutex_lock(&usb_rpc);
    buf[4]=read_sector?2:1;
    if (!++usb_seq) ++usb_seq;
    put_unaligned_le32(usb_seq,buf+8);
    if (read_sector) put_unaligned_le32(usb_cookie,buf+12);
    put_unaligned_le32(sector,buf+16);
    put_unaligned_le32(usb_crc(buf,UH),buf+20);
    spin_lock(&usb_rx_lock);
    reinit_completion(&usb_done);
    usb_wait=usb_seq;
    spin_unlock(&usb_rx_lock);
    end=jiffies+HZ;
    for (;;) {
        unsigned s;
        spin_lock_bh(&usb_tx_lock);
        s=readl(NIC);
        if (s>>16==NET_MAGIC && !(s&TX_FULL)) {
            for(i=0;i<UH;i++) writel(buf[i],NIC+4);
            writel(UH,NIC+8);
            spin_unlock_bh(&usb_tx_lock);
            break;
        }
        spin_unlock_bh(&usb_tx_lock);
        if (time_after_eq(jiffies,end)) goto out;
        msleep(5);
    }
    if (!wait_for_completion_timeout(&usb_done,4*HZ)) goto out;
    err=-EIO;
    if (usb_reply[4]!=buf[4] || usb_reply[5] || !get_unaligned_le32(usb_reply+12)) goto out;
    if (read_sector) {
        void *v;
        if (usb_reply_len!=UH+512 || memcmp(buf+12,usb_reply+12,8)) goto out;
        v=kmap_local_page(page);
        memcpy(v+offset,usb_reply+UH,512);
        kunmap_local(v);
        flush_dcache_page(page);
    } else {
        if (usb_reply_len!=UH || !get_unaligned_le32(usb_reply+16)) goto out;
        *capacity=get_unaligned_le32(usb_reply+16);
        usb_cookie=get_unaligned_le32(usb_reply+12);
    }
    err=0;
out:
    spin_lock(&usb_rx_lock);
    usb_wait=0;
    spin_unlock(&usb_rx_lock);
    mutex_unlock(&usb_rpc);
    return err;
}

static bool usb_transfer(struct bio *bio)
{
    struct bio_vec bv;
    struct bvec_iter iter;
    sector_t sector=bio->bi_iter.bi_sector;
    unsigned i;
    if (READ_ONCE(usb_bad)) return false;
    bio_for_each_segment(bv,bio,iter) {
        if (bv.bv_len%512) return false;
        for (i=0;i<bv.bv_len;i+=512)
            if (usb_request(true,sector++,NULL,bv.bv_page,bv.bv_offset+i)) {
                WRITE_ONCE(usb_bad,true);
                return false;
            }
    }
    return true;
}
static void usb_drain(struct work_struct *work)
{
    struct bio *bio;
    for (;;) {
        spin_lock_irq(&usb_io_lock);
        bio=bio_list_pop(&usb_pending);
        spin_unlock_irq(&usb_io_lock);
        if (!bio) break;
        if (usb_transfer(bio)) bio_endio(bio);
        else bio_io_error(bio);
    }
}
static DECLARE_WORK(usb_worker,usb_drain);
static void usb_submit(struct bio *bio)
{
    unsigned long flags;
    sector_t start=bio->bi_iter.bi_sector;
    sector_t size=get_capacity(bio->bi_bdev->bd_disk);
    if (bio_op(bio)!=REQ_OP_READ || start>=size || bio_sectors(bio)>size-start) {
        bio_io_error(bio);
        return;
    }
    spin_lock_irqsave(&usb_io_lock,flags);
    if (bio->bi_bdev->bd_disk!=usb_disk || READ_ONCE(usb_bad)) {
        spin_unlock_irqrestore(&usb_io_lock,flags);
        bio_io_error(bio);
        return;
    }
    bio_list_add(&usb_pending,bio);
    queue_work(system_unbound_wq,&usb_worker);
    spin_unlock_irqrestore(&usb_io_lock,flags);
}
static const struct block_device_operations usb_disk_ops={
    .owner=THIS_MODULE,.submit_bio=usb_submit
};

static ssize_t drive_store(struct device *dev,struct device_attribute *attr,const char *buf,size_t n)
{
    struct queue_limits lim={ .logical_block_size=512,.max_hw_sectors=8 };
    struct gendisk *g;
    u32 blocks=0;
    int ret=-EINVAL;
    if (!mutex_trylock(&usb_admin)) return -EBUSY;
    if (sysfs_streq(buf,"detach")) {
        g=usb_disk;
        if (!g) {ret=-ENODEV;goto out;}
        spin_lock_irq(&usb_io_lock);
        usb_disk=NULL;
        spin_unlock_irq(&usb_io_lock);
        flush_work(&usb_worker);
        del_gendisk(g);
        put_disk(g);
        ret=0;
    } else if (sysfs_streq(buf,"scan")) {
        if (usb_disk) {ret=-EBUSY;goto out;}
        ret=usb_request(false,0,&blocks,NULL,0);
        if (ret) goto out;
        g=blk_alloc_disk(&lim,NUMA_NO_NODE);
        if (IS_ERR(g)) {ret=PTR_ERR(g);goto out;}
        g->fops=&usb_disk_ops;
        strscpy(g->disk_name,"tlusb",DISK_NAME_LEN);
        set_disk_ro(g,true);
        set_capacity(g,blocks);
        spin_lock_irq(&usb_io_lock);
        WRITE_ONCE(usb_bad,false);
        usb_disk=g;
        spin_unlock_irq(&usb_io_lock);
        ret=add_disk(g);
        if(ret) {
            spin_lock_irq(&usb_io_lock);
            usb_disk=NULL;
            spin_unlock_irq(&usb_io_lock);
            flush_work(&usb_worker);
            put_disk(g);
        } else g->bdi->ra_pages=0;
    }
out:
    mutex_unlock(&usb_admin);
    return ret?ret:n;
}
static DEVICE_ATTR_WO(drive);
