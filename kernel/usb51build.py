from pathlib import Path
def write(p,s): Path(p).write_text(s)
def read(p):return Path(p).read_text()
s=read('kernel/net/tlnet.c')
s=s.replace('static struct net_device *tl_dev;', '''#include "tlusb.c"
static struct net_device *tl_dev;''').replace('if (len) {','''if (len) {
        u8 first=readl(NIC+4);
        if (first=='U') {
            usb_receive(len);
            goto consumed;
        }''').replace('for (i = 0; i < len; i++)','p[0]=first;\n\t\t\tfor (i = 1; i < len; i++)').replace('writel(1, NIC + 12);','consumed:\n\t\twritel(1, NIC + 12);')
s=s.replace('if (readl(NIC) & TX_FULL) {','spin_lock(&usb_tx_lock);\n\tif (readl(NIC) & TX_FULL) {\n\t\tspin_unlock(&usb_tx_lock);').replace('writel(skb->len, NIC + 8);','writel(skb->len, NIC + 8);\n\tspin_unlock(&usb_tx_lock);').replace('pr_warn("tl: network interface unavailable\\n");\n\t}', 'pr_warn("tl: network interface unavailable\\n");\n\t} else if (device_create_file(&tl_dev->dev,&dev_attr_drive))\n\t\tpr_warn("tl: USB scan unavailable\\n");')
assert 'dev_attr_drive' in s
write('kernel/net/tl51.c',s)
s=read('kernel/net47.sh').replace('CONFIG_NET=y','''CONFIG_CRC32=y
CONFIG_FAT_FS=y
CONFIG_VFAT_FS=y
CONFIG_NLS=y
CONFIG_NLS_CODEPAGE_437=y
CONFIG_NLS_ISO8859_1=y
CONFIG_NLS_UTF8=y
CONFIG_NET=y''').replace('cp /kernel/net/tlnet.c block/', 'cp /kernel/net/tl51.c block/tlnet.c\ncp /kernel/net/tlusb.c block/')
write('kernel/usb51.sh',s)
write('kernel/build51.sh',read('kernel/build47.sh').replace('net47','usb51').replace('vm47','vm51'))
write('kernel/net/pack51.py',read('kernel/net/pack47.py').replace("d=Path('.work/net47')","d=Path('.work/usb51')").replace('TLN47.TLX','TLU51.TLX'))
