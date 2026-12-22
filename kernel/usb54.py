# Extend CP53. Op 3 carries two requested sectors in one CRC-protected frame.
exec(open('/kernel/usb53.py').read())
def usb(a,b): change('block/tlusb.c',a,b)
usb('usb_reply[UH+512],usb_frame[UH+512]','usb_reply[UH+1024],usb_frame[UH+1024]')
usb('if (n!=UH && n!=UH+512)', 'if (n!=UH && n!=UH+512 && n!=UH+1024)')
usb('u32 *capacity,struct page *page,unsigned offset)', 'u32 *capacity,struct page *page,unsigned offset, const struct bio_vec *second)')
usb('buf[4]=read_sector?2:1;', 'buf[4]=second ? 3 : (read_sector ? 2 : 1);')
usb('usb_reply_len!=UH+512', 'usb_reply_len!=(second ? UH+1024 : UH+512)')
usb('atomic_inc(&usb_reads);','''if (second) {
            v=kmap_local_page(second->bv_page);
            memcpy(v+second->bv_offset,usb_reply+UH+512,512);
            kunmap_local(v);
            flush_dcache_page(second->bv_page);
        }
        atomic_add(second ? 2 : 1,&usb_reads);''')
usb('usb_request(false,0,&blocks,NULL,0)', 'usb_request(false,0,&blocks,NULL,0,NULL)')
usb('usb_transfer(struct bio *bio)', 'usb_transfer(struct bio *bio,struct bio *paired)')
usb('''        for (i=0;i<bv.bv_len;i+=512)
            if (usb_request(true,sector++,NULL,bv.bv_page,bv.bv_offset+i)) {
                WRITE_ONCE(usb_bad,true);
                return false;
            }''','''        for (i=0;i<bv.bv_len;) {
            struct bio_vec next,*second=NULL;
            if (paired) {
                next=bio_iter_iovec(paired,paired->bi_iter);
                if (bv.bv_len!=512 || next.bv_len!=512) return false;
                second=&next;
            } else if (bv.bv_len-i>=1024) {
                next=bv;
                next.bv_offset+=i+512;
                next.bv_len=512;
                second=&next;
            }
            if (usb_request(true,sector,NULL,bv.bv_page,bv.bv_offset+i,second)) {
                WRITE_ONCE(usb_bad,true);
                return false;
            }
            sector+=second ? 2 : 1;
            i+=second ? 1024 : 512;
        }''')
usb('''        spin_lock_irq(&usb_io_lock);
        bio=bio_list_pop(&usb_pending);
        spin_unlock_irq(&usb_io_lock);
        if (!bio) break;
        if (usb_transfer(bio)) bio_endio(bio);
        else bio_io_error(bio);''','''        struct bio *paired=NULL,*head;
        bool ok;
        spin_lock_irq(&usb_io_lock);
        bio=bio_list_pop(&usb_pending);
        head=usb_pending.head;
        // FAT submits single-sector bios for cluster readahead. Pair only
        // already queued reads in order. No prefetch past requested data.
        if (bio && head && bio->bi_bdev==head->bi_bdev &&
            bio->bi_iter.bi_size==512 && head->bi_iter.bi_size==512 &&
            bio->bi_iter.bi_sector+1==head->bi_iter.bi_sector)
            paired=bio_list_pop(&usb_pending);
        spin_unlock_irq(&usb_io_lock);
        if (!bio) break;
        ok=usb_transfer(bio,paired);
        if (ok) bio_endio(bio); else bio_io_error(bio);
        if (paired) {
            if (ok) bio_endio(paired); else bio_io_error(paired);
        }''')
