// SPDX-License-Identifier: GPL-2.0
// CP77. USB storage through the DOSPGA engine at 0xf0008180 (msc.inc).
// Replaces the CP71 S3 frame transport. Same contract for tl0's drive and
// drive_stats attributes, the tlusb disk and usb_quiesce. Included by tlnet.c.
#include <linux/mutex.h>
#include <linux/ktime.h>
#include <linux/delay.h>
#ifdef TLUSB_DEBUG
#define TLD(...) pr_info("tlusb: " __VA_ARGS__)
#else
#define TLD(...) do { } while (0)
#endif
#define UW (port + 0x180)
#define UW_ARM (port + 0x1c0)
static DEFINE_SPINLOCK(usb_tx_lock);           // tlnet.c still takes it around TX
static DEFINE_MUTEX(usb_admin);                // scan, detach and quiesce
static DEFINE_MUTEX(usb_rpc);                  // the mailbox and struct msc
static struct gendisk *usb_disk;
static DEFINE_SPINLOCK(usb_io_lock);
static struct bio_list usb_pending;
static bool usb_bad, usb_rw, usb_stopping, usb_frozen, usb_parked, usb_armed;

static u32 mb_rd(unsigned reg) { return readl(UW + 4*reg) & 0xffff; }
static void mb_wr(unsigned reg, u32 v) { writel(v, UW + 4*reg); }
static u64 msc_ms(void) { return ktime_to_ms(ktime_get()); }
static void msc_pause(void) { usleep_range(50, 150); }
#include "msc.inc"
static struct msc usb_msc;

// No S3 frames exist any more. Ignore anything that still looks like one;
// tlnet acknowledges and discards it. tl_kick is now unused by USB.
static void tl_kick(void);
static void usb_receive(unsigned n) { if (0) tl_kick(); }

static bool usb_arm(void)
{
    if (usb_armed) return true;
    writel(0x5553, UW_ARM);
    usb_armed = readl(UW_ARM) == 1 && mb_rd(13) == 1 && mb_rd(14) == 0x200;
    return usb_armed;
}

// One bio. Reads use up to eight sectors per READ(10); writes are one
// sector at a time with flush and readback. The first failure poisons the
// disk: later bios fail without touching the device (no replay).
static bool usb_transfer(struct bio *bio)
{
    struct bio_vec bv;
    struct bvec_iter iter;
    sector_t sector = bio->bi_iter.bi_sector;
    bool write = bio_op(bio) == REQ_OP_WRITE;
    bool ok = true;
    if (READ_ONCE(usb_bad)) return false;
    mutex_lock(&usb_rpc);
    bio_for_each_segment(bv, bio, iter) {
        unsigned i = 0;
        if (bv.bv_len % 512) { ok = false; break; }
        while (i < bv.bv_len) {
            unsigned n = write ? 1 : min(8u, (bv.bv_len - i) / 512);
            // Revocation is rechecked before every sector of a running bio.
            if (READ_ONCE(usb_bad)) { ok = false; break; }
            void *v = kmap_local_page(bv.bv_page);
            int r;
            if (write) r = msc_write(&usb_msc, sector, v + bv.bv_offset + i);
            else {
                r = msc_read(&usb_msc, sector, n);
                if (!r) memcpy(v + bv.bv_offset + i, usb_msc.data, 512 * n);
            }
            kunmap_local(v);
            if (r) { ok = false; break; }
            if (!write) flush_dcache_page(bv.bv_page);
            sector += n;
            i += 512 * n;
        }
        if (!ok) break;
    }
    mutex_unlock(&usb_rpc);
    TLD("bio op=%d sector=%llu ok=%d\n", bio_op(bio), (unsigned long long)bio->bi_iter.bi_sector, ok);
    if (!ok) WRITE_ONCE(usb_bad, true);
    return ok;
}
static void usb_drain(struct work_struct *work)
{
    struct bio *bio;
    for (;;) {
        spin_lock_irq(&usb_io_lock);
        bio = bio_list_pop(&usb_pending);
        spin_unlock_irq(&usb_io_lock);
        if (!bio) break;
        if (usb_transfer(bio)) bio_endio(bio); else bio_io_error(bio);
    }
}
static DECLARE_WORK(usb_worker, usb_drain);
static void usb_submit(struct bio *bio)
{
    unsigned long flags;
    sector_t start = bio->bi_iter.bi_sector;
    sector_t size = get_capacity(bio->bi_bdev->bd_disk);
    if ((bio_op(bio) != REQ_OP_READ && (bio_op(bio) != REQ_OP_WRITE || !usb_rw)) ||
        !bio_sectors(bio) || start >= size || bio_sectors(bio) > size - start) {
        bio_io_error(bio);
        return;
    }
    spin_lock_irqsave(&usb_io_lock, flags);
    if (bio->bi_bdev->bd_disk != usb_disk || usb_parked || READ_ONCE(usb_bad)) {
        spin_unlock_irqrestore(&usb_io_lock, flags);
        bio_io_error(bio);
        return;
    }
    bio_list_add(&usb_pending, bio);
    queue_work(system_unbound_wq, &usb_worker);
    spin_unlock_irqrestore(&usb_io_lock, flags);
}
static int usb_open(struct gendisk *disk, blk_mode_t mode)
{
    return usb_stopping || disk != usb_disk ? -EBUSY : 0;
}
static const struct block_device_operations usb_disk_ops = {
    .open = usb_open,
    .owner = THIS_MODULE, .submit_bio = usb_submit
};

static ssize_t drive_store(struct device *dev, struct device_attribute *attr, const char *buf, size_t n)
{
    struct queue_limits lim = { .logical_block_size = 512, .max_hw_sectors = 8 };
    struct gendisk *g;
    bool rw = sysfs_streq(buf, "scan-rw");
    int ret = -EINVAL;
    if (!mutex_trylock(&usb_admin)) return -EBUSY;
    if (usb_stopping) { ret = -EBUSY; goto out; }
    if (n >= 6 && !memcmp(buf, "mode ", 5) && buf[5] >= '0' && buf[5] <= '3' &&
        (n == 6 || (n == 7 && buf[6] == '\n'))) {
        ret = 0;                               // CP55 tuning has no meaning here
    } else if (sysfs_streq(buf, "detach")) {
        g = usb_disk;
        if (!g) { ret = -ENODEV; goto out; }
        mutex_lock(&g->open_mutex);
        if (disk_openers(g)) {
            mutex_unlock(&g->open_mutex);
            ret = -EBUSY;
            goto out;
        }
        spin_lock_irq(&usb_io_lock);
        usb_disk = NULL;
        spin_unlock_irq(&usb_io_lock);
        mutex_unlock(&g->open_mutex);
        flush_work(&usb_worker);
        del_gendisk(g);
        put_disk(g);
        mutex_lock(&usb_rpc);
        usb_msc.mounted = usb_msc.writable = false;
        mutex_unlock(&usb_rpc);
        ret = usb_rw && READ_ONCE(usb_bad) ? -EIO : 0;
        usb_rw = false;
    } else if (rw || sysfs_streq(buf, "scan")) {
        bool ok;
        if (usb_disk) { ret = -EBUSY; goto out; }
        if (!usb_arm()) { ret = -ENODEV; goto out; }
        mutex_lock(&usb_rpc);
        usb_msc.revoked = &usb_bad;
        ok = msc_mount(&usb_msc, rw);
        mutex_unlock(&usb_rpc);
        if (!ok) {
            pr_warn("tlusb: scan failed (%04x)\n", usb_msc.res);
            ret = usb_msc.res == MSC_LAYOUT ? -EMEDIUMTYPE :
                  usb_msc.res == MSC_PROTECTED ? -EROFS : -EIO;
            goto out;
        }
        g = blk_alloc_disk(&lim, NUMA_NO_NODE);
        if (IS_ERR(g)) { ret = PTR_ERR(g); goto out; }
        g->fops = &usb_disk_ops;
        strscpy(g->disk_name, "tlusb", DISK_NAME_LEN);
        if (rw) g->flags |= GENHD_FL_NO_PART;
        usb_rw = rw;
        set_disk_ro(g, !rw);
        set_capacity(g, rw ? usb_msc.count : usb_msc.capacity);
        spin_lock_irq(&usb_io_lock);
        WRITE_ONCE(usb_bad, false);
        usb_disk = g;
        spin_unlock_irq(&usb_io_lock);
        ret = add_disk(g);
        if (ret) {
            spin_lock_irq(&usb_io_lock);
            usb_disk = NULL;
            spin_unlock_irq(&usb_io_lock);
            flush_work(&usb_worker);
            put_disk(g);
        } else g->bdi->ra_pages = 0;
    }
out:
    mutex_unlock(&usb_admin);
    return ret ? ret : n;
}
static ssize_t drive_show(struct device *dev, struct device_attribute *attr, char *buf)
{
    return sysfs_emit(buf, "%u\n", READ_ONCE(usb_msc.sectors_read));
}
static DEVICE_ATTR_RW(drive);
static ssize_t drive_stats_show(struct device *dev, struct device_attribute *attr, char *buf)
{
    struct msc *m = &usb_msc;
    return sysfs_emit(buf, "engine=dospga gen=%u read=%u written=%u crc=%u timeout=%u handshake=%u pid=%u "
                      "deadlines=%u recoveries=%u retried=%u rejected=%u first=%04x/%u/%02x\n",
                      READ_ONCE(m->mounted_gen), READ_ONCE(m->sectors_read), READ_ONCE(m->sectors_written),
                      READ_ONCE(m->crc), READ_ONCE(m->timeout), READ_ONCE(m->handshake), READ_ONCE(m->pid),
                      READ_ONCE(m->deadlines), READ_ONCE(m->recoveries), READ_ONCE(m->read_retries),
                      READ_ONCE(m->rejected), m->first_error, m->first_phase, m->first_op);
}
static DEVICE_ATTR_RO(drive_stats);

// ---------------------------------------------------------------- SD save
// The S3 fails a save after 10 s without progress, and a USB WRITE CSW may
// legitimately take 30 s. Freeze and sync the stick in the background and wait
// at most USB_QUIESCE_MS. On timeout, poison the stick (new I/O fails, the
// outstanding write is reported uncertain) and let the SD save proceed.
// Cancel never waits for that work; it thaws when the work finishes.
#define USB_QUIESCE_MS 6000
static DECLARE_COMPLETION(usb_job_done);
static struct block_device *usb_job_bdev;
static int usb_job_ret;
static bool usb_job_busy, usb_job_cancel;
// Each Save is a transaction. A Cancel applies only to the Save it followed;
// a later Save makes any pending asynchronous reopen stale.
static unsigned usb_save_seq, usb_cancel_seq;
static void usb_job(struct work_struct *work)
{
    struct block_device *b = usb_job_bdev;
    int ret = 0;
    TLD("job start frozen=%d parked=%d\n", usb_frozen, usb_parked);
    if (!usb_frozen) {
        ret = bdev_freeze(b);
        TLD("job freeze %d\n", ret);
        if (!ret) usb_frozen = true;
    }
    if (!ret && !usb_parked) {
        ret = sync_blockdev(b);
        TLD("job sync %d\n", ret);
        if (!ret) {
            spin_lock_irq(&usb_io_lock);
            usb_parked = true;
            spin_unlock_irq(&usb_io_lock);
        }
    }
    flush_work(&usb_worker);
    usb_job_ret = ret;
    TLD("job done %d\n", ret);
    complete(&usb_job_done);
    // A cancel that arrived while this ran: reopen now.
    mutex_lock(&usb_admin);
    usb_job_busy = false;
    if (usb_job_cancel && usb_cancel_seq == usb_save_seq) {
        int t = 0;
        usb_job_cancel = false;
        if (usb_frozen) {
            t = bdev_thaw(b);
            TLD("job tail thaw %d\n", t);
            if (!t) usb_frozen = false;
        }
        // Reopen only after a successful thaw. A poisoned stick stays unusable
        // for writes (usb_bad) until detach and a fresh scan-rw.
        if (!t) {
            spin_lock_irq(&usb_io_lock);
            usb_parked = false;
            spin_unlock_irq(&usb_io_lock);
            usb_stopping = false;
        } else pr_warn("USB thaw failed (%d). Detach the stick before reuse.\n", t);
    }
    mutex_unlock(&usb_admin);
}
static DECLARE_WORK(usb_job_work, usb_job);

// Called in process context, separately from the mailbox and bio workers.
static int usb_quiesce(bool cancel)
{
    struct gendisk *g;
    struct block_device *b;
    int ret = 0;
    mutex_lock(&usb_admin);
    TLD("quiesce cancel=%d busy=%d frozen=%d bad=%d\n", cancel, usb_job_busy, usb_frozen, READ_ONCE(usb_bad));
    g = usb_disk;
    if (!g || !usb_rw) {
        usb_stopping = !cancel;
        goto out;
    }
    b = g->part0;
    if (cancel) {
        if (usb_job_busy) { usb_job_cancel = true; usb_cancel_seq = usb_save_seq; goto out; }
        spin_lock_irq(&usb_io_lock);
        usb_parked = false;
        spin_unlock_irq(&usb_io_lock);
        if (usb_frozen) {
            ret = bdev_thaw(b);
            if (ret) goto out;
            usb_frozen = false;
        }
        mutex_lock(&g->open_mutex);
        usb_stopping = false;
        mutex_unlock(&g->open_mutex);
        goto out;
    }
    usb_save_seq++;
    usb_job_cancel = false;                    // a new Save voids any earlier Cancel
    mutex_lock(&g->open_mutex);
    usb_stopping = true;
    if (b->bd_writers && (b->bd_writers != -1 || b->bd_holder_ops != &fs_holder_ops))
        ret = -EBUSY;                          // raw writers are refused, as in CP72
    mutex_unlock(&g->open_mutex);
    if (ret) goto out;
    if (READ_ONCE(usb_bad)) goto fault;
    if (!usb_job_busy && (!usb_frozen || !usb_parked)) {
        usb_job_busy = true;
        usb_job_bdev = b;
        reinit_completion(&usb_job_done);
        queue_work(system_unbound_wq, &usb_job_work);
    } else if (!usb_job_busy) goto out;
    mutex_unlock(&usb_admin);
    if (!wait_for_completion_timeout(&usb_job_done, msecs_to_jiffies(USB_QUIESCE_MS))) {
        mutex_lock(&usb_admin);
        WRITE_ONCE(usb_bad, true);
        spin_lock_irq(&usb_io_lock);
        usb_parked = true;
        spin_unlock_irq(&usb_io_lock);
        pr_warn("USB write still busy. Data on the stick may be incomplete.\n");
        TLD("quiesce timeout\n");
        ret = 0;
        goto out;
    }
    mutex_lock(&usb_admin);
    ret = usb_job_ret;
    if (!ret && !READ_ONCE(usb_bad)) goto out;
fault:
    // Only a poisoned USB transport may be abandoned. Raw-writer refusal stays.
    if (READ_ONCE(usb_bad) && ret != -EBUSY) {
        pr_warn("USB write failed. Data on the stick may be incomplete.\n");
        ret = 0;
    }
out:
    mutex_unlock(&usb_admin);
    return ret;
}
