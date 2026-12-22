// Built into tlcard.c for the pilot. One independent MMIO window on the
// existing platform device. The builtin device lives until poweroff.
#include <linux/netdevice.h>
#include <linux/if_arp.h>
#include <linux/ip.h>

#define NIC (port + 0x100)
#define NET_MAGIC 0x4e31
#define TX_FULL BIT(11)
#include "tlusb.c"
static struct net_device *tl_dev;
static void tl_receive(struct work_struct *work);
static DECLARE_DELAYED_WORK(tl_rx_work, tl_receive);

static void tl_receive(struct work_struct *work)
{
	struct net_device *d = tl_dev;
	unsigned int s = readl(NIC), len = s & 2047;
	struct sk_buff *skb;
	u8 *p;
	int i;

	if (s >> 16 != NET_MAGIC) {
		netif_carrier_off(d);
		return;
	}
	if (netif_queue_stopped(d) && !(s & TX_FULL))
		netif_wake_queue(d);
	if (len) {
        u8 first=readl(NIC+4);
        if (first=='U') {
            usb_receive(len);
            goto consumed;
        }
		skb = len >= 20 && len <= d->mtu ? netdev_alloc_skb_ip_align(d, len) : NULL;
		if (skb) {
			p = skb_put(skb, len);
			p[0]=first;
			for (i = 1; i < len; i++)
				p[i] = readl(NIC + 4);
			if ((p[0] >> 4) == 4 && (p[0] & 15) >= 5 &&
			    (p[0] & 15) * 4 <= len && (p[2] << 8 | p[3]) == len) {
				skb->protocol = htons(ETH_P_IP);
				skb_reset_mac_header(skb);
				d->stats.rx_packets++;
				d->stats.rx_bytes += len;
				netif_rx(skb);
			} else {
				kfree_skb(skb);
				d->stats.rx_errors++;
			}
		} else {
			d->stats.rx_dropped++;
		}
		consumed:
		writel(1, NIC + 12);
	}
	schedule_delayed_work(&tl_rx_work, 1);
}

static netdev_tx_t tl_send(struct sk_buff *skb, struct net_device *d)
{
	unsigned int i;
	if (skb->protocol != htons(ETH_P_IP) || skb->len < 20 ||
	    skb->len > d->mtu || skb_linearize(skb)) {
		d->stats.tx_dropped++;
		goto out;
	}
	spin_lock(&usb_tx_lock);
	if (readl(NIC) & TX_FULL) {
		spin_unlock(&usb_tx_lock);
		netif_stop_queue(d);
		return NETDEV_TX_BUSY;
	}
	for (i = 0; i < skb->len; i++)
		writel(skb->data[i], NIC + 4);
	writel(skb->len, NIC + 8);
	spin_unlock(&usb_tx_lock);
	netif_stop_queue(d);
	d->stats.tx_packets++;
	d->stats.tx_bytes += skb->len;
out:
	dev_kfree_skb_any(skb);
	return NETDEV_TX_OK;
}

static int tl_up(struct net_device *d)
{
	writel(NET_MAGIC, NIC + 20);
	if (readl(NIC) >> 16 != NET_MAGIC)
		return -ENODEV;
	netif_carrier_on(d);
	netif_start_queue(d);
	schedule_delayed_work(&tl_rx_work, 1);
	return 0;
}

static int tl_down(struct net_device *d)
{
	cancel_delayed_work_sync(&tl_rx_work);
	netif_tx_disable(d);
	netif_carrier_off(d);
	writel(0, NIC + 20);
	return 0;
}

static const struct net_device_ops tl_ops = {
	.ndo_open = tl_up, .ndo_stop = tl_down, .ndo_start_xmit = tl_send,
};
static void tl_setup(struct net_device *d)
{
	d->netdev_ops = &tl_ops;
	d->type = ARPHRD_NONE;
	d->flags = IFF_POINTOPOINT | IFF_NOARP;
	d->mtu = d->max_mtu = 1500;
	d->min_mtu = 576;
	d->tx_queue_len = 4;
}
static void tl_register_net(void)
{
	tl_dev = alloc_netdev(0, "tl%d", NET_NAME_UNKNOWN, tl_setup);
	if (!tl_dev)
		return;
	netif_carrier_off(tl_dev);
	if (register_netdev(tl_dev)) {
		free_netdev(tl_dev);
		tl_dev = NULL;
		pr_warn("tl: network interface unavailable\n");
	} else if (device_create_file(&tl_dev->dev,&dev_attr_drive))
		pr_warn("tl: USB scan unavailable\n");
}
