// SPDX-License-Identifier: GPL-2.0
/* Single bounded Nano extent, read-only unless explicitly granted. An unrecoverable fault poisons this disk until reboot. */
#include <linux/blkdev.h>
#include <linux/backing-dev.h>
#include <linux/ktime.h>
#include <linux/highmem.h>
#include <linux/interrupt.h>
#include <linux/platform_device.h>
#include <linux/completion.h>
#include <linux/of_address.h>

#define MAGIC 0x544c524f
#define READY BIT(0)
#define VALID BIT(1)
#define FAULT BIT(2)
#define GRANTED BIT(3)

static void __iomem *port;
#define SAVE BIT(8)
#define CANCEL BIT(9)
#define BAD BIT(11)
extern bool tl_writer_accounting(void);
static bool failed, writable, stopping, frozen, parked;
static struct gendisk *volume;
static struct bio_list deferred;
static DEFINE_SPINLOCK(lock);
static struct bio_list pending;

static DECLARE_COMPLETION(finished);

static irqreturn_t sector_irq(int irq, void *arg)
{
	if (!(readl(port + 16) & 1))
		return IRQ_NONE;
	writel(1, port + 16);
	readl(port + 16);
	complete(&finished);
	return IRQ_HANDLED;
}

/* On this single-core machine sleeping and waking for each 512-byte
 * read evicts most of the hot path. Leave all interrupts enabled and
 * stay on CPU for a short transfer only. Slow cards still sleep. */
static bool read_complete(void)
{
    u64 until = ktime_get_ns() + 500000;
    do {
        if (completion_done(&finished))
            return try_wait_for_completion(&finished);
        if (need_resched())
            break;
        cpu_relax();
    } while (ktime_get_ns() < until);
    return wait_for_completion_timeout(&finished, msecs_to_jiffies(600)) != 0;
}

static bool fetch(u32 index, struct page *page, unsigned int offset)
{
	u32 status;
	unsigned int retry;
	void *dst;

	if (failed)
		return false;
	for (retry = 0; ; retry++) {
		status = readl(port + 8);
		if ((status & (READY | GRANTED | FAULT)) != (READY | GRANTED))
			goto fail;
		reinit_completion(&finished);
		writel(index, port + 12);
		if (!read_complete())
			goto fail;
		status = readl(port + 8);
		if (status == (READY | VALID | GRANTED))
			break;
		if (status != (READY | GRANTED) || readl(port + 20) != 4 || retry == 3)
			goto fail;
		pr_warn_ratelimited("tlcard: CRC on %u, retry %u\n", index, retry + 1);
	}
	dst = kmap_local_page(page);
	memcpy_fromio(dst + offset, port + 512, 512);
	kunmap_local(dst);
	flush_dcache_page(page);
	if (readl(port + 8) == (READY | VALID | GRANTED))
		return true;
fail:
	failed = true;
	pr_err("tlcard: sector %u unavailable, disk offline\n", index);
	return false;
}

static bool store_sector(u32 index, struct page *page, unsigned int offset)
{
	unsigned int i;
	void *src;

	if (failed || !writable || !readl(port + 24) ||
	    (readl(port + 8) & (READY | GRANTED | FAULT)) != (READY | GRANTED))
		goto fail;
	src = kmap_local_page(page);
	for (i = 0; i < 512; i += 4) {
		u32 word;

		memcpy(&word, src + offset + i, sizeof(word));
		writel(le32_to_cpu(word), port + 512 + i);
	}
	kunmap_local(src);
	reinit_completion(&finished);
	writel(index, port + 24);
	if (wait_for_completion_timeout(&finished, msecs_to_jiffies(2000)) &&
	    readl(port + 8) == (READY | GRANTED) && !readl(port + 20))
		return true;
fail:
	failed = true;
	pr_err("tlcard: uncertain write at %u, disk offline\n", index);
	return false;
}

static bool transfer(struct bio *bio)
{
	struct bio_vec bv;
	struct bvec_iter iter;
	sector_t sector = bio->bi_iter.bi_sector;
	unsigned int i;

	if (failed)
		return false;
	if (bio_op(bio) == REQ_OP_FLUSH)
		return true; /* serialized after CMD13, no device write cache */
	bio_for_each_segment(bv, bio, iter) {
		if (bv.bv_len % 512)
			return false;
		for (i = 0; i < bv.bv_len; i += 512) {
			if (bio_op(bio) == REQ_OP_WRITE) {
				if (!store_sector(sector, bv.bv_page, bv.bv_offset + i))
					return false;
			} else if (!fetch(sector, bv.bv_page, bv.bv_offset + i))
				return false;
			sector++;
		}
	}
	return true;
}

static void drain(struct work_struct *work)
{
	struct bio *bio;

	for (;;) {
		spin_lock_irq(&lock);
		bio = bio_list_pop(&pending);
		spin_unlock_irq(&lock);
		if (!bio)
			break;
		if (transfer(bio))
			bio_endio(bio);
		else
			bio_io_error(bio);
	}
}
static DECLARE_WORK(reader, drain);

static void submit(struct bio *bio)
{
	unsigned long flags;
	sector_t start = bio->bi_iter.bi_sector;
	sector_t size = bdev_nr_sectors(bio->bi_bdev);

	if (bio_op(bio) != REQ_OP_FLUSH &&
	    ((bio_op(bio) != REQ_OP_READ && !(writable && bio_op(bio) == REQ_OP_WRITE)) ||
	     start >= size || bio_sectors(bio) > size - start)) {
		bio_io_error(bio);
		return;
	}
	spin_lock_irqsave(&lock, flags);
	if (parked)
		bio_list_add(&deferred, bio);
	else {
		bio_list_add(&pending, bio);
		schedule_work(&reader);
	}
	spin_unlock_irqrestore(&lock, flags);
}

/* Serialized by disk->open_mutex. Unmounted bdev_freeze only syncs. */
static int tl_open(struct gendisk *disk, blk_mode_t mode)
{
	return stopping ? -EBUSY : 0;
}

static int save_disk(void)
{
	struct block_device *b = volume->part0;
	int ret;

	if (!frozen) {
		mutex_lock(&volume->open_mutex);
		stopping = true;
		/* Zero means only readers, or no opens. Negative requires
		 * exclusive filesystem ownership. Accounting is checked at probe. */
		ret = b->bd_writers > 0 ||
		      (b->bd_writers < 0 &&
		       (b->bd_writers != -1 || b->bd_holder_ops != &fs_holder_ops))
		      ? -EBUSY : 0;
		if (ret)
			pr_err("tlcard: unsafe writer or exclusive holder (%d)\n",
			       b->bd_writers);
		mutex_unlock(&volume->open_mutex);
		if (ret)
			return ret;
		ret = bdev_freeze(b);
		if (ret)
			return ret;
		frozen = true;
	}
	if (!parked) {
		ret = sync_blockdev(b);
		if (ret)
			return ret;
	}
	spin_lock_irq(&lock);
	parked = true;
	spin_unlock_irq(&lock);
	flush_work(&reader);
	if (failed || !readl(port + 24) ||
	    (readl(port + 8) & (READY | GRANTED | FAULT)) != (READY | GRANTED))
		return -EIO;
	return 0;
}

static int cancel_save(void)
{
	struct bio *bio;
	int ret;

	/* Thaw itself can submit I/O. Open the queue before thawing. */
	spin_lock_irq(&lock);
	parked = false;
	while ((bio = bio_list_pop(&deferred)))
		bio_list_add(&pending, bio);
	schedule_work(&reader);
	spin_unlock_irq(&lock);
	if (frozen) {
		ret = bdev_thaw(volume->part0);
		if (ret)
			return ret;
		frozen = false;
	}
	mutex_lock(&volume->open_mutex);
	stopping = false;
	mutex_unlock(&volume->open_mutex);
	return 0;
}

/* Independent of the I/O worker, which must run while the filesystem freezes. */
static void service_request(void)
{
	u32 request = readl(port + 28);
	int ret;

	/* ACK consumes the request in hardware. A retried thaw may reuse its token. */
	if (!(request & (SAVE | CANCEL)))
		return;
	ret = request & CANCEL ? cancel_save() : save_disk();
	if (ret)
		pr_err("tlcard: release transition failed %d\n", ret);
	if (readl(port + 28) == request)
		writel(request | (ret ? BAD : 0), port + 32);
}

static void check_request(struct work_struct *work);
static DECLARE_DELAYED_WORK(poll, check_request);
static void check_request(struct work_struct *work)
{
	service_request();
	queue_delayed_work(system_unbound_wq, &poll, msecs_to_jiffies(100));
}

static void tl_shutdown(struct platform_device *dev)
{
	if (!writable)
		return;
	cancel_delayed_work_sync(&poll);
	writel(1, port + 36);
	service_request();
}

static const struct block_device_operations ops = {
	.open = tl_open,
	.owner = THIS_MODULE,
	.submit_bio = submit,
};

/* Only the dedicated checker DT requests this attribute. The FPGA
 * captures the current generation itself and locks the first result. */
static ssize_t maintenance_store(struct device *dev, struct device_attribute *attr,
                               const char *buf, size_t count)
{
    unsigned int word;
    if (kstrtouint(buf, 10, &word) || word < 256 || word > 2047 ||
        ((word >> 8) != 7 && (word & 255) > 100))
        return -EINVAL;
    if (!writable || READ_ONCE(failed) || READ_ONCE(stopping))
        return -EIO;
    writel(word, port + 40);
    return readl(port + 40) == word ? count : -EIO;
}
static DEVICE_ATTR_WO(maintenance);

static int tlcard_probe(struct platform_device *pdev)
{
	struct queue_limits lim = { .logical_block_size = 512, .max_hw_sectors = 8 };
	struct gendisk *disk;
	int irq, err = -ENODEV;
	u32 size;

	irq = platform_get_irq(pdev, 0);
	if (irq < 0)
		return irq;
	port = of_iomap(pdev->dev.of_node, 0);
	if (!port) {
		pr_err("tlcard: missing register window\n");
		return -ENODEV;
	}
	size = readl(port + 4);
	if (!size || readl(port) != MAGIC || readl(port + 8) != (READY | GRANTED))
		goto unmap;
	if (irq <= 0)
		goto unmap;
	writel(1, port + 16);
	err = request_irq(irq, sector_irq, 0, "tlcard", &finished);
	if (err)
		goto unmap;
	disk = blk_alloc_disk(&lim, NUMA_NO_NODE);
	if (IS_ERR(disk)) {
		err = PTR_ERR(disk);
		goto release_irq;
	}
	disk->fops = &ops;
	disk->flags |= GENHD_FL_NO_PART;
	strscpy(disk->disk_name, "tlcard", DISK_NAME_LEN);
	set_capacity(disk, size);
	writable = readl(port + 24) == 1;
	if (writable && !tl_writer_accounting()) {
		pr_err("tlcard: writer accounting disabled, refusing writable grant\n");
		err = -EPERM;
		goto put;
	}
	volume = disk;
	set_disk_ro(disk, !writable);
	err = add_disk(disk);
	if (!err) {
		/* Two pages of speculative I/O on an 8 MiB guest. */
		disk->bdi->ra_pages = 2;
		if (writable && of_property_read_bool(pdev->dev.of_node, "tangloader,maintenance") &&
            device_create_file(disk_to_dev(disk), &dev_attr_maintenance))
            pr_err("tlcard: maintenance unavailable\n");
        if (writable)
            queue_delayed_work(system_unbound_wq, &poll, 1);
		return 0;
	}
put:
	put_disk(disk);
release_irq:
	free_irq(irq, &finished);
unmap:
	pr_err("tlcard: no disk, check SD handoff and IRQ (%d)\n", err);
	iounmap(port);
	return err;
}
static const struct of_device_id tlcard_match[] = {
	{ .compatible = "tangloader,card-ro" },
	{}
};

static struct platform_driver tlcard_driver = {
	.probe = tlcard_probe,
	.shutdown = tl_shutdown,
	.driver = {
		.name = "tlcard",
		.of_match_table = tlcard_match,
		.suppress_bind_attrs = true,
	},
};
builtin_platform_driver(tlcard_driver);
