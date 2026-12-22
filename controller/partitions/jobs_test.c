#include "metadata.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define TL_MBR_WRITE 1
#define pdPASS 1
typedef int httpd_req_t;
typedef int esp_err_t;
static char s_json[4096];
static int started,freed;
static enum phase result;
static void (*task)(void *);
static unsigned esp_random(void){static unsigned seed=11;return ++seed;}
static void httpd_resp_set_hdr(int *r,const char *k,const char *v){(void)r;(void)k;(void)v;}
static int send_json(int *r,const char *s){(void)r;assert(s==s_json);return 0;}
static int xTaskCreate(void (*f)(void *),const char *s,int n,void *ctx,int prio,void *out){
    assert(s && n && !ctx && prio && !out);task=f;return ++started<=3;
}
static void vTaskDelete(void *p){assert(!p);}
const char *tool_repair(archive *a){assert(a);return "repair";}
const char *tool_apply(bool r,bool c,const uint8_t orig[512],const archive *a){
    assert(!r && c && orig[0]==9 && a);return "apply";
}
enum phase tool_outcome(void){return result;}
bool tool_mount_failed(void){return false;}
void meta_free(archive *a){assert(a);freed++;}
#include "jobs.inc"
int main(void){
    sd_jobs_init(true);
    uint8_t sector[512]={9};
    archive *stub=(archive *)sector;
    h_sd_status(NULL);
    for(int i=0;i<3;i++){
        unsigned id=job_next;
        submit_job(NULL,stub,i==0?sector:NULL,false,true);
        assert(job_id==id && job_next!=id && strstr(s_json,"running"));
        h_sd_status(NULL);assert(job_id==id);
        result=i==0?VERIFIED:i==1?REFUSED:UNKNOWN;
        task(NULL);
        for(int j=0;j<2;j++){
            h_sd_status(NULL);
            assert(strstr(s_json,i==0?"verified":i==1?"refused":"unknown"));
            assert(inspect_required==(i==2) && job_id==id && freed==i+1);
        }
    }
    inspect_required=false;
    submit_job(NULL,stub,NULL,false,false);
    assert(strstr(s_json,"refused") && freed==4);
    sd_snapshot orig={.sectors=125042688,.cid={42}};
    memcpy(orig.mbr+446,(uint8_t[]){128,1,1,0,12,254,255,255,63,0,0,0,213,234,255,0},16);
    orig.mbr[510]=orig.boot[510]=85;orig.mbr[511]=orig.boot[511]=170;
    uint8_t *b=orig.boot;
    b[12]=2;b[13]=64;b[14]=32;b[16]=2;b[28]=63;
    memcpy(b+32,orig.mbr+458,4);b[37]=8;b[44]=2;b[48]=1;
    sd_snapshot installed=orig;
    assert(sd_propose(&orig,installed.mbr));
    unsigned previous=boot_id;
    atomic_store(&job_phase,RUNNING);
    journal_start(0x1234,CREATE_LINUX);
    assert(journal_arm(&orig,installed.mbr) && !journal_inspect(&orig));
    sd_jobs_init(true);
    h_sd_status(NULL);
    assert(boot_id!=previous && job_id==0x1234 && strstr(s_json,"unknown") && inspect_required && journal_pending());
    sd_snapshot wrong=orig;
    wrong.cid[0]++;
    assert(!journal_inspect(&wrong));
    wrong=installed;wrong.mbr[SD_SLOT+1]^=1;
    assert(!journal_inspect(&wrong));
    sd_jobs_init(true);
    assert(journal_pending() && journal_inspect(&installed));
    sd_jobs_init(true);
    assert(!journal_pending() && atomic_load(&job_phase)==IDLE);
    journal_start(6,CREATE_LINUX);
    assert(journal_arm(&orig,installed.mbr));
    sd_jobs_init(true);
    assert(journal_inspect(&orig));
    journal_start(7,RESTORE_MBR);
    assert(journal_arm(&installed,orig.mbr) && journal_finish(true));
    sd_jobs_init(true);
    assert(!journal_pending());
    FILE *file=fopen("./sd-job.v1","wb");assert(file);fputs("partial",file);fclose(file);
    sd_jobs_init(true);
    assert(journal_pending() && !journal_inspect(&orig) && inspect_required);
    sd_jobs_init(false);
    assert(journal_pending() && inspect_required);
    puts("PASS reset during RUNNING, boot ID, unknown job, CID and torn-table rejection, persistence, corrupt record and mount failure");
    puts("PASS asynchronous job ID, retained states, inspection lock, allocation failure and cleanup");
}
