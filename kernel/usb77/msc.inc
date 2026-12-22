// CP77. USB mass storage over the DOSPGA storage mailbox (usb_storage_cpu).
// Port of DOSPGA gowin/usb/dos usbmsc_packets/scsi/write.inc, block/write_request.inc
// and read_recovery.inc, plus the CP71 FAT32 and CP74 GPT write fence.
// Transport-neutral: the includer provides
//   u32 mb_rd(unsigned reg); void mb_wr(unsigned reg,u32 v);
//   u64 msc_ms(void); void msc_pause(void);   (a short sleep, about 0.1 ms)
// and the u8/u16/u32/u64 types, memcpy, memcmp, memset, bool.
// Hardware owns bulk toggles per connection generation and executes one packet
// per request. Software owns BOT sequencing, deadlines and recovery.
// Never send BOT RESET. Never replay WRITE(10). Recovery is port re-enumeration.

enum {
    MSC_STALL=0x001e, MSC_INVALID=0x0018,
    MSC_FAILED=0xfe01,          // valid CSW, command failed
    MSC_SUBMIT=0xff01,          // mailbox did not complete
    MSC_NAKS=0xff02,            // packet deadline
    MSC_BOT=0xff03,             // whole BOT command deadline
    MSC_PROTOCOL=0xff20, MSC_RESPONSE=0xff21,
    MSC_ABSENT=0xff30, MSC_CHANGED=0xff31, MSC_RANGE=0xff32, MSC_MISMATCH=0xff33,
    MSC_PROTECTED=0xff34, MSC_LAYOUT=0xff35,
    MSC_RECOVERY=0xff51,
};

// DOS deadlines in BIOS ticks (54.925 ms): 37 submit, 73 packet NAK,
// 547 BOT command / CSW, 91 recovery.
#define MSC_SUBMIT_MS 2030
#define MSC_PACKET_MS 4010
#define MSC_COMMAND_MS 30040
#define MSC_RECOVER_MS 5000

struct msc {
    // device (query 10)
    u8 addr, iface, inep, outep, inmps, outmps, ctlmps;
    u16 gen;
    // transaction
    u16 res, actual;
    u32 tag;
    u8 cbw[31], csw[13], cdb_op, phase;
    bool bot_active;
    u64 bot_start;
    unsigned data_received, received;
    bool sense_valid;
    u8 sense_key, sense_asc, sense_ascq;
    u8 data[512*8];                     // data stage, up to eight sectors
    // recovery
    bool own_ok; u16 own_from, own_to;
    // mounted medium
    bool mounted, writable;
    const volatile bool *revoked;              // set by the includer: no new WRITE once true
    u16 mounted_gen;
    u32 capacity, base, count;          // base/count: write window (rw only)
    u8 identity[512];                   // MBR (ro) or volume boot sector (rw)
    // telemetry (DOS URD1 equivalents)
    u32 crc, timeout, handshake, pid, deadlines, recoveries, read_retries, rejected;
    u32 sectors_read, sectors_written;
    u16 first_error; u8 first_phase, first_op; bool first_valid;
};

static u32 msc_le32(const u8 *p) { return p[0] | p[1]<<8 | p[2]<<16 | (u32)p[3]<<24; }
static u32 msc_be32(const u8 *p) { return (u32)p[0]<<24 | p[1]<<16 | p[2]<<8 | p[3]; }
static void msc_put32(u8 *p, u32 v) { p[0]=v; p[1]=v>>8; p[2]=v>>16; p[3]=v>>24; }

static void msc_first(struct msc *m)
{
    if (m->first_valid) return;
    m->first_valid=true;
    m->first_error=m->res; m->first_phase=m->phase; m->first_op=m->cdb_op;
}

// ---------------------------------------------------------------- mailbox
// Registers: 0..7 staging, 8 status (bit0 busy, bit1 done), 9/10 result,
// 11 byte pointer, 12 byte data. A pointer write needs one clock before data;
// each MMIO access is a separate bus cycle.
static void msc_put(const u8 *p, unsigned n)
{
    unsigned i;
    mb_wr(11, 0);
    for (i=0; i<n; i++) mb_wr(12, p[i]);
}
static void msc_get(u8 *p, unsigned n)
{
    unsigned i;
    mb_wr(11, 0);
    for (i=0; i<n; i++) p[i]=mb_rd(12);
}
// One request. False on a device/transport error (m->res holds it).
static bool msc_submit(struct msc *m, const u16 *w)
{
    unsigned i;
    u64 start=msc_ms();
    m->actual=0; m->res=0;
    while (mb_rd(8) & 1) {               // never submit over an in-flight request
        if (msc_ms()-start>=MSC_SUBMIT_MS) { m->res=MSC_SUBMIT; return false; }
        msc_pause();
    }
    for (i=0; i<8; i++) mb_wr(i, w[i]);
    mb_wr(8, 1);
    start=msc_ms();
    for (;;) {
        u32 s=mb_rd(8);
        if (!(s & 1) && (s & 2)) break;
        if (msc_ms()-start>=MSC_SUBMIT_MS) { m->res=MSC_SUBMIT; return false; }
        msc_pause();
    }
    m->actual=mb_rd(9);
    m->res=mb_rd(10);
    return !(m->res & 0xff);
}

// ---------------------------------------------------------------- device
static bool msc_query(struct msc *m, u8 *info)
{
    u16 w[8]={3,0,10,0,0,0,0,0};
    if (!msc_submit(m, w)) return false;
    if (m->actual!=10) { m->res=MSC_RESPONSE; return false; }
    msc_get(info, 10);
    return true;
}
// Current generation of a ready device, or false.
static bool msc_probe(struct msc *m, u16 *gen)
{
    u8 info[10];
    if (!msc_query(m, info)) return false;
    if (!(info[0] & 1)) { m->res=MSC_ABSENT; return false; }
    *gen=info[8] | info[9]<<8;
    return true;
}
static bool msc_control(struct msc *m, u16 setup0, u16 value, u16 index, u16 length)
{
    u16 w[8]={(u16)(m->addr<<2), (u16)(m->ctlmps>>2), length, setup0, value, index, 0, m->gen};
    return msc_submit(m, w);
}
// DOS usb_msc_init: bind to the current generation, check hardware toggle
// ownership, GET_MAX_LUN (STALL means LUN 0). No BOT reset.
static bool msc_init(struct msc *m)
{
    u8 info[10];
    u16 w[8]={3,0,76,0x4352,0,0,0,0};
    if (!msc_query(m, info)) return false;
    if (!(info[0] & 1)) { m->res=MSC_ABSENT; return false; }
    m->addr=info[0]>>1;
    m->iface=info[1];
    m->inep=info[2] & 15; m->outep=info[2]>>4;
    m->inmps=info[3] & 0x7f;
    m->outmps=((info[3] | info[4]<<8)>>7) & 0x7f;
    m->ctlmps=((info[4] | info[5]<<8)>>6) & 0x7f;
    m->gen=info[8] | info[9]<<8;
    if (!m->inmps || !m->outmps || !m->ctlmps) { m->res=MSC_RESPONSE; return false; }
    w[7]=m->gen;
    if (!msc_submit(m, w)) return false;
    if (m->actual!=0xa501) { m->res=MSC_RESPONSE; return false; }
    if (!msc_control(m, 0xfea1, 0, m->iface, 1)) return m->res==MSC_STALL;
    if (m->actual!=1) { m->res=MSC_RESPONSE; return false; }
    return true;
}
// Port re-enumeration (query 77) and re-bind to the new generation.
static bool msc_recover(struct msc *m)
{
    u16 w[8]={3,0,77,0x4352,0,0,0,m->gen};
    u16 from=m->gen, gen;
    u64 start;
    if (mb_rd(8) & 1) { m->res=MSC_SUBMIT; return false; }
    if (!msc_submit(m, w)) return false;
    start=msc_ms();
    for (;;) {
        if (msc_ms()-start>=MSC_RECOVER_MS) { m->res=MSC_RECOVERY; return false; }
        if (msc_probe(m, &gen) && gen!=from) break;
        if (m->res!=MSC_ABSENT && m->res && m->res!=MSC_SUBMIT) return false;
        msc_pause();
    }
    return msc_init(m);
}

// ---------------------------------------------------------------- packets
// Retain payload and toggle on NAK, duplicate or a transient wire error.
// Wire errors (CRC 12, handshake 14/15, timeout 19) are bounded at three.
static bool msc_deadline(struct msc *m)
{
    if (m->bot_active && msc_ms()-m->bot_start>=MSC_COMMAND_MS) { m->res=MSC_BOT; return true; }
    return false;
}
static bool msc_packet(struct msc *m, unsigned op, unsigned len)
{
    unsigned errors=0;
    u8 ep=op==1 ? m->inep : m->outep, mps=op==1 ? m->inmps : m->outmps;
    u16 w[8]={(u16)(m->addr<<2 | op | ep<<9 | (mps & 3)<<14), (u16)(mps>>2), (u16)len, 0,0,0,0, m->gen};
    u64 start=msc_ms();
    bool slow=m->bot_active && m->phase==3;     // CSW of any command
    for (;;) {
        unsigned e;
        if (msc_deadline(m)) return false;
        if (msc_submit(m, w)) {
            if (!(m->res & 0x300)) return true;
        } else {
            e=m->res & 0xff;
            if (m->res==MSC_SUBMIT) return false;
            if (e==0x19 && slow && op==1 && m->cdb_op==0x2a) {
                // A WRITE CSW may be silent while the media programs.
            } else if (e==0x12 || e==0x14 || e==0x15 || e==0x19) {
                if (e==0x12) m->crc++; else if (e==0x19) m->timeout++;
                else if (e==0x14) m->handshake++; else m->pid++;
                msc_first(m);
                if (++errors>3) return false;
            } else return false;
        }
        if (msc_ms()-start>=(slow ? MSC_COMMAND_MS : MSC_PACKET_MS)) {
            m->res=MSC_NAKS; m->deadlines++; msc_first(m);
            return false;
        }
    }
}
// Data/CSW IN transfer into dst. A short packet terminates it.
static bool msc_receive(struct msc *m, u8 *dst, unsigned remaining)
{
    m->received=0;
    while (remaining) {
        unsigned n=remaining<m->inmps ? remaining : m->inmps;
        if (!msc_packet(m, 1, n)) return false;
        if (m->actual>n) { m->res=MSC_PROTOCOL; return false; }
        msc_get(dst+m->received, m->actual);
        m->received+=m->actual;
        remaining-=m->actual;
        if (m->actual<n) break;
    }
    return true;
}
static bool msc_send(struct msc *m, const u8 *src, unsigned remaining)
{
    while (remaining) {
        unsigned n=remaining<m->outmps ? remaining : m->outmps;
        msc_put(src, n);
        if (!msc_packet(m, 2, n)) return false;
        if (m->actual!=n) { m->res=MSC_PROTOCOL; return false; }
        src+=n; remaining-=n;
        m->data_received+=n;
    }
    return true;
}
// GET_STATUS(endpoint); CLEAR_FEATURE(ENDPOINT_HALT) only if halted.
// The hardware resets that endpoint's toggle when the clear succeeds.
static bool msc_clear(struct msc *m, u8 ep)
{
    u8 st[2];
    if (!msc_control(m, 0x0082, 0, ep, 2)) return false;
    if (m->actual!=2) { m->res=MSC_PROTOCOL; return false; }
    msc_get(st, 2);
    if (!(st[0] & 1)) return true;
    return msc_control(m, 0x0102, 0, ep, 0);
}

// ---------------------------------------------------------------- BOT
static void msc_cdb(struct msc *m, u8 op, unsigned cdb_len, unsigned data_len, bool in)
{
    memset(m->cbw+8, 0, 23);
    msc_put32(m->cbw+8, data_len);
    m->cbw[12]=in ? 0x80 : 0;
    m->cbw[14]=cdb_len;
    m->cbw[15]=op;
    m->cdb_op=op;
}
// CBW, data, CSW. A failure other than a valid command-failed CSW leaves BOT
// state uncertain: re-enumerate, and return the original error.
static bool msc_bot(struct msc *m, const u8 *out)
{
    u32 len=msc_le32(m->cbw+8), residue;
    bool in=m->cbw[12] & 0x80;
    unsigned retry=1;
    u16 res, actual;
    m->bot_active=true; m->bot_start=msc_ms();
    memcpy(m->cbw, "USBC", 4);
    msc_put32(m->cbw+4, ++m->tag);
    m->cbw[13]=0;
    m->phase=1;
    if (!msc_send(m, m->cbw, 31)) goto bad;
    m->phase=2;
    m->data_received=0;
    if (len && in) {
        if (!msc_receive(m, m->data, len)) {
            if (m->res!=MSC_STALL || !msc_clear(m, 0x80 | m->inep)) goto bad;
        }
        m->data_received=m->received;
    } else if (len) {
        if (!msc_send(m, out, len)) {
            if (m->res!=MSC_STALL || !msc_clear(m, m->outep)) goto bad;
        }
    }
    m->phase=3;
    for (;;) {
        if (msc_receive(m, m->csw, 13)) break;
        if (m->res!=MSC_STALL || !retry-- || !msc_clear(m, 0x80 | m->inep)) goto bad;
    }
    m->res=MSC_PROTOCOL;
    if (m->received!=13 || memcmp(m->csw, "USBS", 4) || msc_le32(m->csw+4)!=m->tag) goto bad;
    residue=msc_le32(m->csw+8);
    if (residue>len) goto bad;
    if (m->csw[12]==1) { m->res=MSC_FAILED; m->bot_active=false; return false; }
    if (m->csw[12]) goto bad;
    if (m->cdb_op==0x03 || m->cdb_op==0x1a || m->cdb_op==0x5a) {
        if (residue+m->data_received!=len) goto bad;
    } else if (residue || m->data_received!=len) goto bad;
    m->res=0;
    m->bot_active=false;
    return true;
bad:
    m->bot_active=false;
    msc_first(m);
    res=m->res; actual=m->actual;
    m->recoveries++;
    m->own_ok=false; m->own_from=m->gen;
    if (msc_recover(m)) { m->own_ok=true; m->own_to=m->gen; }
    m->res=res; m->actual=actual;
    return false;
}
// REQUEST SENSE into the sense fields. Fixed or descriptor format.
static bool msc_sense(struct msc *m)
{
    u8 *d=m->data, f;
    msc_cdb(m, 0x03, 6, 18, true);
    m->cbw[19]=18;
    if (!msc_bot(m, NULL)) return false;
    if (m->data_received<8) { m->res=MSC_RESPONSE; return false; }
    f=d[0] & 0x7f;
    if (f==0x70 || f==0x71) {
        if (m->data_received<14 || d[7]<6) { m->res=MSC_RESPONSE; return false; }
        m->sense_key=d[2] & 15; m->sense_asc=d[12]; m->sense_ascq=d[13];
    } else if (f==0x72 || f==0x73) {
        m->sense_key=d[1] & 15; m->sense_asc=d[2]; m->sense_ascq=d[3];
    } else { m->res=MSC_RESPONSE; return false; }
    m->sense_valid=true;
    return true;
}
// Read path: up to three attempts, REQUEST SENSE after each command failure.
static bool msc_scsi(struct msc *m)
{
    u8 saved[23];
    unsigned attempts=3;
    memcpy(saved, m->cbw+8, 23);
    for (;;) {
        if (msc_bot(m, NULL)) return true;
        if (m->res!=MSC_FAILED) return false;
        if (!msc_sense(m)) return false;
        memcpy(m->cbw+8, saved, 23);
        m->cdb_op=saved[7];
        if (!--attempts) { m->res=MSC_FAILED; return false; }
    }
}
// Write path: once, never replayed. One REQUEST SENSE after a failure.
static bool msc_once(struct msc *m, const u8 *out)
{
    m->sense_valid=false;
    if (msc_bot(m, out)) return true;
    if (m->res==MSC_FAILED) {
        if (msc_sense(m)) m->res=MSC_FAILED;
    }
    return false;
}
static bool msc_capacity(struct msc *m, u32 *blocks)
{
    msc_cdb(m, 0x25, 10, 8, true);
    if (!msc_scsi(m)) return false;
    if (msc_be32(m->data)==0xffffffff || msc_be32(m->data+4)!=512) { m->res=MSC_LAYOUT; return false; }
    *blocks=msc_be32(m->data)+1;
    return true;
}
static bool msc_read10(struct msc *m, u32 lba, unsigned count)
{
    msc_cdb(m, 0x28, 10, 512*count, true);
    m->cbw[17]=lba>>24; m->cbw[18]=lba>>16; m->cbw[19]=lba>>8; m->cbw[20]=lba;
    m->cbw[23]=count;
    return msc_scsi(m);
}

// ---------------------------------------------------------------- writes
// MODE SENSE write-protect check; ILLEGAL REQUEST permits a fallback query.
static bool msc_fallback(struct msc *m) { return m->sense_valid && m->sense_key==5; }
static bool msc_preflight(struct msc *m)
{
    u8 page=0x3f, wp;
    for (;;) {
        msc_cdb(m, 0x1a, 6, 4, true);
        m->cbw[17]=page; m->cbw[19]=4;
        if (msc_once(m, NULL)) {
            if (m->data_received!=4 || m->data[0]<3) { m->res=MSC_RESPONSE; return false; }
            wp=m->data[2];
            goto check;
        }
        if (!msc_fallback(m)) return false;
        if (!page) break;
        page=0;
    }
    for (page=0x3f;;) {
        msc_cdb(m, 0x5a, 10, 8, true);
        m->cbw[17]=page; m->cbw[23]=8;
        if (msc_once(m, NULL)) break;
        if (!msc_fallback(m) || !page) return false;
        page=0;
    }
    if (m->data_received!=8 || (!m->data[0] && m->data[1]<6)) { m->res=MSC_RESPONSE; return false; }
    wp=m->data[3];
check:
    if (wp & 0x80) {
        m->sense_valid=true; m->sense_key=7; m->sense_asc=0x27; m->sense_ascq=0;
        m->res=MSC_PROTECTED;
        return false;
    }
    return true;
}
// SYNCHRONIZE CACHE(10), IMMED=0. Only a validated caching page reporting
// WCE=0 may excuse INVALID COMMAND (5/20/00). Re-queried every time.
static bool msc_flush(struct msc *m)
{
    const u8 *page;
    msc_cdb(m, 0x35, 10, 0, false);
    if (msc_once(m, NULL)) return true;
    if (!m->sense_valid || m->sense_key!=5 || m->sense_asc!=0x20 || m->sense_ascq) return false;
    msc_cdb(m, 0x1a, 6, 64, true);
    m->cbw[16]=8; m->cbw[17]=8; m->cbw[19]=64;
    if (msc_once(m, NULL)) {
        if (m->data_received!=24 || m->data[0]!=23 || m->data[3] || (m->data[2] & 0x80)) goto bad;
        page=m->data+4;
    } else {
        if (!msc_fallback(m)) return false;
        msc_cdb(m, 0x5a, 10, 64, true);
        m->cbw[16]=8; m->cbw[17]=8; m->cbw[23]=64;
        if (!msc_once(m, NULL)) return false;
        if (m->data_received!=28 || m->data[0] || m->data[1]!=0x1a || m->data[6] || m->data[7] ||
            (m->data[3] & 0x80)) goto bad;
        page=m->data+8;
    }
    if ((page[0] & 0x7f)!=8 || page[1]!=18 || (page[2] & 4)) goto bad;
    return true;
bad:
    m->res=MSC_RESPONSE;
    return false;
}
static bool msc_write10(struct msc *m, u32 lba, const u8 *p)
{
    msc_cdb(m, 0x2a, 10, 512, false);
    m->cbw[17]=lba>>24; m->cbw[18]=lba>>16; m->cbw[19]=lba>>8; m->cbw[20]=lba;
    m->cbw[23]=1;
    return msc_once(m, p);
}

// ---------------------------------------------------------------- layout
// Both write-fence validators from the S3 (CP71 FAT32, CP74 GPT), unchanged
// in substance. Read-only discovery exposes the whole device.
static bool msc_sig(const u8 *p) { return p[510]==0x55 && p[511]==0xaa; }
static bool msc_zero(const u8 *p, unsigned n) { while (n--) if (*p++) return false; return true; }
static bool msc_mbr(const u8 *m, u32 cap, u32 *base, u32 *count)
{
    const u8 *e=m+446;
    if (!msc_sig(m) || (e[0] & 127) || (e[4]!=11 && e[4]!=12) || !msc_zero(e+16, 48)) return false;
    *base=msc_le32(e+8); *count=msc_le32(e+12);
    return *base && *base<cap && *count && *count<=cap-*base;
}
static bool msc_fat32(const u8 *p, u32 base, u32 count)
{
    u32 reserved=p[14] | p[15]<<8, sz=msc_le32(p+36), n=msc_le32(p+32), spc=p[13], clusters;
    if (!msc_sig(p) || p[11] || p[12]!=2 || !spc || spc>128 || (spc & (spc-1)) ||
        !reserved || p[16]!=2 || p[17] || p[18] || p[19] || p[20] || p[22] || p[23] ||
        msc_le32(p+28)!=base || !n || n>count || reserved>=n || !sz || sz>(n-reserved)/2 ||
        msc_le32(p+40)) return false;
    clusters=(n-reserved-2*sz)/spc;
    return clusters>=65525 && clusters<0xffffff0 && (u64)sz*128>=(u64)clusters+2 &&
           msc_le32(p+44)>=2 && msc_le32(p+44)<clusters+2;
}
static u32 msc_crc32(u32 c, const u8 *p, unsigned n)
{
    unsigned j;
    while (n--) { c^=*p++; for (j=0; j<8; j++) c=(c>>1)^((c & 1) ? 0xedb88320U : 0); }
    return c;
}
static bool msc_lba64(const u8 *p, u32 v) { return msc_le32(p)==v && !msc_le32(p+4); }
static bool msc_header(u8 *p, u32 cap, bool backup)
{
    u32 crc=msc_le32(p+16);
    msc_put32(p+16, 0);
    return !memcmp(p, "EFI PART", 8) && msc_le32(p+8)==0x10000 && msc_le32(p+12)==92 &&
        !msc_le32(p+20) && ~msc_crc32(~0U, p, 92)==crc && !msc_zero(p+56, 16) &&
        msc_lba64(p+24, backup ? cap-1 : 1) && msc_lba64(p+32, backup ? 1 : cap-1) &&
        !msc_le32(p+44) && !msc_le32(p+52) && msc_le32(p+40)>=34 && msc_le32(p+48)<=cap-34 &&
        msc_lba64(p+72, backup ? cap-33 : 2) && msc_le32(p+80)==128 && msc_le32(p+84)==128;
}
// mbr: sector 0. -1 transport, 0 unsupported, 1 match.
static int msc_gpt(struct msc *m, const u8 *mbr, u32 cap, u32 *base, u32 *count)
{
    static const u8 basic[16]={0xa2,0xa0,0xd0,0xeb,0xe5,0xb9,0x33,0x44,
                               0x87,0xc0,0x68,0xb6,0xb7,0x26,0x99,0xc7};
    const u8 *e=mbr+446;
    u8 h[92], entry[128], *p=m->data;
    u32 lo=0, hi=0, table, crc;
    unsigned copy, i;
    if (cap<68 || !msc_sig(mbr) || e[0] || e[4]!=0xee || msc_le32(e+8)!=1 ||
        (msc_le32(e+12)!=cap-1 && msc_le32(e+12)!=0xffffffff) || !msc_zero(e+16, 48)) return 0;
    for (copy=0; copy<2; copy++) {
        if (!msc_read10(m, copy ? cap-1 : 1, 1)) return -1;
        if (!msc_header(p, cap, copy!=0)) return 0;
        if (!copy) memcpy(h, p, sizeof h);
        else if (memcmp(h+40, p+40, 32) || msc_le32(p+88)!=msc_le32(h+88)) return 0;
        table=msc_le32(p+72); crc=~0U;
        for (i=0; i<32; i+=8) {
            unsigned skip;
            if (!msc_read10(m, table+i, 8)) return -1;
            crc=msc_crc32(crc, p, 4096);
            if (!i) {
                if (!copy) {
                    if (memcmp(p, basic, 16) || msc_zero(p+16, 16) ||
                        msc_le32(p+36) || msc_le32(p+44) || !msc_zero(p+48, 8)) return 0;
                    lo=msc_le32(p+32); hi=msc_le32(p+40);
                    if (lo<msc_le32(h+40) || hi>msc_le32(h+48) || hi<lo) return 0;
                    memcpy(entry, p, sizeof entry);
                } else if (memcmp(entry, p, sizeof entry)) return 0;
            }
            skip=i ? 0 : 128;
            if (!msc_zero(p+skip, 4096-skip)) return 0;
        }
        if (~crc!=msc_le32(h+88)) return 0;
    }
    *base=lo; *count=hi-lo+1;
    return 1;
}

// ---------------------------------------------------------------- medium
// Identify and, for rw, validate the write window. Mounted state is set only
// after a final generation check. Writable authorization is never automatic.
static bool msc_mount(struct msc *m, bool rw)
{
    u8 mbr[512];
    u32 cap, base=0, count=0;
    u16 gen;
    int g;
    m->mounted=false; m->writable=false;
    if (!msc_init(m)) return false;
    gen=m->gen;
    if (!msc_capacity(m, &cap)) return false;
    if (!msc_read10(m, 0, 1)) return false;
    memcpy(mbr, m->data, 512);
    if (rw) {
        if (!msc_mbr(mbr, cap, &base, &count)) {
            g=msc_gpt(m, mbr, cap, &base, &count);
            if (g<0) return false;
            if (!g) { m->res=MSC_LAYOUT; return false; }
        }
        if (!msc_read10(m, base, 1)) return false;
        if (!msc_fat32(m->data, base, count)) { m->res=MSC_LAYOUT; return false; }
        count=msc_le32(m->data+32);             // the FAT32 volume, inside the partition
        // Writable only with a working flush or validated write-through.
        if (!msc_preflight(m) || !msc_flush(m)) return false;
        if (!msc_read10(m, base, 1)) return false;
        memcpy(m->identity, m->data, 512);
    } else memcpy(m->identity, mbr, 512);
    if (!msc_probe(m, &gen) || gen!=m->gen) { m->res=MSC_CHANGED; return false; }
    m->capacity=cap; m->base=base; m->count=count;
    m->mounted_gen=gen; m->mounted=true; m->writable=rw;
    return true;
}
// DOS media_ready: the mounted medium on the same connection generation.
static bool msc_ready(struct msc *m)
{
    u16 gen;
    if (!m->mounted) { m->res=MSC_CHANGED; return false; }
    if (!msc_probe(m, &gen)) { m->mounted=false; return false; }
    if (gen!=m->mounted_gen) { m->mounted=false; m->res=MSC_CHANGED; return false; }
    return true;
}
// After our own recovery from the mounted generation, a read-only mount may
// accept the new generation for the same medium (capacity and MBR). A
// writable mount never survives a generation change (CP76 write fence):
// explicit detach and a fresh scan-rw are required.
static bool msc_adopt(struct msc *m)
{
    u32 cap;
    u16 gen;
    if (m->writable || !m->own_ok || m->own_from!=m->mounted_gen) return false;
    m->own_ok=false;
    if (!msc_probe(m, &gen) || gen!=m->own_to) return false;
    if (!msc_capacity(m, &cap) || cap!=m->capacity) return false;
    if (!msc_read10(m, 0, 1)) return false;
    if (memcmp(m->data, m->identity, 512)) return false;
    if (!msc_probe(m, &gen) || gen!=m->own_to) return false;
    m->mounted_gen=gen;
    return true;
}

// Read count (1..8) sectors at a mounted-relative LBA into m->data.
// One recovery per call, only for a READ, never for a write.
static int msc_read(struct msc *m, u32 lba, unsigned count)
{
    u32 limit=m->writable ? m->count : m->capacity;
    bool replayed=false;
    if (!count || count>8 || lba>=limit || count>limit-lba) { m->res=MSC_RANGE; return -1; }
    for (;;) {
        if (!msc_ready(m)) return -1;
        if (msc_read10(m, lba+(m->writable ? m->base : 0), count)) {
            if (!msc_ready(m)) return -1;
            m->sectors_read+=count;
            return 0;
        }
        if (replayed || m->res==MSC_FAILED || !msc_adopt(m)) {
            m->rejected++;
            m->mounted=false;
            return -1;
        }
        replayed=true;
        m->read_retries++;
    }
}
// One sector at a window-relative LBA. DOS write_request: preflight, flush,
// WRITE(10) once, flush, READ(10) and compare. Any failure revokes the mount.
static int msc_write(struct msc *m, u32 lba, const u8 *p)
{
    u8 copy[512];
    if (!m->mounted || !m->writable || lba>=m->count) { m->res=MSC_RANGE; return -1; }
    memcpy(copy, p, 512);
    if (!msc_ready(m) || !msc_preflight(m) ||
        !msc_ready(m) || !msc_flush(m) ||
        !msc_ready(m)) goto revoke;
    // Last point before a modifying command. An issued WRITE resolves without replay.
    if (m->revoked && *m->revoked) { m->res=MSC_CHANGED; goto revoke; }
    if (!msc_write10(m, m->base+lba, copy) ||
        !msc_ready(m) || !msc_flush(m) ||
        !msc_ready(m) || !msc_read10(m, m->base+lba, 1) ||
        !msc_ready(m)) goto revoke;
    if (memcmp(m->data, copy, 512)) { m->res=MSC_MISMATCH; goto revoke; }
    m->sectors_written++;
    return 0;
revoke:
    m->mounted=false;
    m->writable=false;
    return m->res==MSC_PROTECTED || (m->sense_valid && m->sense_key==7) ? -2 : -1;
}
