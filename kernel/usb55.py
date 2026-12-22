exec(open('/kernel/usb54.py').read())
def net(a,b): change('block/tlnet.c',a,b)
# Use the existing worker as the sole mailbox reader. Kick it only for a
# posted frame, and serialize the kick against interface shutdown.
usb('static bool usb_bad;', '''static bool usb_bad;
static void tl_kick(void);
static unsigned tune55=1;
static atomic_t crc55=ATOMIC_INIT(0);''')
net('static DECLARE_DELAYED_WORK(tl_rx_work, tl_receive);','''static DECLARE_DELAYED_WORK(tl_rx_work, tl_receive);
static DEFINE_MUTEX(tl_kick_lock);
static bool tl_online;
static void tl_kick(void)
{
    mutex_lock(&tl_kick_lock);
    if (tl_online && (readl(NIC)&2047))
        mod_delayed_work(system_wq,&tl_rx_work,0);
    mutex_unlock(&tl_kick_lock);
}''')
net('netif_start_queue(d);','''netif_start_queue(d);
    mutex_lock(&tl_kick_lock);
    tl_online=true;
    mutex_unlock(&tl_kick_lock);''')
net('cancel_delayed_work_sync(&tl_rx_work);','''mutex_lock(&tl_kick_lock);
    tl_online=false;
    mutex_unlock(&tl_kick_lock);
    cancel_delayed_work_sync(&tl_rx_work);''')
usb('if (memcmp(b,"US51",4) || get_unaligned_le32(b+20)!=usb_crc(b,n)) return;', '''if (memcmp(b,"US51",4)) return;
    if (get_unaligned_le32(b+20)!=usb_crc(b,n)) {
        spin_lock(&usb_rx_lock);
        if (usb_wait && get_unaligned_le32(b+8)==usb_wait) {
            atomic_inc(&crc55);
            usb_reply_len=0;
            usb_wait=0;
            complete(&usb_done);
        }
        spin_unlock(&usb_rx_lock);
        return;
    }''')
usb('mutex_lock(&usb_rpc);','''unsigned mode,attempt=0;
    mutex_lock(&usb_rpc);
    mode=READ_ONCE(tune55);
again:
    buf[6]=read_sector ? mode : 0;''')
usb('if (!wait_for_completion_timeout(&usb_done,4*HZ)) goto out;', '''if (!mode || !read_sector) {
        if (!wait_for_completion_timeout(&usb_done,4*HZ)) goto out;
    } else {
        end=jiffies+4*HZ;
        while (!try_wait_for_completion(&usb_done)) {
            if (time_after_eq(jiffies,end)) goto out;
            tl_kick();
            usleep_range(750,1000);
        }
    }
    if (!usb_reply_len) {
        // Retry only matching CRC failures, once, with a fresh sequence
        // and mandatory controller readback. Never retry a device error.
        if (read_sector && !attempt++) { mode=mode ? 1 : 0; goto again; }
        err=-EILSEQ;
        goto out;
    }''')
usb('if (usb_reply[4]!=buf[4]', 'if (usb_reply[6]!=buf[6] || usb_reply[4]!=buf[4]')
usb('if (sysfs_streq(buf,"detach"))', '''if (n>=6 && !memcmp(buf,"mode ",5) && buf[5]>='0' && buf[5]<='3' &&
        (n==6 || (n==7 && buf[6]=='\\n'))) {
        WRITE_ONCE(tune55,buf[5]-'0');
        ret=0;
    } else if (sysfs_streq(buf,"detach"))''')
usb('static DEVICE_ATTR_RW(drive);','''static DEVICE_ATTR_RW(drive);
static ssize_t drive_stats_show(struct device *dev,struct device_attribute *attr,char *buf)
{
    return sysfs_emit(buf,"mode=%u crc=%u\\n",READ_ONCE(tune55),(unsigned)atomic_read(&crc55));
}
static DEVICE_ATTR_RO(drive_stats);''')
net('pr_warn("tl: USB scan unavailable\\n");','''pr_warn("tl: USB scan unavailable\\n");
    else if (device_create_file(&tl_dev->dev,&dev_attr_drive_stats))
        pr_warn("tl: USB counters unavailable\\n");''')
