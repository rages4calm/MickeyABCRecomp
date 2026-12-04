// Expanded presentation mirrors original bitmap calls into side regions.
// Original CPU state, VGA memory and camera logic remain untouched. The
// presentation selects the active floor and preserves native screen-space
// signs. All added pixels come from the player's original tiles.
#include "wide.h"
#include <string.h>
#define CANVAS 640
#define ORIGIN 160
#define HEIGHT 200
#define PAGES 8
typedef struct {uint32_t address,begin,end,generation;} Background;
static unsigned asset_generation;
static Background backgrounds[64];
static unsigned background_count;
static struct {uint32_t address,begin,end;int left;} hud_shapes[8];
static unsigned hud_count;
static int scene_active;
static int indoors;
int wide_width(void){return indoors?WIDE_INDOOR_WIDTH:WIDE_WIDTH;}
int wide_height(void){return indoors?WIDE_INDOOR_HEIGHT:HEIGHT;}
typedef struct {
    uint16_t base;int used,bounds,last_x,pass_left,pass_right,left,right,rebuild_sides,camera_x,camera_y;
    struct {uint32_t address,generation;int x,y,h,w,camera,camera_y,used;} placed[16];
    uint8_t hud_mask[320*42],hud_probe[8*42];
    int hud_x,hud_y,hud_w,hud_h,hud_valid;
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
    for(unsigned n=0;n<hud_count;){
        if(hud_shapes[n].begin<a+size&&hud_shapes[n].end>a)hud_shapes[n]=hud_shapes[--hud_count];else n++;
    }
    if(!strncmp(name,"UPPER",5)||!strncmp(name,"LOWER",5)){
        unsigned count=word(c,a+4);uint32_t data=a+6+8*count;
        if(count>256||data>a+size)return;
        for(unsigned n=0;n<count&&hud_count<8;n++){
            const char *label=(const char*)c->mem+a+6+4*n;
            if(memcmp(label,"endl",4)&&memcmp(label,"endr",4)&&memcmp(label,"sign",4))continue;
            uint32_t p=data+dword(c,a+6+4*count+4*n);
            if(p<data||p+16>a+size)continue;
            hud_shapes[hud_count].address=p;hud_shapes[hud_count].begin=a;hud_shapes[hud_count].end=a+size;
            hud_shapes[hud_count++].left=!memcmp(label,"endl",4);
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
        if(stride>=(yard?16:64)&&stride<=320&&h>=160&&h<=200&&p+16+stride*h*4<=a+size)
            backgrounds[background_count++]=(Background){p,a,a+size,asset_generation};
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
    for(unsigned n=0;n<hud_count;n++)if(hud_shapes[n].address==a&&h<=42&&y>=0&&y<42){
        if(hud_shapes[n].left&&w<=8){
            memset(page->hud_mask,0,sizeof page->hud_mask);
            page->hud_x=x;page->hud_y=y;page->hud_w=w;page->hud_h=h;page->hud_valid=1;
            for(unsigned sy=0;sy<h;sy++)for(unsigned sx=0;sx<w;sx++)
                page->hud_probe[sy*8+sx]=c->mem[a+16+(sx&3)*pitch+sy*stride+sx/4];
        }
        for(unsigned sy=0;sy<h&&y+(int)sy<42;sy++)for(unsigned sx=0;sx<w;sx++){
            int dx=x+sx,dy=y+sy;
            if(dx>=0&&dx<320&&c->mem[a+16+(sx&3)*pitch+sy*stride+sx/4]!=255)page->hud_mask[dy*320+dx]=1;
        }
        break;
    }
    Background *background=NULL;for(unsigned n=0;n<background_count;n++)if(backgrounds[n].address==a){background=&backgrounds[n];break;}
    if(background){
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
    int left=-(w-320)/2;
    if(left<page->left)left=page->left;
    if(left+w>page->right)left=page->right-w;
    if(left<-ORIGIN||left+w>CANVAS-ORIGIN||left>0||left+w<320)return 0;
    // Do not expose an unpainted extension during loading or a page change.
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        int sx=left+x;if(sx<0||sx>=320)if(!page->valid[(top+y)*CANVAS+sx+ORIGIN])return 0;
    }
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        int sx=left+x;out[y*w+x]=(sx>=0&&sx<320)?classic[(top+y)*320+sx]:pal[page->pixels[(top+y)*CANVAS+sx+ORIGIN]];
    }
    // The original sign is screen-space UI. Keep its native pixels at the top
    // when the downstairs world is cropped. A complete original left-cap match
    // proves it is still visible; stale masks cannot restore a hidden sign or
    // bring back the neighboring floor. Transparent frame corners stay clear.
    if(top&&page->hud_valid){
        int matches=0,visible=1;
        for(int y=0;y<page->hud_h&&visible;y++)for(int x=0;x<page->hud_w;x++){
            int sx=page->hud_x+x,sy=page->hud_y+y;unsigned index=page->hud_probe[y*8+x];
            if(index==255||sx<0||sx>=320||sy<0||sy>=200)continue;
            if(classic[sy*320+sx]!=pal[index]){visible=0;break;}matches++;
        }
        if(visible&&matches>=32)for(int y=0;y<42&&y<h;y++)for(int x=0;x<320;x++)
            if(page->hud_mask[y*320+x])out[y*w+x-left]=classic[y*320+x];
    }
    page->rebuild_sides=0;
    return 1;
}

int wide_scene_active(void){return scene_active;}
