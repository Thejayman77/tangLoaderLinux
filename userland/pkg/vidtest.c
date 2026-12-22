// Visual comparison for the 128x32 Linux text console. No HDMI hardware counters.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

enum { W=128, H=30, DURATION=5000, BLOCK=4096 };
static unsigned char src[65536] __attribute__((aligned(BLOCK)));
static unsigned char dst[65536];
static char frame[H][W+2];
static volatile sig_atomic_t stop;
static const char *labels[]={"","IDLE","RAM COPY","REDRAW","SD FILE","2ND FILE","MOTION"};
static const char *units[]={"","idle","64 KiB copies","redraws","4 KiB reads","4 KiB reads","frames"};
static struct termios saved;
static const char *path[2]={"/usr/tl59/busybox",NULL};
static unsigned counts[7], seen[7];
static int fd=-1, direct, failed, requested, mode[7];
static off_t size, pos;

static void interrupted(int sig) { (void)sig; stop=1; }
static int64_t ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (int64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static int output(const char *s, size_t n) {
    while(n) {
        ssize_t r=write(1,s,n);
        if(r<0 && errno==EINTR) continue;
        if(r<=0) { stop=1; return 0; }
        s+=r; n-=(size_t)r;
    }
    return 1;
}
static void text(const char *s) { output(s,strlen(s)); }
static void restore(void) {
    tcsetattr(0,TCSANOW,&saved);
    text("\033[?25h\033[32;1H\033[K\r\n");
}
static void picture(unsigned tick, int motion) {
    for(int y=0;y<H;y++) {
        char *line=frame[y];
        line[0]=line[W-1]=(y==0||y==H-1)?'+':'|';
        line[W]='\r'; line[W+1]='\n';
        for(int x=1;x<W-1;x++) {
            char c=' ';
            if(y==0||y==H-1) c=x%16?'-':'+';
            else if(!motion) {
                if(y>=10 && y<20) c=(x+y)%2?'#':' ';
                if(y>=20) c="  .:-=+*#%@#*+=:"[x/8];
            } else {
                // Distant ridges, a stationary sun and perspective lane markers.
                int d=y-13, a=x-93, b=y-7;
                if(d<=0) {
                    if((x*61+y*41)%179==0) c='.';
                    if(a*a+4*b*b<=64) c=y%2?'=':'+';
                    int ridge=abs((x+(int)(tick/4))%32-16)/3+abs(x%13-6)/2;
                    if(13-y<=ridge) c=13-y==ridge?'^':':';
                } else {
                    int bend=abs((int)(tick%80)-40)-20;
                    int dist=abs(x-64-bend*(16-d)/16);
                    int z=160/d-(int)(tick%200);
                    if(dist==3*d) c='|';
                    else if(dist<3*d) c=dist<2 && (z&4)?'#':' ';
                    else if((dist+z*2)%17==0) c='.';
                    else if(dist==3*d+4 && (z&7)==0) c='!';
                }
            }
            line[x]=c;
        }
    }
}
static void draw(void) {
    text("\033[2;1H");
    output((char *)frame,sizeof(frame)-2);
}
static int openfile(const char *file) {
    struct stat st;
    if(stat(file,&st) || !S_ISREG(st.st_mode) || st.st_size<BLOCK) return -1;
    size=st.st_size; pos=0;
#ifdef O_DIRECT
    fd=open(file,O_RDONLY|O_DIRECT);
    if(fd>=0) { direct=1; return 0; }
#endif
    direct=0;
    fd=open(file,O_RDONLY);
    return fd<0?-1:0;
}
static int readblock(const char *file) {
    ssize_t n=pread(fd,src,BLOCK,pos);
    if(n<0 && direct && (errno==EINVAL || errno==EOPNOTSUPP)) {
        close(fd); direct=0;
        fd=open(file,O_RDONLY);
        if(fd<0) return -1;
        n=pread(fd,src,BLOCK,pos);
    }
    if(n!=BLOCK) return -1;
    pos+=BLOCK;
    if(size-pos<BLOCK) pos=0;
    return 0;
}
static void run(int p,int automatic) {
    unsigned done=0;
    int disk=p==4||p==5;
    const char *file=disk?path[p-4]:NULL;
    if(disk && openfile(file)) { failed=p; stop=1; return; }
    seen[p]=1;
    picture(0,p==6);
    draw();
    int64_t start=ms(), next=start, now=start;
    while(!stop) {
        now=ms();
        if(automatic && now-start>=DURATION) break;
        if(now>=next) {
            char title[150];
            snprintf(title,sizeof title,"\033[1;1H  VIDTEST   %d / %-10s  %-9s  %3lds   %u %s   %s\033[K",
                p,labels[p],automatic?"AUTO":"HOLD",(long)((now-start)/1000),done,
                units[p],disk?(direct?"direct":"buffered, may be cached"):"");
            text(title);
            next=now+1000;
        }
        struct pollfd in={0,POLLIN,0};
        int ready=poll(&in,1,p==1?100:p==6?30:0);
        if(ready<0 && errno==EINTR) continue;
        if(ready<0 || (ready>0 && !(in.revents&POLLIN))) { stop=1; break; }
        if(ready>0) {
            char c;
            if(read(0,&c,1)!=1 || c==27 || c=='q' || c=='Q' || c==3) { stop=1; break; }
            if(c=='a'||c=='A') { requested=7; break; }
            if(c>='1' && c<='6' && (c!='5'||path[1])) { requested=c-'0'; break; }
        }
        if(p==1) continue;
        if(p==2) {
            memcpy(dst,src,sizeof dst);
            __asm__ volatile("" : : "r"(dst) : "memory");
        } else if(p==3) draw();
        else if(disk) {
            if(readblock(file)) { if(!stop) failed=p; stop=1; break; }
        } else { picture(done+1,1); draw(); }
        done++;
    }
    counts[p]+=done;
    mode[p]=direct;
    if(fd>=0) { close(fd); fd=-1; }
}
int main(int argc,char **argv) {
    struct winsize w={0};
    if(argc>2 || (argc==2 && argv[1][0]=='-')) {
        puts("vidtest [optional-second-file]   5 seconds per load, then exit\n"
             "1 idle  2 copy  3 redraw  4 SD  5 second file  6 motion  A auto  Q quit");
        return argc>2;
    }
    if(argc==2) path[1]=argv[1];
    if(!isatty(1) || tcgetattr(0,&saved) ||
       (!ioctl(1,TIOCGWINSZ,&w) && ((w.ws_col && w.ws_col<W)||(w.ws_row && w.ws_row<32)))) {
        fprintf(stderr,"Use the 128x32 Tang console.\n"); return 1;
    }
    for(int i=0;i<65536;i++) src[i]=(unsigned char)(i*73);
    struct sigaction sa={0};
    sa.sa_handler=interrupted;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT,&sa,NULL); sigaction(SIGTERM,&sa,NULL); sigaction(SIGHUP,&sa,NULL);
    struct termios t=saved;
    t.c_lflag&=~(ICANON|ECHO);
    t.c_iflag&=~IXON;
    t.c_cc[VMIN]=1; t.c_cc[VTIME]=0;
    if(tcsetattr(0,TCSANOW,&t)) return 1;
    text("\033[?25l\033[32;1H  Hold: 1 idle   2 RAM   3 redraw   4 SD   ");
    text(path[1]?"5 second file   ":"");
    text("6 motion      A auto (5s each)     Q / Esc quit\033[K");
    int automatic=1;
    for(int p=1;!stop && p<=6;) {
        if(p==5 && !path[1]) { p++; continue; }
        requested=0;
        run(p,automatic);
        if(requested) { automatic=requested==7; p=automatic?1:(int)requested; }
        else p++;
    }
    restore();
    puts("VIDTEST   Work completed (not HDMI error counts)");
    for(int i=2;i<=6;i++) if(seen[i])
        printf("  %-10s %8u %s%s\n",labels[i],counts[i],units[i],
            i==4||i==5?(mode[i]?" (direct)":" (buffered)"):"");
    if(failed) fprintf(stderr,"Read failed on %s. Use a regular file of at least 4096 bytes.\n",path[failed-4]);
    return failed?1:0;
}
