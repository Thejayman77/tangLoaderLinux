#include "manage.h"
static bool part_open;
static sd_report part_report;
static void inspect_card(void)
{
    sd_report *report=malloc(sizeof *report);
    if(!report) { strcpy(s_msg,"Out of memory"); return; }
    xSemaphoreGive(s_mx);
    sd_inspect(report);
    xSemaphoreTake(s_mx,portMAX_DELAY);
    if(s_active && s_mode==M_HOME && s_nl && s_left[s_lsel].kind==L_SET && s_rsel==S_PART) {
        part_report=*report;
        part_open=true;
    }
    free(report);
}
