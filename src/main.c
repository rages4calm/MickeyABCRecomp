#include "host.h"
#include "entry.h"
#include "recomp/ega.h"
#include "recomp/platform/font8x8.h"
#include "opl.h"
#include "soundblaster.h"
#include "menu.h"
#include "pic.h"
#include "pit_clock.h"
#include "wide.h"
#include "host_wait.h"
#include "transition_clock.h"
#include <SDL.h>
#include <SDL_syswm.h>
#include <string.h>
#include <io.h>
#include <fcntl.h>
#include <direct.h>
#include <time.h>
#include <math.h>
#include <windows.h>

static CPU cpu_state;
static DosState dos;
static SDL_Window *window;
static SDL_Renderer *renderer;
static SDL_Texture *texture;
static Uint32 started,duration;
static int headless,status,width=320,height=200;
static _Atomic int muted,paused;
static _Atomic int music_volume=100;
static int integer_scale,menu_open,menu_selected,hidden;
static char last_letter;
static int repeat_requested;
static int start_fullscreen,widescreen;
static int fast_transitions=1;
static int window_w=1280,window_h=720;
static double game_speed=1.0;
static unsigned long long blocks;
unsigned long g_last_enter;
static const char *shot="work/latest.bmp", *keys="";
static Uint32 next_key;
static const char *capture_dir;
static Uint32 capture_ms=2000,next_capture;
static int trace_input,clock_trace,wide_trace;
static const char *activities="",*scenario_dir;
static unsigned activity_count,activity_done,wait_serial,last_activity_wait;
static char active_letter;
static FILE *scenario_log;
static char installed_prefix[4096];
static const char *screenshots_dir="work/screenshots";

// An extracted release can be double-clicked or run from another directory.
// Keep explicitly supplied paths relative to the caller's working directory.
static void find_game_resources(void){
    if(_access("generated/image.bin",4)==0)return;
    char *base=SDL_GetBasePath();
    if(!base)return;
    int n=snprintf(installed_prefix,sizeof installed_prefix,"%s../",base);
    SDL_free(base);
    if(n<0||n>=(int)sizeof installed_prefix)installed_prefix[0]=0;
}
static const char *game_resource(const char *relative,char *buffer,size_t size){
    int n=snprintf(buffer,size,"%s%s",installed_prefix,relative);
    return n>=0&&(size_t)n<size?buffer:NULL;
}
static double bios_time,next_frame;
static PitClock pit_clock;
static Uint64 performance_origin,performance_hz;
static double host_now(void){return started+(SDL_GetPerformanceCounter()-performance_origin)*1000.0/performance_hz;}
static unsigned long long irq0_count,frame_count,wide_calls,yield_count;
static double frame_ms,wide_ms,yield_ms;
static unsigned long long expanded_frames,wide_fallback_frames;
static int expanded_seen;
static unsigned long long transition_waits,transition_original_ticks,transition_applied_ticks;
static int transition_scrolling;
unsigned native_uptime(void){return SDL_GetTicks()-started;}
static uint32_t poll_caller[3],poll_tick[3];
static unsigned poll_streak[3];
static void clock_yield(CPU *c){
    int should_yield=EGA_BUILD;
    if(!EGA_BUILD){
        unsigned index=c->ip==0x093e?0:(c->ip==0x0945?1:2);
        uint16_t offset=index==2?0x1c24:0x1c20;
        uint32_t tick=mem_read32(c,0x2580,offset);
        uint32_t caller=mem_read16(c,c->ss,c->sp)|((uint32_t)mem_read16(c,c->ss,(uint16_t)(c->sp+2))<<16);
        if(clock_trace){
            static unsigned last;unsigned now=native_uptime();if(now-last>=1000){last=now;
                fprintf(stderr,"CLOCK t=%u get=%04X tick=%u game=%u bios=%u divisor=%u freeze=%u callback=%u vector=%04X:%04X hz=%.3f irq=%llu mask=%02X can0=%d\n",now,c->ip,tick,mem_read32(c,0x2580,0x1c20),mem_read32(c,0x2580,0x1c24),mem_read16(c,0x2580,0x1c2c),mem_read8(c,0x2580,0x1c35),mem_read8(c,0x2580,0x1c34),mem_read16(c,0,0x22),mem_read16(c,0,0x20),dos.timer.tick_rate_hz,irq0_count,native_pic_mask(),native_pic_can_deliver(0));}
        }
        // The guest uses the same accessor both for ordinary timestamps and
        // tight wait loops. Its callback-in-progress guard identifies ISR work.
        if(caller==poll_caller[index]&&tick==poll_tick[index]&&!mem_read8(c,0x2580,0x1c34))should_yield=++poll_streak[index]>=3;
        else poll_streak[index]=0;
        poll_caller[index]=caller;poll_tick[index]=tick;
    }
    if(should_yield){yield_count++;Uint64 t=SDL_GetPerformanceCounter();host_wait_ms(1);yield_ms+=(SDL_GetPerformanceCounter()-t)*1000.0/performance_hz;}
}
static void mix_audio(Sint16 *out,unsigned frames);
static SDL_AudioDeviceID audio_device;
static unsigned long long audio_frames,audio_queue_resets;
static FILE *audio_record;
static uint32_t audio_bytes;
static uint32_t *profile_hits;
static const char *asset_dump;
static int blit_trace;
static char asset_name[64];
static unsigned asset_serial;
void native_asset_begin(CPU *c){
    uint16_t name=mem_read16(c,c->ss,(uint16_t)(c->sp+4));unsigned n=0;
    for(;n<sizeof asset_name-1;n++){unsigned ch=mem_read8(c,c->ds,(uint16_t)(name+n));if(!ch)break;asset_name[n]=(ch>='a'&&ch<='z')?(char)(ch-'a'+'A'):((ch>='A'&&ch<='Z')||(ch>='0'&&ch<='9')||ch=='-'||ch=='_'||ch=='.'?(char)ch:'_');}
    asset_name[n]=0;
}
void native_asset_end(CPU *c){
    uint32_t address=seg_off(c->dx,c->ax);if(!address||address+4>=MEM_SIZE)return;
    uint32_t size=mem_read32(c,c->dx,c->ax);if(size<6||size>MEM_SIZE-address)return;
    wide_asset(c,asset_name,address,size);
    if(!wide_scene_active()){
        last_letter=0;
        repeat_requested=0;
    }
    if(asset_dump){
        fprintf(stderr,"ASSET %s pointer=%04X:%04X linear=%05X\n",asset_name,c->dx,c->ax,address);
        char path[1024];snprintf(path,sizeof path,"%s/%03u-%s.bin",asset_dump,asset_serial++,asset_name);
        FILE *f=fopen(path,"wb");if(f){fwrite(c->mem+address,1,size,f);fclose(f);}
    }
}
static void trace_blit(CPU *c){
    static unsigned lines;static uint32_t previous;static int oldx,oldy;
    if(lines>=2000)return;
    uint16_t off=mem_read16(c,c->ss,(uint16_t)(c->sp+4)),seg=mem_read16(c,c->ss,(uint16_t)(c->sp+6));
    uint32_t a=seg_off(seg,off);if(a+16>=MEM_SIZE)return;
    unsigned stride=mem_read16(c,seg,off),h=mem_read16(c,seg,(uint16_t)(off+2));if(stride<64||stride>320||h<150||h>400)return;
    int x=(int16_t)mem_read16(c,c->ss,(uint16_t)(c->sp+8)),y=(int16_t)mem_read16(c,c->ss,(uint16_t)(c->sp+10));
    if(c->ip==0x0568||c->ip==0x07ea){x=(int16_t)mem_read16(c,seg,(uint16_t)(off+8));y=(int16_t)mem_read16(c,seg,(uint16_t)(off+10));}
    else if(c->ip==0x0528||c->ip==0x07aa){x-=(int16_t)mem_read16(c,seg,(uint16_t)(off+4));y-=(int16_t)mem_read16(c,seg,(uint16_t)(off+6));}
    if(previous==a&&oldx==x&&oldy==y)return;previous=a;oldx=x;oldy=y;lines++;
    fprintf(stderr,"BLIT t=%u ip=%04X src=%05X w=%u h=%u x=%d y=%d dst=%04X stride=%u clip=%d,%d,%d,%d camera=%d\n",native_uptime(),c->ip,a,stride*4,h,x,y,mem_read16(c,c->ss,0x3b72),mem_read16(c,c->ss,0x3b84),(int16_t)mem_read16(c,c->ss,0x3b8a),(int16_t)mem_read16(c,c->ss,0x3b80),(int16_t)mem_read16(c,c->ss,0x3b8c),(int16_t)mem_read16(c,c->ss,0x3b82),(int16_t)mem_read16(c,0x2580,0x521a));
}
void native_bitmap_observe(CPU *c){{Uint64 t=SDL_GetPerformanceCounter();wide_observe(c);if(performance_hz)wide_ms+=(SDL_GetPerformanceCounter()-t)*1000.0/performance_hz;wide_calls++;}if(blit_trace)trace_blit(c);}
void native_transition_wait(CPU *c){
    // CX is the frame-wait threshold just loaded at 026A:289C. Only its
    // comparison operand changes; guest timestamps and clocks remain original.
    if(!transition_scrolling)return;
    uint32_t ticks=c->cx,delay=transition_delay_ticks(ticks,fast_transitions);
    c->cx=(uint16_t)delay;
    transition_waits++;transition_original_ticks+=ticks;transition_applied_ticks+=delay;
}
void native_transition_frame(CPU *c){
    transition_scrolling=transition_frame((int16_t)mem_read16(c,0x2580,0x521a),
        (int16_t)mem_read16(c,0x2580,0x528e),wide_scene_active());
}
enum { MENU_RESUME,MENU_SPEED,MENU_SCROLL,MENU_PICTURE,MENU_MUSIC,MENU_SOUND,
       MENU_FULLSCREEN,MENU_QUIT,MENU_COUNT };

static void change_music(int direction){
    int level=music_volume;
    if(direction<0)level=level>=25?level-25:0;
    else if(direction>0)level=level<=75?level+25:100;
    else level=level?level-25:100;
    music_volume=level;
}

static void menu_action(int row){
    switch(row){
        case MENU_RESUME:menu_open=paused=0;break;
        case MENU_SPEED:game_speed=game_speed==1.0?2.0:1.0;break;
        case MENU_SCROLL:fast_transitions=!fast_transitions;break;
        case MENU_PICTURE:if(widescreen){widescreen=0;integer_scale=1;}else if(integer_scale)integer_scale=0;else widescreen=1;break;
        case MENU_MUSIC:change_music(0);break;
        case MENU_SOUND:muted=!muted;break;
        case MENU_FULLSCREEN:if(window)SDL_SetWindowFullscreen(window,(SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?0:SDL_WINDOW_FULLSCREEN_DESKTOP);break;
        case MENU_QUIT:cpu_state.halted=1;break;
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
    Uint64 measured=SDL_GetPerformanceCounter();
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
    } else if(mode==0x13){uint32_t pal[256];static uint32_t classic[320*200];video_get_rgba_palette(&dos.video,pal);ega_render_vga(classic,pal,320,200);
        if(widescreen&&wide_compose(ega_display_start(),classic,pal,pixels)){width=wide_width();height=wide_height();expanded_frames++;expanded_seen=1;}
        else {if(widescreen&&expanded_seen&&wide_scene_active())wide_fallback_frames++;if(!wide_scene_active())expanded_seen=0;memcpy(pixels,classic,sizeof classic);if(widescreen&&wide_trace){static unsigned last;unsigned t=native_uptime();if(t-last>500){last=t;fprintf(stderr,"WIDE FALLBACK t=%u state=%u page=%u camera=%d\n",t,mem_read16(c,0x2580,0x60),ega_display_start(),(int16_t)mem_read16(c,0x2580,0x521a));}}}
    }
    else ega_render_size(pixels,width,height);
    if(save){
        SDL_Surface *s=SDL_CreateRGBSurfaceWithFormatFrom(pixels,width,height,32,width*4,SDL_PIXELFORMAT_ABGR8888);
        if(SDL_SaveBMP(s,shot)) fprintf(stderr,"Screenshot: %s\n",SDL_GetError());
        SDL_FreeSurface(s);
    }
    if(renderer){
        static int tw,th;
        if(tw!=width||th!=height){
            if(texture)SDL_DestroyTexture(texture);
            texture=SDL_CreateTexture(renderer,SDL_PIXELFORMAT_ABGR8888,SDL_TEXTUREACCESS_STREAMING,width,height);
            if(!texture){fprintf(stderr,"SDL texture: %s\n",SDL_GetError());status=7;c->halted=1;return;}
            SDL_SetTextureScaleMode(texture,SDL_ScaleModeNearest);tw=width;th=height;
        }
        SDL_UpdateTexture(texture,NULL,pixels,width*4);
        int w,h;SDL_GetRendererOutputSize(renderer,&w,&h);
        SDL_Rect dst={0,0,w,h};
        // Original DOS pixels are displayed at the intended 4:3 screen aspect.
        if(integer_scale){
            int sx=w/width,sy=h/height,k=sx<sy?sx:sy;if(k<1)k=1;
            dst.w=width*k;dst.h=height*k;dst.x=(w-dst.w)/2;dst.y=(h-dst.h)/2;
        }else{int wide=width==WIDE_WIDTH||width==WIDE_INDOOR_WIDTH;int an=wide?16:4,ad=wide?9:3;
            if(w*ad>h*an){dst.w=h*an/ad;dst.x=(w-dst.w)/2;}else{dst.h=w*ad/an;dst.y=(h-dst.h)/2;}}
        SDL_SetRenderDrawColor(renderer,0,0,0,255);SDL_RenderClear(renderer);
        SDL_RenderCopy(renderer,texture,NULL,&dst);
        if(menu_open){
            char speed_label[48];snprintf(speed_label,sizeof speed_label,"Game speed: %.2gx",game_speed);
            char music_label[40];
            snprintf(music_label,sizeof music_label,"Music volume: %d%%",music_volume);
            const char *items[MENU_COUNT]={"Resume",speed_label,
                fast_transitions?"Scrolling: faster":"Scrolling: original",
                widescreen?"Picture: expanded 16:9":(integer_scale?"Picture: integer pixels":"Picture: original 4:3"),
                music_label,muted?"Sound: muted":"Sound: on",
                (SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?"Fullscreen: on":"Fullscreen: off","Quit"};
            menu_draw(renderer,w,h,items,MENU_COUNT,menu_selected,last_letter);
        }
        if(save){SDL_Surface *s=SDL_CreateRGBSurfaceWithFormat(0,w,h,32,SDL_PIXELFORMAT_ABGR8888);if(s){if(SDL_RenderReadPixels(renderer,NULL,SDL_PIXELFORMAT_ABGR8888,s->pixels,s->pitch)==0)SDL_SaveBMP(s,shot);SDL_FreeSurface(s);}}
        SDL_RenderPresent(renderer);
    }
    frame_count++;if(performance_hz)frame_ms+=(SDL_GetPerformanceCounter()-measured)*1000.0/performance_hz;
}
static uint8_t scan(SDL_Scancode s);
static void activity_event(const char *event,char letter){
    CPU *c=&cpu_state;
    fprintf(stderr,"ACTIVITY %s %c t=%u wait=%u scene=%u world=%u\n",event,letter,native_uptime(),wait_serial,mem_read16(c,0x2580,0x60),mem_read16(c,0x2580,0x4c));
    if(scenario_log){
        fprintf(scenario_log,"{\"event\":\"%s\",\"letter\":\"%c\",\"time_ms\":%u,\"wait_id\":%u,\"scene\":%u,\"world\":%u,\"mode\":%u}\n",event,letter,native_uptime(),wait_serial,mem_read16(c,0x2580,0x60),mem_read16(c,0x2580,0x4c),mem_read16(c,0x2580,0x53ba));fflush(scenario_log);
    }
    if(scenario_dir){
        char path[1024];snprintf(path,sizeof path,"%s/%02u-%s-%c.bmp",scenario_dir,activity_count,event,letter);
        const char *saved=shot;shot=path;frame(1);shot=saved;
    }
}
void native_key_consumed(uint16_t key){
    if(activity_count>activity_done&&(key&255)==(unsigned char)active_letter)activity_event("ack",active_letter);
}
// Return value of the original alphabet input routine. Title and case
// selection keys never pass this point.
void native_activity_key(uint16_t key){
    if(key>='A'&&key<='Z')key+='a'-'A';
    if(key<'a'||key>'z')return;
    last_letter=(char)key;
    if(trace_input)fprintf(stderr,"Alphabet accepted: %c\n",last_letter);
}

void native_word_observe(CPU *c){
    if(!trace_input)return;
    // The original word-card routine takes a near pointer as its first argument.
    uint16_t offset=mem_read16(c,c->ss,(uint16_t)(c->sp+4));
    char word[32];
    unsigned n=0;
    for(;n+1<sizeof word;n++){
        unsigned ch=mem_read8(c,c->ds,(uint16_t)(offset+n));
        if(!ch)break;
        if((ch<'A'||ch>'Z')&&ch!=' '&&ch!='-')return;
        word[n]=(char)ch;
    }
    if(!n)return;
    word[n]=0;
    fprintf(stderr,"WORD t=%u input=%u cycle=%u area=%u x=%d camera=%d text=%s\n",
        native_uptime(),activity_count,mem_read16(c,c->ds,0x7160),mem_read16(c,c->ds,0x7744),
        (int16_t)mem_read16(c,c->ds,0x50d2),(int16_t)mem_read16(c,c->ds,0x521a),word);
}

void native_activity_observe(CPU *c){
    if(c->ip==0x2c8a&&repeat_requested){
        if(last_letter&&!keyboard_available(&dos.keyboard)){
            keyboard_push(&dos.keyboard,scan(SDL_SCANCODE_A+last_letter-'a'),last_letter);
        }
        repeat_requested=0;
    }
    if(!*activities&&!activity_count&&!trace_input)return;
    if(c->cs==0x026a&&c->ip==0x2bfa)wait_serial++;
    // Verified VGA alphabet input loop, immediately before it calls the
    // original BIOS keyboard wrapper. Never inject into its flushing paths.
    if(c->cs!=0x026a||c->ip!=0x2c8a||wait_serial<=last_activity_wait)return;
    if(trace_input)fprintf(stderr,"Alphabet ready: %u\n",wait_serial);
    last_activity_wait=wait_serial;
    if(!*activities&&!activity_count)return;
    if(activity_done<activity_count){activity_done=activity_count;activity_event("complete",active_letter);}
    if(!*activities){fprintf(stderr,"SCENARIO COMPLETE activities=%u\n",activity_done);c->halted=1;return;}
    active_letter=*activities++;activity_count++;
    keyboard_push(&dos.keyboard,scan(SDL_SCANCODE_A+active_letter-'a'),active_letter);
    activity_event("inject",active_letter);
}
static void capture_manual(void){
    if(!strcmp(screenshots_dir,"work/screenshots"))_mkdir("work");
    _mkdir(screenshots_dir);
    char stamp[40],path[4096];time_t now=time(NULL);struct tm *local=localtime(&now);
    if(!local)return;
    strftime(stamp,sizeof stamp,"%Y%m%d-%H%M%S",local);
    int n=snprintf(path,sizeof path,"%s/mickey-abc-%s-%03u.bmp",screenshots_dir,stamp,SDL_GetTicks()%1000);
    if(n<0||n>=(int)sizeof path)return;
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
    // The original DMA driver refills single-cycle buffers from its guest IRQ.
    // Advance it on the guest thread, independent of host device buffer size.
    static Uint32 previous_audio_ms;
    static unsigned fractional_audio,device_started;
    static int previously_silent;
    Uint32 elapsed_audio=now-started;
    if(elapsed_audio!=previous_audio_ms){
        Uint32 delta=elapsed_audio-previous_audio_ms;
        previous_audio_ms=elapsed_audio;
        // After suspend, stale guest audio cannot describe the sleeping interval.
        if(delta>1000)delta=100;
        unsigned scaled=delta*44100u+fractional_audio;
        unsigned frames=scaled/1000;
        fractional_audio=scaled%1000;
        int silent=paused||muted;
        if(audio_device&&(silent!=previously_silent||SDL_GetQueuedAudioSize(audio_device)>44100u/4*2)){
            SDL_PauseAudioDevice(audio_device,1);
            SDL_ClearQueuedAudio(audio_device);
            device_started=0;
            if(silent==previously_silent)audio_queue_resets++;
        }
        previously_silent=silent;
        while(frames){
            Sint16 scratch[1024];
            unsigned count=frames>1024?1024:frames;
            mix_audio(scratch,count);
            if(audio_device&&!silent&&SDL_QueueAudio(audio_device,scratch,count*sizeof(*scratch))<0){
                fprintf(stderr,"Audio output: %s\n",SDL_GetError());
                SDL_CloseAudioDevice(audio_device);audio_device=0;
            }
            audio_frames+=count;
            frames-=count;
        }
        // Prime two host periods before pressing Play or resuming after silence.
        if(audio_device&&!silent&&!device_started&&SDL_GetQueuedAudioSize(audio_device)>=2*512*sizeof(Sint16)){
            SDL_PauseAudioDevice(audio_device,0);
            device_started=1;
        }
    }
    if(duration&&now-started>=duration){cpu_state.halted=1;return;}
    SDL_Event e;
    while(SDL_PollEvent(&e)){
        if(e.type==SDL_QUIT)cpu_state.halted=1;
        if(e.type==SDL_KEYDOWN){
            if(e.key.repeat && !(menu_open&&(e.key.keysym.sym==SDLK_UP||e.key.keysym.sym==SDLK_DOWN)))continue;
            if(e.key.keysym.sym==SDLK_F10){menu_open=!menu_open;paused=menu_open;menu_selected=0;continue;}
            if(e.key.keysym.sym==SDLK_F2){
                if(last_letter&&wide_scene_active()&&(!paused||menu_open)){
                    repeat_requested=1;
                    if(menu_open)menu_open=paused=0;
                }
                continue;
            }
            if(menu_open){
                switch(e.key.keysym.sym){
                    case SDLK_ESCAPE:menu_open=paused=0;break;
                    case SDLK_UP:menu_selected=(menu_selected+MENU_COUNT-1)%MENU_COUNT;break;
                    case SDLK_DOWN:menu_selected=(menu_selected+1)%MENU_COUNT;break;
                    case SDLK_LEFT:case SDLK_RIGHT:
                        if(menu_selected==MENU_MUSIC)change_music(e.key.keysym.sym==SDLK_LEFT?-1:1);
                        break;
                    case SDLK_RETURN:menu_action(menu_selected);break;
                    case SDLK_F12:capture_manual();break;
                    default:break;
                }
                continue;
            }
            if(e.key.keysym.sym==SDLK_PAUSE){paused=!paused;continue;}
            if(e.key.keysym.sym==SDLK_m&&(e.key.keysym.mod&KMOD_CTRL)){muted=!muted;continue;}
            if(e.key.keysym.sym==SDLK_t&&(e.key.keysym.mod&KMOD_CTRL)){fast_transitions=!fast_transitions;continue;}
            if(e.key.keysym.sym==SDLK_i&&(e.key.keysym.mod&KMOD_CTRL)){integer_scale=!integer_scale;continue;}
            if(e.key.keysym.sym==SDLK_TAB){game_speed=game_speed==1.0?2.0:1.0;continue;}
            if(e.key.keysym.sym==SDLK_F11){SDL_SetWindowFullscreen(window,(SDL_GetWindowFlags(window)&SDL_WINDOW_FULLSCREEN_DESKTOP)?0:SDL_WINDOW_FULLSCREEN_DESKTOP);continue;}
            if(e.key.keysym.sym==SDLK_F12){capture_manual();continue;}
            uint8_t ascii=0;SDL_Keycode k=e.key.keysym.sym;
            if(paused)continue;
            if(k>=SDLK_a&&k<=SDLK_z)repeat_requested=0;
            if(k>=32&&k<127)ascii=k;
            if(k==SDLK_RETURN)ascii=13;if(k==SDLK_ESCAPE)ascii=27;if(k==SDLK_BACKSPACE)ascii=8;
            keyboard_push(&dos.keyboard,scan(e.key.keysym.scancode),ascii);
        }
        if(menu_open&&e.type==SDL_MOUSEBUTTONDOWN&&e.button.button==SDL_BUTTON_LEFT){int w,h;SDL_GetWindowSize(window,&w,&h);int row=menu_hit(w,h,e.button.x,e.button.y,MENU_COUNT);if(row>=0){menu_selected=row;menu_action(row);}}
        if(menu_open&&e.type==SDL_MOUSEMOTION){int w,h;SDL_GetWindowSize(window,&w,&h);int row=menu_hit(w,h,e.motion.x,e.motion.y,MENU_COUNT);if(row>=0)menu_selected=row;}
    }
    if(*keys&&now>=next_key){
        char ch=*keys++;next_key=now+600;
        uint8_t sc=(ch>='a'&&ch<='z')?scan(SDL_SCANCODE_A+ch-'a'):(ch=='\r'?0x1c:(ch==27?1:0x39));
        if(ch!='~'){keyboard_push(&dos.keyboard,sc,ch);if(trace_input)fprintf(stderr,"Input: t=%u ascii=%u scan=%02X\n",now-started,(unsigned char)ch,sc);}
    }
    double present_now=host_now();
    if(present_now>=next_frame){next_frame+=(floor((present_now-next_frame)/(1000.0/60))+1)*(1000.0/60);frame(0);}
    if(capture_dir&&now>=next_capture){
        char path[1024];const char *saved=shot;
        if(snprintf(path,sizeof path,"%s/%08u.bmp",capture_dir,now-started)<(int)sizeof path){shot=path;frame(1);shot=saved;}
        next_capture=now+capture_ms;
    }
}
static void poll(void *ctx,void *d,const void *c){(void)ctx;(void)d;(void)c;pump();host_wait_ms(1);}
void native_delay(CPU *c){
    unsigned count=c->cx?c->cx:65536;
    Uint32 end=SDL_GetTicks()+(Uint32)((double)count*17./4772.727);
    c->cx=0;
    do{
        pump();
        uint32_t t=(uint32_t)((SDL_GetTicks()-started)*18.2065/1000.);
        mem_write16(c,0x40,0x6c,t);mem_write16(c,0x40,0x6e,t>>16);
        if(c->halted)break;
        if(SDL_GetTicks()<end)host_wait_ms(1);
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
void native_halt(CPU *c){(void)c;pump();host_wait_ms(1);}
void recomp_tick_now(void){pump();}
static void mix_audio(Sint16 *out,unsigned frames){
    static double phase;
    size_t size=frames*sizeof(*out);
    if(!paused){
        for(unsigned i=0;i<frames;i++){unsigned hz=g_speaker_hz;out[i]=hz?(phase<.5?1600:-1600):0;phase+=hz/44100.;if(phase>=1)phase-=(unsigned)phase;}
        opl_mix(out,frames,44100,music_volume);
        sb_mix(out,frames,44100);
    }
    if(paused||muted)memset(out,0,size);
    if(audio_record){fwrite(out,1,size,audio_record);audio_bytes+=(uint32_t)size;}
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
    const char *data=NULL;
    const char *audio_path=NULL;
    for(int i=1;i<argc;i++){
        if(!strcmp(argv[i],"--no-launcher"))continue;
        else if(!strcmp(argv[i],"--help")||!strcmp(argv[i],"-h")){
            puts("Mickey's ABC's native game\n"
                 "  --widescreen | --original      Expanded or original picture\n"
                 "  --fullscreen | --windowed      Fullscreen or windowed play\n"
                 "  --window WIDTHxHEIGHT          Window dimensions (minimum 640x400)\n"
                 "  --slow-transitions | --fast-transitions\n"
                 "  --speed 0.5..4                 Game and music timing (default 1)\n"
                 "  --music-volume 0|25|50|75|100  FM level independent of voices\n"
                 "  --mute | --sound               All sound off or on\n"
                 "  --integer | --fractional       Square integer pixels or fitted aspect\n"
                 "  --data DIRECTORY               Override the imported original data path\n"
                 "  F2 repeats a letter. F10 opens settings. F12 takes a screenshot.");
            return 0;
        }
        else if(!strcmp(argv[i],"--headless"))headless=1;
        else if(!strcmp(argv[i],"--hidden"))hidden=1;
        else if(!strcmp(argv[i],"--trace-input"))trace_input=1;
        else if(!strcmp(argv[i],"--activities")&&i+1<argc){activities=argv[++i];for(const char *p=activities;*p;p++)if(*p<'a'||*p>'z')return 1;}
        else if(!strcmp(argv[i],"--scenario-dir")&&i+1<argc)scenario_dir=argv[++i];
        else if(!strcmp(argv[i],"--capture-dir")&&i+1<argc)capture_dir=argv[++i];
        else if(!strcmp(argv[i],"--capture-ms")&&i+1<argc){
            char *end=NULL;
            long interval=strtol(argv[++i],&end,10);
            if(*end||interval<50||interval>60000){fprintf(stderr,"Capture interval must be 50 to 60000 ms\n");return 1;}
            capture_ms=(Uint32)interval;
        }
        else if(!strcmp(argv[i],"--fullscreen"))start_fullscreen=1;
        else if(!strcmp(argv[i],"--windowed"))start_fullscreen=0;
        else if(!strcmp(argv[i],"--widescreen"))widescreen=1;
        else if(!strcmp(argv[i],"--original"))widescreen=0;
        else if(!strcmp(argv[i],"--slow-transitions"))fast_transitions=0;
        else if(!strcmp(argv[i],"--fast-transitions"))fast_transitions=1;
        else if(!strcmp(argv[i],"--menu"))menu_open=paused=1;
        else if(!strcmp(argv[i],"--window")&&i+1<argc){if(sscanf(argv[++i],"%dx%d",&window_w,&window_h)!=2||window_w<640||window_h<400)return 1;}
        else if(!strcmp(argv[i],"--mute"))muted=1;
        else if(!strcmp(argv[i],"--sound"))muted=0;
        else if(!strcmp(argv[i],"--music-volume")&&i+1<argc){
            char *end;
            const char *value=argv[++i];
            long level=strtol(value,&end,10);
            if(end==value||*end||level<0||level>100||level%25){
                fprintf(stderr,"Music volume must be 0, 25, 50, 75 or 100\n");return 1;
            }
            music_volume=(int)level;
        }
        else if(!strcmp(argv[i],"--integer"))integer_scale=1;
        else if(!strcmp(argv[i],"--fractional"))integer_scale=0;
        else if(!strcmp(argv[i],"--speed")&&i+1<argc){game_speed=atof(argv[++i]);if(game_speed<0.5||game_speed>4){fprintf(stderr,"Speed must be between 0.5 and 4\n");return 1;}}
        else if(!strcmp(argv[i],"--record-audio")&&i+1<argc)audio_path=argv[++i];
        else if(!strcmp(argv[i],"--profile"))profile_hits=calloc(MEM_SIZE,sizeof(*profile_hits));
        else if(!strcmp(argv[i],"--seconds")&&i+1<argc)duration=(Uint32)(atof(argv[++i])*1000);
        else if(!strcmp(argv[i],"--keys")&&i+1<argc)keys=argv[++i];
        else if(!strcmp(argv[i],"--screenshot")&&i+1<argc)shot=argv[++i];
        else if(!strcmp(argv[i],"--data")&&i+1<argc)data=argv[++i];
        else {fprintf(stderr,"Usage: MickeyABC [--data DIR] [--headless --seconds N] [--keys TEXT] [--screenshot FILE.bmp]\n");return 1;}
    }
    asset_dump=getenv("MICKEY_ASSET_DUMP");blit_trace=getenv("MICKEY_BLIT_TRACE")!=NULL;
    clock_trace=getenv("MICKEY_CLOCKTRACE")!=NULL;wide_trace=getenv("MICKEY_WIDE_TRACE")!=NULL;
    if(*activities&&!*keys)keys=" u";
    if(scenario_dir){char path[1024];snprintf(path,sizeof path,"%s/events.jsonl",scenario_dir);scenario_log=fopen(path,"w");if(!scenario_log){fprintf(stderr,"Cannot create scenario log\n");return 1;}}
    SDL_SetMainReady();
    if(SDL_Init(SDL_INIT_TIMER|SDL_INIT_EVENTS|(headless?0:SDL_INIT_VIDEO|SDL_INIT_AUDIO))){fprintf(stderr,"SDL: %s\n",SDL_GetError());return 1;}
    find_game_resources();
    char data_path[4096],image_path[4096];
    if(!data)data=game_resource(DEFAULT_DATA,data_path,sizeof data_path);
    if(!data||!game_resource("generated/image.bin",image_path,sizeof image_path))return 1;
    const char *configured_shots=getenv("MICKEY_SCREENSHOTS");
    if(configured_shots&&*configured_shots)screenshots_dir=configured_shots;
    host_wait_init();
    if(cpu_alloc_mem(&cpu_state))return 1;
    opl_init();
    sb_init(&cpu_state);
    if(audio_path){audio_record=fopen(audio_path,"wb");if(!audio_record){fprintf(stderr,"Cannot record audio: %s\n",audio_path);return 1;}uint8_t blank[44]={0};fwrite(blank,1,44,audio_record);}
    FILE *f=fopen(image_path,"rb");
    if(!f||fread(cpu_state.mem,1,MEM_SIZE,f)!=MEM_SIZE){fprintf(stderr,"Missing generated/image.bin; run tools/lift_mickey.py\n");return 1;}fclose(f);
    char atlas_path[4096];
    if(!EGA_BUILD&&!wide_load_room_art(game_resource("generated/indoor-rooms.bin",atlas_path,sizeof atlas_path))){
        fprintf(stderr,"Missing or invalid indoor artwork; rerun Setup\n");return 1;
    }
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
        SDL_SysWMinfo wm;
        SDL_VERSION(&wm.version);
        if(SDL_GetWindowWMInfo(window,&wm)){
            HICON icon=LoadIcon(GetModuleHandle(NULL),MAKEINTRESOURCE(1));
            if(icon){
                SendMessage(wm.info.win.window,WM_SETICON,ICON_BIG,(LPARAM)icon);
                SendMessage(wm.info.win.window,WM_SETICON,ICON_SMALL,(LPARAM)icon);
            }
        }
        SDL_SetWindowMinimumSize(window,640,400);
        renderer=SDL_CreateRenderer(window,-1,SDL_RENDERER_ACCELERATED);
        if(!renderer)renderer=SDL_CreateRenderer(window,-1,SDL_RENDERER_SOFTWARE);
        SDL_AudioSpec spec={0};spec.freq=44100;spec.format=AUDIO_S16SYS;spec.channels=1;spec.samples=512;
        audio_device=SDL_OpenAudioDevice(NULL,0,&spec,NULL,0);
        if(!audio_device)fprintf(stderr,"Audio device unavailable: %s\n",SDL_GetError());
    }
    started=SDL_GetTicks();performance_origin=SDL_GetPerformanceCounter();performance_hz=SDL_GetPerformanceFrequency();
    next_key=started+1500;next_frame=started;bios_time=started+55;pit_clock_reset(&pit_clock,started,dos.timer.tick_rate_hz*game_speed);
    while(!c->halted){
        if(paused){pump();SDL_Delay(8);pit_clock_reset(&pit_clock,host_now(),dos.timer.tick_rate_hz*game_speed);continue;}
        // The game's clock accessors are frequent busy-wait polls. Yield to
        // the OS here without skipping any game update or animation frame.
        int timer_poll=(EGA_BUILD&&c->cs==0x11ae&&(c->ip==0x110c||c->ip==0x1116))||
            (!EGA_BUILD&&(c->cs==0x1811&&(c->ip==0x093e||c->ip==0x0945||c->ip==0x1e8c)));
        if(timer_poll)clock_yield(c);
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
            double now=host_now();
            pit_clock_update(&pit_clock,now,dos.timer.tick_rate_hz*game_speed);
            if(now>=bios_time){uint32_t t=(uint32_t)((now-started)*18.2065/1000.);mem_write16(c,0x40,0x6c,t);mem_write16(c,0x40,0x6e,t>>16);bios_time=now+10;}
            if((c->flags&FLAG_IF)&&native_pic_can_deliver(0)&&pit_clock_take(&pit_clock)){
                irq0_count++;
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
    if((activity_count&&activity_done!=activity_count)||*activities){if(!status)status=6;fprintf(stderr,"SCENARIO INCOMPLETE completed=%u injected=%u\n",activity_done,activity_count);}
    if(scenario_log)fclose(scenario_log);
    if(asset_dump){char path[1024];snprintf(path,sizeof path,"%s/palette.bin",asset_dump);uint32_t pal[256];video_get_rgba_palette(&dos.video,pal);FILE *pf=fopen(path,"wb");if(pf){fwrite(pal,1,sizeof pal,pf);fclose(pf);}}
    frame(1);
    f=fopen("work/end-memory.bin","wb");if(f){fwrite(c->mem,1,MEM_SIZE,f);fclose(f);}
    fprintf(stderr,"Stopped: status=%d blocks=%llu at %04X:%04X mode=%02X elapsed=%ums\n",status,blocks,c->cs,c->ip,mem_read8(c,0x40,0x49),SDL_GetTicks()-started);
    fprintf(stderr,"PIT: %.3f Hz, speed=%.2f, IRQ0=%llu, game_clock=%u\n",dos.timer.tick_rate_hz,game_speed,irq0_count,mem_read16(c,0x2580,0x1c20));
    fprintf(stderr,"HOST frames=%llu frame_ms=%.1f bitmap_calls=%llu bitmap_ms=%.1f clock_yield_ms=%.1f yields=%llu\n",frame_count,frame_ms,wide_calls,wide_ms,yield_ms,yield_count);
    fprintf(stderr,"HOST waiter=%s expanded_frames=%llu gameplay_fallback_frames=%llu\n",host_wait_precise()?"high-resolution":"SDL fallback",expanded_frames,wide_fallback_frames);
    fprintf(stderr,"TRANSITION threshold_reads=%llu original_total=%llu applied_total=%llu\n",transition_waits,transition_original_ticks,transition_applied_ticks);
    fprintf(stderr,"AUDIO frames=%llu device=%s queue_resets=%llu\n",audio_frames,audio_device?SDL_GetCurrentAudioDriver():"none",audio_queue_resets);
    if(audio_device)SDL_CloseAudioDevice(audio_device);
    host_wait_close();SDL_Quit();
    if(audio_record){
        uint32_t h[]={0x46464952,audio_bytes+36,0x45564157,0x20746d66,16,0x00010001,44100,88200,0x00100002,0x61746164,audio_bytes};
        fseek(audio_record,0,SEEK_SET);fwrite(h,1,44,audio_record);fclose(audio_record);
    }
    if(profile_hits){f=fopen("work/profile.bin","wb");if(f){fwrite(profile_hits,sizeof(*profile_hits),MEM_SIZE,f);fclose(f);}free(profile_hits);}
    sb_report();cpu_free(c);return status;
}

// GUI subsystem: launching from Companion opens only the game window.
int WINAPI WinMain(HINSTANCE instance,HINSTANCE previous,LPSTR command,int show){
    (void)instance;(void)previous;(void)command;(void)show;return main(__argc,__argv);
}
