#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <poll.h>
#include <signal.h>
#include <termios.h>
#include <stdint.h>
static volatile sig_atomic_t done;
static void stop(int sig) { (void)sig; done=1; }
static void meter(const char *title, unsigned long long used, unsigned long long total) {
    if (!total) {printf("  %-10s sampling...\n",title);return;}
    unsigned pct=used*100/total;
    printf("  %-10s \033[%dm",title,pct>=90?91:pct>=70?93:96);
    for(unsigned i=0;i<40;i++) putchar(i*100<pct*40?'#':'.');
    printf("\033[0m  %3u%%\n",pct);
}
int main(int argc,char **argv) {
    int once=argc==2 && !strcmp(argv[1],"--once");
    struct termios orig,t;
    int tty=!once && !tcgetattr(0,&orig);
    if (tty) {
        signal(SIGINT,stop);signal(SIGTERM,stop);signal(SIGHUP,stop);
        t=orig;t.c_lflag&=~(ICANON|ECHO);t.c_cc[VMIN]=1;t.c_cc[VTIME]=0;
        if(tcsetattr(0,TCSANOW,&t)) return 1;
    }
    unsigned long long last=0,idle=0;
    while (!done) {
        char line[256],load[128]="unavailable",up[40]="?";
        unsigned long long a[8]={0},sum=0,rest=0;
        unsigned mem=0,avail=0;
        FILE *f=fopen("/proc/stat","r");
        if(f) {
            if(fgets(line,sizeof line,f)) {
                char *p=line+3;
                for(int i=0;i<8;i++) { a[i]=strtoull(p,&p,10);sum+=a[i]; }
                rest=a[3]+a[4];
            }
            fclose(f);
        }
        f=fopen("/proc/meminfo","r");
        if(f) {
            while(fgets(line,sizeof line,f)) {
                sscanf(line,"MemTotal: %u",&mem);sscanf(line,"MemAvailable: %u",&avail);
            }
            fclose(f);
        }
        f=fopen("/proc/loadavg","r");if(f){fgets(load,sizeof load,f);fclose(f);}
        f=fopen("/proc/uptime","r");if(f){fscanf(f,"%39s",up);fclose(f);}
        printf("\033[H\033[2J\n  \033[96mP U L S E\033[0m     System monitor      %s s up\n\n",up);
        if(last && sum>last && rest>=idle && rest-idle<=sum-last) meter("CPU",sum-last-(rest-idle),sum-last);
        else meter("CPU",0,0);
        last=sum;idle=rest;
        meter("RAM",mem>=avail?mem-avail:0,mem);
        printf("\n  Available  %u / %u KiB\n  Load       %s\n  Network    RX bytes       TX bytes\n",avail,mem,load);
        f=fopen("/proc/net/dev","r");
        if(f) {
            while(fgets(line,sizeof line,f)) {
                char *p=strchr(line,':');if(!p) continue;
                *p++=0;unsigned long long rx=strtoull(p,&p,10);
                for(int i=1;i<8;i++) strtoull(p,&p,10);
                printf("  %-10s %-14llu %llu\n",line,rx,strtoull(p,NULL,10));
            }
            fclose(f);
        }
        if(!tty)break;
        printf("\n  \033[93mq\033[0m quit     refresh every 2 seconds\n");fflush(stdout);
        struct pollfd wait={0,POLLIN,0};char key;
        if(poll(&wait,1,2000)>0 && (read(0,&key,1)!=1 || key=='q')) break;
    }
    if(tty)tcsetattr(0,TCSANOW,&orig);
    return 0;
}
