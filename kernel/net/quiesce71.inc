
// Called in process context, separately from the mailbox and bio workers.
static int usb_quiesce(bool cancel)
{
    struct gendisk *g;
    struct block_device *b;
    int ret=0;
    mutex_lock(&usb_admin);
    g=usb_disk;
    if (!g || !usb_rw) {
        usb_stopping=!cancel;
        goto out;
    }
    b=g->part0;
    if (cancel) {
        spin_lock_irq(&usb_io_lock);
        usb_parked=false;
        spin_unlock_irq(&usb_io_lock);
        if (usb_frozen) {
            ret=bdev_thaw(b);
            if (ret) goto out;
            usb_frozen=false;
        }
        mutex_lock(&g->open_mutex);
        usb_stopping=false;
        mutex_unlock(&g->open_mutex);
        goto out;
    }
    mutex_lock(&g->open_mutex);
    usb_stopping=true;
    if (b->bd_writers && (b->bd_writers!=-1 || b->bd_holder_ops!=&fs_holder_ops))
        ret=-EBUSY;
    mutex_unlock(&g->open_mutex);
    if (ret) goto out;
    if (READ_ONCE(usb_bad)) goto fault;
    if (!usb_frozen) {
        ret=bdev_freeze(b);
        if (ret) goto fault;
        usb_frozen=true;
    }
    if (!usb_parked) {
        ret=sync_blockdev(b);
        if (ret) goto fault;
        spin_lock_irq(&usb_io_lock);
        usb_parked=true;
        spin_unlock_irq(&usb_io_lock);
    }
    flush_work(&usb_worker);
    if (!READ_ONCE(usb_bad)) goto out;
fault:
    // Only a poisoned USB transport may be abandoned. New bios already
    // fail in usb_submit. Keep raw-writer refusal and unrelated errors.
    if (READ_ONCE(usb_bad) && ret != -EBUSY) {
        flush_work(&usb_worker);
        pr_warn("USB write failed. Data on the stick may be incomplete.\n");
        ret=0;
    }
out:
    mutex_unlock(&usb_admin);
    return ret;
}
