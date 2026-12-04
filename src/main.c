#include "host.h"
#include "entry.h"
#include "recomp/ega.h"
#include "recomp/platform/font8x8.h"
#include "opl.h"
#include "soundblaster.h"
#include "menu.h"
#include "pic.h"
#include <SDL.h>
#include <string.h>
#include <io.h>
#include <fcntl.h>
#include <direct.h>
#include <time.h>

static CPU cpu_state;
static DosState dos;
static SDL_Window *window;
static SDL_Renderer *renderer;
static SDL_Texture *texture;
static Uint32 started, last_frame, duration;
static int headless, status, width=320, height=200;
static _Atomic int muted,paused;
static int integer_scale,menu_open,menu_selected,hidden;
static int start_fullscreen;
static int window_w=1280,window_h=720;
static double game_speed=1.0;
static unsigned long long blocks;
unsigned long g_last_enter;
static const char *shot="work/latest.bmp", *keys="";
static Uint32 next_key;
static const char *capture_dir;
static Uint32 capture_ms=2000,next_capture;
static int trace_input;
static double next_irq, bios_time;
static unsigned long long irq0_count;
static void audio(void *ud,Uint8 *stream,int len);
static Uint32 last_audio;
static FILE *audio_record;
static uint32_t audio_bytes;
static uint32_t *profile_hits;
static void menu_action(int row){
    switch(row){
        case 0:menu_open=paused=0;break;
        case 1:game_speed=game_speed==1.0?2.0:1.0;break;
        case 2:integer_scale=!integer_scale;break;
        case 3:muted=!muted;break;
        case 4:if(window)SDL_SetWindowFullscreen(window,(SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?0:SDL_WINDOW_FULLSCREEN_DESKTOP);break;
        case 5:cpu_state.halted=1;break;
    }
}

void unsupported(CPU *c) { fprintf(stderr,"Unsupported instruction at %04X:%04X\n",c->cs,c->ip);status=3;c->halted=1; }
void changed_code(CPU *c) { fprintf(stderr,"Changed code at %04X:%04X; static specialization required\n",c->cs,c->ip);status=5;c->halted=1; }
void recomp_div0(const char *operation) { CPU *c=&cpu_state; (void)operation; fprintf(stderr,"Division fault at %04X:%04X\n",c->cs,c->ip);status=4;c->halted=1; }
int recomp_dispatch(CPU *c,uint16_t s,uint16_t o) { c->cs=s;c->ip=o;return 1; }
int recomp_mem_write8(CPU *c,uint32_t a,uint8_t v) { (void)c;if(a>=0xA0000&&a<0xB0000){ega_write8(a-0xA0000,v);return 1;}return 0; }
int recomp_mem_read8(CPU *c,uint32_t a,uint8_t *v) { (void)c;if(a>=0xA0000&&a<0xB0000){*v=ega_read8(a-0xA0000);return 1;}return 0; }

static void frame(int save)
{
    CPU *c=&cpu_state;
    uint8_t mode=mem_read8(c,0x40,0x49)&127;
    width=(mode==0x0d||mode==0x13)?320:640;
    height=(mode==0x10||mode==0x0f)?350:(mode==3?400:200);
    static uint32_t pixels[640*400];
    if(mode==3){
        static const uint32_t pal[16]={0xff000000,0xffaa0000,0xff00aa00,0xffaaaa00,0xff0000aa,0xffaa00aa,0xff0055aa,0xffaaaaaa,0xff555555,0xffff5555,0xff55ff55,0xffffff55,0xff5555ff,0xffff55ff,0xff55ffff,0xffffffff};
        for(int y=0;y<400;y++)for(int x=0;x<640;x++){
            unsigned a=0xB8000+((y/16)*80+x/8)*2;
            uint8_t ch=c->mem[a],at=c->mem[a+1];
            pixels[y*640+x]=pal[(font8x8_cp437[ch][y%16/2]&(128>>(x%8)))?(at&15):(at>>4&7)];
        }
    } else if(mode==0x13){uint32_t pal[256];video_get_rgba_palette(&dos.video,pal);ega_render_vga(pixels,pal,width,height);}
    else ega_render_size(pixels,width,height);
    if(save){
        SDL_Surface *s=SDL_CreateRGBSurfaceWithFormatFrom(pixels,width,height,32,width*4,SDL_PIXELFORMAT_ABGR8888);
        if(SDL_SaveBMP(s,shot)) fprintf(stderr,"Screenshot: %s\n",SDL_GetError());
        SDL_FreeSurface(s);
    }
    if(renderer){
        static int tw,th;
        if(tw!=width||th!=height){if(texture)SDL_DestroyTexture(texture);texture=SDL_CreateTexture(renderer,SDL_PIXELFORMAT_ABGR8888,SDL_TEXTUREACCESS_STREAMING,width,height);tw=width;th=height;}
        SDL_UpdateTexture(texture,NULL,pixels,width*4);
        int w,h;SDL_GetRendererOutputSize(renderer,&w,&h);
        SDL_Rect dst={0,0,w,h};
        // Original DOS pixels are displayed at the intended 4:3 screen aspect.
        if(integer_scale){
            int sx=w/width,sy=h/height,k=sx<sy?sx:sy;if(k<1)k=1;
            dst.w=width*k;dst.h=height*k;dst.x=(w-dst.w)/2;dst.y=(h-dst.h)/2;
        }else if(w*3>h*4){dst.w=h*4/3;dst.x=(w-dst.w)/2;}else{dst.h=w*3/4;dst.y=(h-dst.h)/2;}
        SDL_SetRenderDrawColor(renderer,0,0,0,255);SDL_RenderClear(renderer);
        SDL_RenderCopy(renderer,texture,NULL,&dst);
        if(menu_open){
            char speed_label[48];snprintf(speed_label,sizeof speed_label,"Game speed: %.2gx",game_speed);
            const char *items[]={"Resume",speed_label,integer_scale?"Picture: integer pixels":"Picture: original 4:3",muted?"Sound: muted":"Sound: on",(SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?"Fullscreen: on":"Fullscreen: off","Quit"};
            menu_draw(renderer,w,h,items,6,menu_selected);
        }
        if(save){SDL_Surface *s=SDL_CreateRGBSurfaceWithFormat(0,w,h,32,SDL_PIXELFORMAT_ABGR8888);if(s){if(SDL_RenderReadPixels(renderer,NULL,SDL_PIXELFORMAT_ABGR8888,s->pixels,s->pitch)==0)SDL_SaveBMP(s,shot);SDL_FreeSurface(s);}}
        SDL_RenderPresent(renderer);
    }
}
static void capture_manual(void){
    _mkdir("work");_mkdir("work/screenshots");
    char stamp[40],path[128];time_t now=time(NULL);struct tm *local=localtime(&now);
    if(!local)return;
    strftime(stamp,sizeof stamp,"%Y%m%d-%H%M%S",local);
    snprintf(path,sizeof path,"work/screenshots/mickey-abc-%s-%03u.bmp",stamp,SDL_GetTicks()%1000);
    const char *saved=shot;shot=path;frame(1);shot=saved;
}
static uint8_t scan(SDL_Scancode s)
{
    static const uint8_t letters[]={0x1e,0x30,0x2e,0x20,0x12,0x21,0x22,0x23,0x17,0x24,0x25,0x26,0x32,0x31,0x18,0x19,0x10,0x13,0x1f,0x14,0x16,0x2f,0x11,0x2d,0x15,0x2c};
    if(s>=SDL_SCANCODE_A&&s<=SDL_SCANCODE_Z)return letters[s-SDL_SCANCODE_A];
    if(s>=SDL_SCANCODE_1&&s<=SDL_SCANCODE_0)return 2+s-SDL_SCANCODE_1;
    switch(s){case SDL_SCANCODE_RETURN:return 0x1c;case SDL_SCANCODE_ESCAPE:return 1;case SDL_SCANCODE_SPACE:return 0x39;case SDL_SCANCODE_UP:return 0x48;case SDL_SCANCODE_DOWN:return 0x50;case SDL_SCANCODE_LEFT:return 0x4b;case SDL_SCANCODE_RIGHT:return 0x4d;case SDL_SCANCODE_BACKSPACE:return 0xe;case SDL_SCANCODE_TAB:return 0xf;default:break;}
    if(s>=SDL_SCANCODE_F1&&s<=SDL_SCANCODE_F10)return 0x3b+s-SDL_SCANCODE_F1;
    return 0;
}
static void pump(void)
{
    Uint32 now=SDL_GetTicks();
    if(headless&&now>last_audio){
        static Sint16 scratch[4096];unsigned frames=(unsigned)((now-last_audio)*44.1);
        last_audio=now;
        while(frames){unsigned n=frames>4096?4096:frames;audio(NULL,(Uint8*)scratch,n*2);frames-=n;}
    }
    if(duration&&now-started>=duration){cpu_state.halted=1;return;}
    SDL_Event e;
    while(SDL_PollEvent(&e)){
        if(e.type==SDL_QUIT)cpu_state.halted=1;
        if(e.type==SDL_KEYDOWN){
            if(e.key.keysym.sym==SDLK_F10){menu_open=!menu_open;paused=menu_open;menu_selected=0;continue;}
            if(menu_open){
                switch(e.key.keysym.sym){case SDLK_ESCAPE:menu_open=paused=0;break;case SDLK_UP:menu_selected=(menu_selected+5)%6;break;case SDLK_DOWN:menu_selected=(menu_selected+1)%6;break;case SDLK_RETURN:menu_action(menu_selected);break;case SDLK_F12:capture_manual();break;default:break;}
                continue;
            }
            if(e.key.keysym.sym==SDLK_PAUSE){paused=!paused;continue;}
            if(e.key.keysym.sym==SDLK_m&&(e.key.keysym.mod&KMOD_CTRL)){muted=!muted;continue;}
            if(e.key.keysym.sym==SDLK_i&&(e.key.keysym.mod&KMOD_CTRL)){integer_scale=!integer_scale;continue;}
            if(e.key.keysym.sym==SDLK_TAB){game_speed=game_speed==1.0?2.0:1.0;continue;}
            if(e.key.keysym.sym==SDLK_F11){SDL_SetWindowFullscreen(window,(SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?0:SDL_WINDOW_FULLSCREEN_DESKTOP);continue;}
            if(e.key.keysym.sym==SDLK_F12){capture_manual();continue;}
            uint8_t ascii=0;SDL_Keycode k=e.key.keysym.sym;
            if(k>=32&&k<127)ascii=k;
            if(k==SDLK_RETURN)ascii=13;if(k==SDLK_ESCAPE)ascii=27;if(k==SDLK_BACKSPACE)ascii=8;
            keyboard_push(&dos.keyboard,scan(e.key.keysym.scancode),ascii);
        }
        if(menu_open&&e.type==SDL_MOUSEBUTTONDOWN&&e.button.button==SDL_BUTTON_LEFT){int w,h;SDL_GetWindowSize(window,&w,&h);int row=menu_hit(w,h,e.button.x,e.button.y,6);if(row>=0){menu_selected=row;menu_action(row);}}
        if(menu_open&&e.type==SDL_MOUSEMOTION){int w,h;SDL_GetWindowSize(window,&w,&h);int row=menu_hit(w,h,e.motion.x,e.motion.y,6);if(row>=0)menu_selected=row;}
    }
    if(*keys&&now>=next_key){
        char ch=*keys++;next_key=now+600;
        uint8_t sc=(ch>='a'&&ch<='z')?scan(SDL_SCANCODE_A+ch-'a'):(ch=='\r'?0x1c:(ch==27?1:0x39));
        if(ch!='~'){keyboard_push(&dos.keyboard,sc,ch);if(trace_input)fprintf(stderr,"Input: t=%u ascii=%u scan=%02X\n",now-started,(unsigned char)ch,sc);}
    }
    if(now-last_frame>=16){last_frame=now;frame(0);}
    if(capture_dir&&now>=next_capture){
        char path[1024];const char *saved=shot;
        if(snprintf(path,sizeof path,"%s/%08u.bmp",capture_dir,now-started)<(int)sizeof path){shot=path;frame(1);shot=saved;}
        next_capture=now+capture_ms;
    }
}
static void poll(void *ctx,void *d,const void *c){(void)ctx;(void)d;(void)c;pump();SDL_Delay(1);}
void native_delay(CPU *c){
    unsigned count=c->cx?c->cx:65536;
    Uint32 end=SDL_GetTicks()+(Uint32)((double)count*17./4772.727);
    c->cx=0;
    do{
        pump();
        uint32_t t=(uint32_t)((SDL_GetTicks()-started)*18.2065/1000.);
        mem_write16(c,0x40,0x6c,t);mem_write16(c,0x40,0x6e,t>>16);
        if(c->halted)break;
        if(SDL_GetTicks()<end)SDL_Delay(1);
    }while(SDL_GetTicks()<end);
}
void native_io_delay(CPU *c){
    unsigned count=c->cx?c->cx:65536;
    // FM status reads are specified bus delays, not game simulation steps.
    // Thirty-six native bridge reads cover the Yamaha write settling time.
    if(c->dx==0x388&&count>36)count=36;
    while(count--)c->al=port_in8(c,c->dx);
    c->cx=0;
}
void native_halt(CPU *c){(void)c;pump();SDL_Delay(1);}
void recomp_tick_now(void){pump();}
static void audio(void *ud,Uint8 *stream,int len){
    if(paused){memset(stream,0,len);if(audio_record){fwrite(stream,1,len,audio_record);audio_bytes+=len;}return;}
    (void)ud;static double phase;Sint16 *out=(Sint16*)stream;
    for(int i=0;i<len/2;i++){unsigned hz=muted?0:g_speaker_hz;out[i]=hz?(phase<.5?1600:-1600):0;phase+=hz/44100.;if(phase>=1)phase-=(unsigned)phase;}
    opl_mix(out,len/2,44100);sb_mix(out,len/2,44100);if(muted)memset(stream,0,len);
    if(audio_record){fwrite(stream,1,len,audio_record);audio_bytes+=len;}
}
static void miss(CPU *c){
    fprintf(stderr,"STATIC MISS %04X:%04X linear=%05X blocks=%llu\n",c->cs,c->ip,(unsigned)seg_off(c->cs,c->ip),blocks);
    FILE *f=fopen("work/misses.txt","a");if(f){fprintf(f,"%04X:%04X\n",c->cs,c->ip);fclose(f);}
    f=fopen("work/capture.bin","wb");if(f){fwrite(c->mem,1,MEM_SIZE,f);fclose(f);}
    status=2;c->halted=1;
}
static int verify_batch(void){
    // Developer-only binary protocol for comparing a compiled block against
    // original x86 execution. No opcode interpretation exists in this program.
    _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
    uint32_t count;if(fread(&count,4,1,stdin)!=1)return 1;
    CPU c={0};if(cpu_alloc_mem(&c))return 1;
    for(uint32_t n=0;n<count;n++){
        uint16_t r[14];if(fread(r,sizeof r,1,stdin)!=1||fread(c.mem,1,MEM_SIZE,stdin)!=MEM_SIZE)return 1;
        c.ax=r[0];c.bx=r[1];c.cx=r[2];c.dx=r[3];c.si=r[4];c.di=r[5];c.bp=r[6];c.sp=r[7];
        c.cs=r[8];c.ds=r[9];c.es=r[10];c.ss=r[11];c.ip=r[12];c.flags=r[13];c.dir=!!(c.flags&FLAG_DF);c.halted=0;status=0;
        uint32_t ok=native_step(&c)&&!status;
        uint16_t result[]={c.ax,c.bx,c.cx,c.dx,c.si,c.di,c.bp,c.sp,c.cs,c.ds,c.es,c.ss,c.ip,c.flags};
        fwrite(&ok,4,1,stdout);fwrite(result,sizeof result,1,stdout);fwrite(c.mem,1,MEM_SIZE,stdout);
    }
    cpu_free(&c);return 0;
}
int main(int argc,char **argv)
{
    if(argc==2&&!strcmp(argv[1],"--verify-batch"))return verify_batch();
    const char *data=DEFAULT_DATA;
    const char *audio_path=NULL;
    for(int i=1;i<argc;i++){
        if(!strcmp(argv[i],"--headless"))headless=1;
        else if(!strcmp(argv[i],"--hidden"))hidden=1;
        else if(!strcmp(argv[i],"--trace-input"))trace_input=1;
        else if(!strcmp(argv[i],"--capture-dir")&&i+1<argc)capture_dir=argv[++i];
        else if(!strcmp(argv[i],"--fullscreen"))start_fullscreen=1;
        else if(!strcmp(argv[i],"--menu"))menu_open=paused=1;
        else if(!strcmp(argv[i],"--window")&&i+1<argc){if(sscanf(argv[++i],"%dx%d",&window_w,&window_h)!=2||window_w<640||window_h<400)return 1;}
        else if(!strcmp(argv[i],"--mute"))muted=1;
        else if(!strcmp(argv[i],"--integer"))integer_scale=1;
        else if(!strcmp(argv[i],"--speed")&&i+1<argc){game_speed=atof(argv[++i]);if(game_speed<0.5||game_speed>4){fprintf(stderr,"Speed must be between 0.5 and 4\n");return 1;}}
        else if(!strcmp(argv[i],"--record-audio")&&i+1<argc)audio_path=argv[++i];
        else if(!strcmp(argv[i],"--profile"))profile_hits=calloc(MEM_SIZE,sizeof(*profile_hits));
        else if(!strcmp(argv[i],"--seconds")&&i+1<argc)duration=(Uint32)(atof(argv[++i])*1000);
        else if(!strcmp(argv[i],"--keys")&&i+1<argc)keys=argv[++i];
        else if(!strcmp(argv[i],"--screenshot")&&i+1<argc)shot=argv[++i];
        else if(!strcmp(argv[i],"--data")&&i+1<argc)data=argv[++i];
        else {fprintf(stderr,"Usage: MickeyABC [--data DIR] [--headless --seconds N] [--keys TEXT] [--screenshot FILE.bmp]\n");return 1;}
    }
    SDL_SetMainReady();
    if(SDL_Init(SDL_INIT_TIMER|SDL_INIT_EVENTS|(headless?0:SDL_INIT_VIDEO|SDL_INIT_AUDIO))){fprintf(stderr,"SDL: %s\n",SDL_GetError());return 1;}
    if(cpu_alloc_mem(&cpu_state))return 1;
    opl_init();
    sb_init(&cpu_state);
    if(audio_path){audio_record=fopen(audio_path,"wb");if(!audio_record){fprintf(stderr,"Cannot record audio: %s\n",audio_path);return 1;}uint8_t blank[44]={0};fwrite(blank,1,44,audio_record);}
    FILE *f=fopen("generated/image.bin","rb");
    if(!f||fread(cpu_state.mem,1,MEM_SIZE,f)!=MEM_SIZE){fprintf(stderr,"Missing generated/image.bin; run tools/lift_mickey.py\n");return 1;}fclose(f);
    dos_init(&dos,&cpu_state,data);dos.poll_events=poll;g_host_pump=pump;
    CPU *c=&cpu_state;c->cs=ENTRY_CS;c->ip=ENTRY_IP;c->ss=ENTRY_SS;c->sp=ENTRY_SP;c->ds=c->es=0x100;c->flags=FLAG_IF|2;
    // The original chains its timer ISR to the ROM BIOS handler. Provide
    // explicit BIOS service addresses rather than letting a null vector run.
    for(unsigned n=0;n<256;n++){
        dos.ivt[n]=0xf0000000u| (0x8000+n);
        mem_write16(c,0,n*4,0x8000+n);mem_write16(c,0,n*4+2,0xf000);
    }
    // DOS PSP and environment, separate from the relocated load module.
    mem_write16(c,0x100,0,0x20cd);mem_write16(c,0x100,2,0x9fff);mem_write16(c,0x100,0x2c,0x80);
    memcpy(c->mem+0x800,"PATH=C:\\;\0\0\1\0C:\\MICKEY.EXE\0",27);
    const char *command=DOS_COMMAND;size_t command_len=strlen(command);
    if(command_len>126)command_len=126;
    c->mem[0x1080]=(uint8_t)command_len;memcpy(c->mem+0x1081,command,command_len);c->mem[0x1081+command_len]=13;
    if(!headless){
        window=SDL_CreateWindow("Mickey's ABC's - A Day at the Fair | F10: settings",SDL_WINDOWPOS_CENTERED,SDL_WINDOWPOS_CENTERED,window_w,window_h,SDL_WINDOW_RESIZABLE|SDL_WINDOW_ALLOW_HIGHDPI|(hidden?SDL_WINDOW_HIDDEN:0)|(start_fullscreen?SDL_WINDOW_FULLSCREEN_DESKTOP:0));
        if(!window){fprintf(stderr,"SDL: %s\n",SDL_GetError());return 1;}
        SDL_SetWindowMinimumSize(window,640,400);
        renderer=SDL_CreateRenderer(window,-1,SDL_RENDERER_ACCELERATED);
        if(!renderer)renderer=SDL_CreateRenderer(window,-1,SDL_RENDERER_SOFTWARE);
        SDL_AudioSpec spec={0};spec.freq=44100;spec.format=AUDIO_S16SYS;spec.channels=1;spec.samples=512;spec.callback=audio;
        SDL_AudioDeviceID dev=SDL_OpenAudioDevice(NULL,0,&spec,NULL,0);if(dev)SDL_PauseAudioDevice(dev,0);
    }
    started=SDL_GetTicks();last_audio=started;next_key=started+1500;next_irq=started+55;bios_time=started+55;
    while(!c->halted){
        if(paused){pump();SDL_Delay(8);next_irq=SDL_GetTicks()+55;continue;}
        // The game's clock accessors are frequent busy-wait polls. Yield to
        // the OS here without skipping any game update or animation frame.
        int timer_poll=(EGA_BUILD&&c->cs==0x11ae&&(c->ip==0x110c||c->ip==0x1116))||
            (!EGA_BUILD&&(c->cs==0x1811&&(c->ip==0x093e||c->ip==0x0945||c->ip==0x1e8c)));
        if(timer_poll)SDL_Delay(1);
        g_last_enter=seg_off(c->cs,c->ip);
        if(profile_hits&&g_last_enter<MEM_SIZE)profile_hits[g_last_enter]++;
        if(EGA_BUILD&&c->cs==0x0854&&c->ip==0x077b){
            // Verified English EGA build: obsolete printed-manual check.
            // This far routine returns AX=0 on success (0854:0BE0).
            c->ax=0;c->ip=pop16(c);c->cs=pop16(c);
        }else if(c->cs==0xf000&&c->ip>=0x8000&&c->ip<0x8100){
            if(c->ip==0x8008||c->ip==0x800f)native_pic_eoi(0x20);
            c->ip=pop16(c);c->cs=pop16(c);c->flags=pop16(c);c->dir=!!(c->flags&FLAG_DF);
        }else if(!native_step(c)){miss(c);break;}blocks++;
        if((blocks&31)==0||timer_poll){
            if((blocks&1023)==0||timer_poll)pump();
            double now=SDL_GetTicks();
            if(now>=bios_time){uint32_t t=(uint32_t)((now-started)*18.2065/1000.);mem_write16(c,0x40,0x6c,t);mem_write16(c,0x40,0x6e,t>>16);bios_time=now+10;}
            if(now>=next_irq&&(c->flags&FLAG_IF)&&native_pic_can_deliver(0)){
                double hz=dos.timer.tick_rate_hz;next_irq=now+1000./(hz*game_speed);irq0_count++;
                uint32_t v=mem_read16(c,0,8*4)|((uint32_t)mem_read16(c,0,8*4+2)<<16);
                if(!v)v=dos.ivt[8]?dos.ivt[8]:dos.ivt[0x1c];
                if(v){native_pic_begin(0);push16(c,c->flags);push16(c,c->cs);push16(c,c->ip);c->flags&=~FLAG_IF;c->cs=v>>16;c->ip=v;}
            }
            if((c->flags&FLAG_IF)&&native_pic_can_deliver(7)&&sb_take_irq()){
                native_pic_begin(7);
                uint32_t v=mem_read16(c,0,0xf*4)|((uint32_t)mem_read16(c,0,0xf*4+2)<<16);
                push16(c,c->flags);push16(c,c->cs);push16(c,c->ip);c->flags&=~FLAG_IF;c->cs=v>>16;c->ip=v;
            }
        }
    }
    frame(1);
    f=fopen("work/end-memory.bin","wb");if(f){fwrite(c->mem,1,MEM_SIZE,f);fclose(f);}
    fprintf(stderr,"Stopped: status=%d blocks=%llu at %04X:%04X mode=%02X elapsed=%ums\n",status,blocks,c->cs,c->ip,mem_read8(c,0x40,0x49),SDL_GetTicks()-started);
    fprintf(stderr,"PIT: %.3f Hz, speed=%.2f, IRQ0=%llu, game_clock=%u\n",dos.timer.tick_rate_hz,game_speed,irq0_count,mem_read16(c,0x2580,0x1c20));
    SDL_Quit();
    if(audio_record){
        uint32_t h[]={0x46464952,audio_bytes+36,0x45564157,0x20746d66,16,0x00010001,44100,88200,0x00100002,0x61746164,audio_bytes};
        fseek(audio_record,0,SEEK_SET);fwrite(h,1,44,audio_record);fclose(audio_record);
    }
    if(profile_hits){f=fopen("work/profile.bin","wb");if(f){fwrite(profile_hits,sizeof(*profile_hits),MEM_SIZE,f);fclose(f);}free(profile_hits);}
    sb_report();cpu_free(c);return status;
}
