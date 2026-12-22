static bool installed_on_card(void)
{
    static FILINFO fi;
    char line[sizeof hook-1];
    UINT got=0;
    if(f_open(&s_f,AUTO,FA_READ)!=FR_OK) return false;
    bool ok=f_size(&s_f)>=sizeof line && f_lseek(&s_f,f_size(&s_f)-sizeof line)==FR_OK &&
            f_read(&s_f,line,sizeof line,&got)==FR_OK && got==sizeof line &&
            !memcmp(line,hook,sizeof line);
    if(f_close(&s_f)!=FR_OK || !ok) return false;
    uint8_t *copy=heap_caps_malloc(sizeof guest,MALLOC_CAP_SPIRAM);
    if(!copy) return false;
    ok=read_exact(COM,copy,sizeof guest) && !memcmp(copy,guest,sizeof guest);
    free(copy);
    return ok && f_stat(game_files[1],&fi)==FR_OK && !(fi.fattrib&AM_DIR) && fi.fsize;
}
bool dos_installed(void)
{
    char msg[96],vol[3]="";
    if(!card_begin(msg,sizeof msg)) return false;
    bool ready=mount(AUTO,vol) && installed_on_card();
    if(vol[0]) f_mount(NULL,vol,0);
    card_end();
    return ready;
}
