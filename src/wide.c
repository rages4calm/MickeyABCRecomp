// Expanded presentation mirrors original bitmap calls into side regions.
// Original CPU state, VGA memory and camera logic remain untouched. The
// presentation selects the active floor and preserves native screen-space
// signs. All added pixels come from the player's original tiles.
#include "wide.h"
#include <stdio.h>
#include <string.h>
#define CANVAS 640
#define ORIGIN 160
#define HEIGHT 200
#define PAGES 8
typedef struct {uint32_t address,begin,end,generation;int room_panel,world_x,world_y;} Background;
static unsigned asset_generation;
static Background backgrounds[64];
static unsigned background_count;
#define CAP_WIDTH 8
#define SIGN_HEIGHT 42
typedef struct {uint8_t pixel[SIGN_HEIGHT][CAP_WIDTH];int loaded;} SignCap;
static SignCap sign_caps[2];
static int scene_active;
static int indoors;
static const uint8_t *room_art;
void wide_use_room_art(const uint8_t *pixels){room_art=pixels;}
int wide_load_room_art(const char *path){
    static uint8_t pixels[ROOM_WIDTH*ROOM_HEIGHT];
    FILE *file=path?fopen(path,"rb"):NULL;
    if(!file)return 0;
    size_t count=fread(pixels,1,sizeof pixels,file);
    int complete=count==sizeof pixels&&fgetc(file)==EOF&&!ferror(file);
    fclose(file);
    if(!complete)return 0;
    uint32_t hash=2166136261u;
    for(size_t n=0;n<sizeof pixels;n++)hash=(hash^pixels[n])*16777619u;
    if(hash!=0xa8e7e2b4u)return 0;
    wide_use_room_art(pixels);
    return 1;
}
int wide_width(void){return indoors?WIDE_INDOOR_WIDTH:WIDE_WIDTH;}
int wide_height(void){return indoors?WIDE_INDOOR_HEIGHT:HEIGHT;}
typedef struct {
    uint16_t base;int used,bounds,last_x,pass_left,pass_right,left,right,rebuild_sides,camera_x,camera_y;
    int room_seen,room_x,room_y,room_camera_x,room_camera_y,scrolling_rooms;
    int side_panel_seen,side_origin_x,side_origin_y;
    struct {uint32_t address,generation;int x,y,h,w,camera,camera_y,used;} placed[16];
    uint8_t pixels[CANVAS*HEIGHT],valid[CANVAS*HEIGHT];
} WidePage;
static WidePage pages[PAGES];
static uint16_t word(CPU *c,uint32_t a){return (uint16_t)(c->mem[a]|((unsigned)c->mem[a+1]<<8));}
static uint32_t dword(CPU *c,uint32_t a){return word(c,a)|((uint32_t)word(c,a+2)<<16);}
static WidePage *get_page(uint16_t base){
    for(unsigned n=0;n<PAGES;n++)if(pages[n].used&&pages[n].base==base)return &pages[n];
    for(unsigned n=0;n<PAGES;n++)if(!pages[n].used){pages[n].used=1;pages[n].base=base;pages[n].last_x=32767;return &pages[n];}
    return NULL;
}
void wide_asset(CPU *c,const char *name,uint32_t a,uint32_t size){
    if(a+size>MEM_SIZE||size<6)return;
    if(!strcmp(name,"TITLE.PVS")||!strcmp(name,"MENU.PVS")||!strcmp(name,"CREDIT.PVS"))scene_active=0;
    // Allocations are reused; remove references to a resource that was freed.
    for(unsigned n=0;n<background_count;){
        if(backgrounds[n].begin<a+size&&backgrounds[n].end>a)backgrounds[n]=backgrounds[--background_count];else n++;
    }
    if(!strncmp(name,"UPPER",5)||!strncmp(name,"LOWER",5)){
        memset(sign_caps,0,sizeof sign_caps);
        unsigned count=word(c,a+4);uint32_t data=a+6+8*count;
        if(count>256||data>a+size)return;
        for(unsigned n=0;n<count;n++){
            const char *label=(const char*)c->mem+a+6+4*n;
            int right=!memcmp(label,"endr",4);
            if(!right&&memcmp(label,"endl",4))continue;
            uint32_t p=data+dword(c,a+6+4*count+4*n);
            if(p<data||p+16>a+size)continue;
            unsigned stride=word(c,p),h=word(c,p+2),pitch=word(c,p+14);
            if(stride*4!=CAP_WIDTH||h!=SIGN_HEIGHT)continue;
            if(!pitch)pitch=h*stride;
            if(pitch<h*stride||p+16+3*pitch+h*stride>a+size)continue;
            SignCap *cap=&sign_caps[right];unsigned opaque=0;
            for(unsigned y=0;y<h;y++)for(unsigned x=0;x<CAP_WIDTH;x++){
                uint8_t index=c->mem[p+16+(x&3)*pitch+y*stride+x/4];
                cap->pixel[y][x]=index;
                opaque+=index!=255;
            }
            cap->loaded=opaque>=32;
        }
        return;
    }
    size_t len=strlen(name);int yard=!strcmp(name,"YARDROAD.PVS");if(!yard&&(len<4||strcmp(name+len-4,".PNS")))return;
    scene_active=1;asset_generation++;
    indoors=!yard&&(!strncmp(name,"UP",2)||!strncmp(name,"DN",2)||!strncmp(name,"LU",2)||!strncmp(name,"LD",2));
    unsigned count=word(c,a+4);uint32_t data=a+6+8*count;
    if(count>256||data>a+size)return;
    for(unsigned n=0;n<count&&background_count<64;n++){
        uint32_t off=dword(c,a+6+4*count+4*n),p=data+off;
        if(p<data||p+16>a+size)continue;
        unsigned stride=word(c,p),h=word(c,p+2);
        if(stride>=(yard?16:64)&&stride<=320&&h>=160&&h<=200&&p+16+stride*h*4<=a+size){
            Background bg={p,a,a+size,asset_generation,0,0,0};
            if(h==184&&(!strcmp(name,"UP0.PNS")||!strcmp(name,"UP1.PNS")||
                         !strcmp(name,"DN0.PNS")||!strcmp(name,"DN1.PNS"))){
                bg.room_panel=1;bg.world_x=name[2]=='1'?320:0;bg.world_y=name[0]=='D'?184:0;
            }
            backgrounds[background_count++]=bg;
        }
    }
}
void wide_observe(CPU *c){
    // These are the verified clipped/unclipped planar bitmap entry points.
    unsigned ip=c->ip;int anchored=ip==0x528||ip==0x7aa;
    if(ip!=0x528&&ip!=0x54b&&ip!=0x568&&ip!=0x7aa&&ip!=0x7cd&&ip!=0x7ea)return;
    if(mem_read16(c,c->ss,0x3b72)!=0xa000||mem_read16(c,c->ss,0x3b84)!=80)return;
    uint16_t off=mem_read16(c,c->ss,(uint16_t)(c->sp+4)),seg=mem_read16(c,c->ss,(uint16_t)(c->sp+6));
    uint32_t a=seg_off(seg,off);if(a+16>=MEM_SIZE)return;
    unsigned stride=word(c,a),h=word(c,a+2),span=stride*h,w=stride*4;
    if(!stride||stride>320||!h||h>400||a+16+span*4>MEM_SIZE||word(c,a+12)!=0x0201)return;
    int x,y;
    if(ip==0x568||ip==0x7ea){x=(int16_t)word(c,a+8);y=(int16_t)word(c,a+10);}
    else{x=(int16_t)mem_read16(c,c->ss,(uint16_t)(c->sp+8));y=(int16_t)mem_read16(c,c->ss,(uint16_t)(c->sp+10));if(anchored){x-=(int16_t)word(c,a+4);y-=(int16_t)word(c,a+6);}}
    uint16_t table=mem_read16(c,c->ss,0x3b7a),base=mem_read16(c,c->ss,table);
    WidePage *page=get_page(base);if(!page)return;
    page->camera_x=(int16_t)mem_read16(c,0x2580,0x521a);
    page->camera_y=(int16_t)mem_read16(c,0x2580,0x528e);
    unsigned pitch=word(c,a+14);if(!pitch)pitch=span;
    if(pitch<span||a+16+pitch*3+span>MEM_SIZE)return;
    Background *background=NULL;for(unsigned n=0;n<background_count;n++)if(backgrounds[n].address==a){background=&backgrounds[n];break;}
    if(background){
        if(background->room_panel){
            page->room_seen=1;page->room_x=x-background->world_x;page->room_y=y-background->world_y;
            page->room_camera_x=page->camera_x;page->room_camera_y=page->camera_y;
            if(background->world_x==320){
                page->side_panel_seen=1;page->side_origin_x=page->room_x;page->side_origin_y=page->room_y;
            }
        }
        unsigned n=0;for(;n<16;n++)if(page->placed[n].used&&page->placed[n].address==a)break;
        if(n==16)for(n=0;n<16&&page->placed[n].used;n++){}
        if(n==16)n=(a>>4)%16;
        if(!page->placed[n].used||page->placed[n].address!=a||page->placed[n].generation!=background->generation||page->placed[n].x!=x||page->placed[n].y!=y)page->rebuild_sides=1;
        page->placed[n].address=a;page->placed[n].generation=background->generation;page->placed[n].x=x;page->placed[n].y=y;page->placed[n].w=w;page->placed[n].h=h;page->placed[n].camera=page->camera_x;page->placed[n].camera_y=page->camera_y;page->placed[n].used=1;
    }
    if(background){
        int left=32767,right=-32768,camera=(int16_t)mem_read16(c,0x2580,0x521a);
        for(unsigned n=0;n<16;n++)if(page->placed[n].used&&page->placed[n].camera==camera&&page->placed[n].y<HEIGHT&&page->placed[n].y+page->placed[n].h>0){
            int resident=0;for(unsigned k=0;k<background_count;k++)if(backgrounds[k].address==page->placed[n].address&&backgrounds[k].generation==page->placed[n].generation){resident=1;break;}
            if(resident){if(page->placed[n].x<left)left=page->placed[n].x;if(page->placed[n].x+page->placed[n].w>right)right=page->placed[n].x+page->placed[n].w;}
        }
        if(left<=0&&right>=320&&right-left>=wide_width()){page->bounds=1;page->left=left;page->right=right;}
    }
    // Only side pixels are mirrored. The native framebuffer supplies the
    // central image, including fills, text, transitions, and all exact clips.
    int clip_left=0,clip_right=320,clip_top=0,clip_bottom=HEIGHT;
    if(!page->rebuild_sides&&(ip==0x528||ip==0x54b||ip==0x568)){
        clip_left=(int16_t)mem_read16(c,c->ss,0x3b8a);clip_right=(int16_t)mem_read16(c,c->ss,0x3b8c);
        clip_top=(int16_t)mem_read16(c,c->ss,0x3b80);clip_bottom=(int16_t)mem_read16(c,c->ss,0x3b82);
    }
    // Extend only clips touching a viewport edge. Interior dirty rectangles
    // must not repaint the entire extension or erase unrelated side sprites.
    if(clip_left>0&&clip_right<320)return;
    if(clip_left<=0)clip_left=-ORIGIN;
    if(clip_right>=320)clip_right=CANVAS-ORIGIN;
    int top=y<clip_top?clip_top:y,bottom=y+(int)h;if(top<0)top=0;if(bottom>clip_bottom)bottom=clip_bottom;if(bottom>HEIGHT)bottom=HEIGHT;
    int left=x<clip_left?clip_left:x,right=x+(int)w;if(left<-ORIGIN)left=-ORIGIN;if(right>clip_right)right=clip_right;if(right>CANVAS-ORIGIN)right=CANVAS-ORIGIN;
    if(top>=bottom||left>=right)return;
    for(int dy=top;dy<bottom;dy++)for(int dx=left;dx<right;dx++){
        if(dx>=0&&dx<320)continue;
        unsigned sx=(unsigned)(dx-x),sy=(unsigned)(dy-y);
        uint8_t value=c->mem[a+16+(sx&3)*pitch+sy*stride+sx/4];
        if(value!=255){unsigned dst=dy*CANVAS+dx+ORIGIN;page->pixels[dst]=value;page->valid[dst]=1;}
    }
}
static int cap_matches(const SignCap *cap,const uint32_t *classic,const uint32_t *pal,int x){
    for(int y=0;y<SIGN_HEIGHT;y++)for(int i=0;i<CAP_WIDTH;i++){
        unsigned index=cap->pixel[y][i];
        if(index!=255&&classic[y*320+x+i]!=pal[index])return 0;
    }
    return 1;
}
static void preserve_sign(const uint32_t *classic,const uint32_t *pal,uint32_t *out,int w,int left){
    // The original can copy a completed word onto the visible page without
    // issuing a new sequence of component draws there. Find both live caps on
    // that page, so changing from a short letter to a long word works as well.
    if(!sign_caps[0].loaded||!sign_caps[1].loaded)return;
    for(int x=0;x+48+CAP_WIDTH<=320;x++){
        if(!cap_matches(&sign_caps[0],classic,pal,x))continue;
        for(int end=x+48;end+CAP_WIDTH<=320;end+=24){
            if(!cap_matches(&sign_caps[1],classic,pal,end))continue;
            for(int y=0;y<SIGN_HEIGHT;y++){
                const uint32_t *src=classic+y*320;
                uint32_t *dst=out+y*w-left;
                memcpy(dst+x+CAP_WIDTH,src+x+CAP_WIDTH,(end-x-CAP_WIDTH)*sizeof(*src));
                for(int i=0;i<CAP_WIDTH;i++){
                    if(sign_caps[0].pixel[y][i]!=255)dst[x+i]=src[x+i];
                    if(sign_caps[1].pixel[y][i]!=255)dst[end+i]=src[end+i];
                }
            }
            return;
        }
    }
}
int wide_compose(uint16_t base,const uint32_t *classic,const uint32_t *pal,uint32_t *out){
    if(!scene_active)return 0;
    WidePage *page=NULL;for(unsigned n=0;n<PAGES;n++)if(pages[n].used&&pages[n].base==base)page=&pages[n];
    if(!page||!page->bounds)return 0;
    int w=wide_width(),h=wide_height(),top=0,best=0;
    if(indoors)for(unsigned n=0;n<16;n++){
        if(!page->placed[n].used||page->placed[n].camera!=page->camera_x||page->placed[n].camera_y!=page->camera_y)continue;
        int resident=0;for(unsigned k=0;k<background_count;k++)if(backgrounds[k].address==page->placed[n].address&&backgrounds[k].generation==page->placed[n].generation){resident=1;break;}
        if(!resident)continue;
        int y=page->placed[n].y,end=y+page->placed[n].h;
        int visible=(end<HEIGHT?end:HEIGHT)-(y>0?y:0);
        if(visible>best){best=visible;top=y<0?0:(y>HEIGHT-h?HEIGHT-h:y);}
    }
    // The lamp effect begins at the native left edge. The room has a full
    // extra panel on the right there. Follow the native edge until the room
    // boundary requires the additional scenery to come from the left.
    int left=indoors?0:-(w-320)/2;
    if(left<page->left)left=page->left;
    if(left+w>page->right)left=page->right-w;
    if(left<-ORIGIN||left+w>CANVAS-ORIGIN||left>0||left+w<320)return 0;
    // On the fire pole the original draws only the tiles crossed by its
    // 320-pixel viewport. The right-hand room is often unloaded. Sample the
    // imported floor panels using THIS display page's last original draw.
    int use_art=0;
    if(indoors&&room_art&&page->room_seen&&page->room_camera_x==page->camera_x&&
       page->room_camera_y==page->camera_y&&page->room_y<=0&&page->room_y>=-168){
        int movement=-page->room_y;
        top=(movement*16+84)/168;
        if(movement>0&&movement<168)page->scrolling_rooms=1;
        else if(page->side_panel_seen&&page->side_origin_x==page->room_x&&page->side_origin_y==page->room_y)
            page->scrolling_rooms=0;
        use_art=page->scrolling_rooms&&left>=page->room_x&&left+w<=page->room_x+ROOM_WIDTH;
    }
    // Do not expose an unpainted extension during loading or a page change.
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        int sx=left+x;if(!use_art&&(sx<0||sx>=320)&&!page->valid[(top+y)*CANVAS+sx+ORIGIN])return 0;
    }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        int sx=left+x;
        if(sx>=0&&sx<320)out[y*w+x]=classic[(top+y)*320+sx];
        else if(use_art)out[y*w+x]=pal[room_art[(top+y-page->room_y)*ROOM_WIDTH+sx-page->room_x]];
        else out[y*w+x]=pal[page->pixels[(top+y)*CANVAS+sx+ORIGIN]];
    }
    if(top)preserve_sign(classic,pal,out,w,left);
    page->rebuild_sides=0;
    return 1;
}

int wide_scene_active(void){return scene_active;}
