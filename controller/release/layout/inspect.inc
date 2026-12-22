#include "layout.h"
#include "journal.h"
#include "sd.h"

static bool layout_sector(uint32_t lba,uint8_t *data)
{
    static uint8_t again[512];
    return sd_native_read(lba,data) && sd_native_read(lba,again) && !memcmp(data,again,512);
}

static bool layout_snapshot(sd_snapshot *s,linux_layout *result)
{
    sd_info_t info;
    uint8_t cid[16];
    if(!sd_init(&info) || !info.ccs || info.sectors<3 ||
       !sd_extent_identity(s->cid) || !layout_sector(0,s->mbr) ||
       !layout_sector(1,s->boot))return false;
    bool gpt=!memcmp(s->boot,"EFI PART",8);
    s->sectors=info.sectors;
    if(!layout_sector(info.sectors-1,s->boot))return false;
    gpt|=!memcmp(s->boot,"EFI PART",8);
    memset(s->boot,0,sizeof s->boot);
    *result=layout_find(s,gpt,layout_sector);
    return layout_sector(0,s->boot) && !memcmp(s->mbr,s->boot,512) &&
           sd_extent_identity(cid) && !memcmp(cid,s->cid,16);
}

static esp_err_t h_linux_layout(httpd_req_t *req)
{
    static sd_snapshot s;
    linux_layout p={0};
    char msg[128];
    httpd_resp_set_hdr(req,"Cache-Control","no-store");
    if(!ops_session_begin(msg,sizeof msg))return send_result(req,false,msg,-1);
    shell_reset_state();
    uint32_t st;
    bool menu=!journal_pending() && !lease_active() && shell_present(NULL) &&
              shell_cmd(SH_STATUS,0,&st) && st>>24==1;
    bool ok=false;
    if(menu){
        ok=layout_snapshot(&s,&p);
        if(!shell_cmd(SH_SPI_CFG,(255<<8)|1,NULL))ok=false;
    }
    ops_session_end();
    if(!ok)return send_result(req,false,menu ?
        "Cannot verify the SDHC/SDXC card. Check the card and try again." :
        "Return to the main menu and finish any pending recovery first.",-1);
    const sd_layout *a=&p.table;
    if(!a->valid)memset(&p.table,0,sizeof p.table);
    char out[768];
    int n=snprintf(out,sizeof out,
        "{\"ok\":true,\"sectors\":%u,\"start\":%u,\"length\":%u,\"largest\":%u,"
        "\"message\":\"%s\",\"partitions\":[[%u,%u,%u],[%u,%u,%u],[%u,%u,%u],[%u,%u,%u]]}",
        (unsigned)s.sectors,(unsigned)p.start,SD_LINUX_LENGTH,(unsigned)p.largest,
        p.reason?p.reason:"16 GiB fits in unallocated space. Contents have not been checked.",
#define ENTRY(i) a->type[i],(unsigned)a->start[i],(unsigned)a->length[i]
        ENTRY(0),ENTRY(1),ENTRY(2),ENTRY(3));
#undef ENTRY
    if(n<0 || (size_t)n>=sizeof out)return send_result(req,false,"Layout report too large",-1);
    return send_json(req,out);
}
