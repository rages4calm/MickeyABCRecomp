#include "wide.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"Wide compositor failed line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static void put16(CPU *c,unsigned a,unsigned v){c->mem[a]=v;c->mem[a+1]=v>>8;}
static void put32(CPU *c,unsigned a,unsigned v){put16(c,a,v);put16(c,a+2,v>>16);}
static void asset(CPU *c,unsigned a,unsigned stride,unsigned h,unsigned color){
 unsigned size=14+16+stride*h*4;put32(c,a,size);put16(c,a+4,1);memcpy(c->mem+a+6,"back",4);put32(c,a+10,0);
 put16(c,a+14,stride);put16(c,a+16,h);put16(c,a+26,0x0201);memset(c->mem+a+30,color,stride*h*4);
}
static void draw(CPU *c,unsigned a,int x,int y){
 c->ip=0x54b;mem_write16(c,c->ss,c->sp+4,a&15);mem_write16(c,c->ss,c->sp+6,a>>4);
 mem_write16(c,c->ss,c->sp+8,x);mem_write16(c,c->ss,c->sp+10,y);wide_observe(c);
}
int main(void){
 CPU c={0};c.mem=calloc(1,MEM_SIZE);CHECK(c.mem);c.ss=0x1000;c.sp=0x8000;
 mem_write16(&c,c.ss,0x3b72,0xa000);mem_write16(&c,c.ss,0x3b84,80);mem_write16(&c,c.ss,0x3b7a,0x4000);
 mem_write16(&c,c.ss,0x3b8a,0);mem_write16(&c,c.ss,0x3b8c,320);mem_write16(&c,c.ss,0x3b80,0);mem_write16(&c,c.ss,0x3b82,200);
 asset(&c,0x30000,80,200,1);asset(&c,0x50000,64,200,2);
 wide_asset(&c,"FAR0.PNS",0x30000,64030);wide_asset(&c,"FAR1.PNS",0x50000,51230);
 uint32_t *classic=malloc(320*200*4),*out=malloc(WIDE_WIDTH*200*4),pal[256];CHECK(classic&&out);
 for(unsigned i=0;i<256;i++)pal[i]=0xff000000+i;
 for(unsigned i=0;i<320*200;i++)classic[i]=0xff100000+i;
 CHECK(!wide_compose(0,classic,pal,out));draw(&c,0x3000e,0,0);draw(&c,0x5000e,320,0);
 CHECK(wide_compose(0,classic,pal,out));CHECK(out[0]==classic[0]);CHECK(out[319]==classic[319]);CHECK(out[320]==pal[2]);CHECK(out[425]==pal[2]);
 draw(&c,0x3000e,-128,0);draw(&c,0x5000e,192,0);CHECK(wide_compose(0,classic,pal,out));
 CHECK(out[52]==pal[1]);CHECK(out[53]==classic[0]);CHECK(out[372]==classic[319]);CHECK(out[373]==pal[2]);
 draw(&c,0x3000e,-256,0);draw(&c,0x5000e,64,0);CHECK(wide_compose(0,classic,pal,out));
 CHECK(out[105]==pal[1]);CHECK(out[106]==classic[0]);CHECK(out[425]==classic[319]);
 asset(&c,0x70000,2,3,255);c.mem[0x70000+30]=3;draw(&c,0x7000e,-3,20);CHECK(wide_compose(0,classic,pal,out));
 CHECK(out[20*WIDE_WIDTH+103]==pal[3]);CHECK(out[20*WIDE_WIDTH+104]==pal[1]);
 mem_write16(&c,c.ss,0x3b8a,40);mem_write16(&c,c.ss,0x3b8c,80);draw(&c,0x3000e,-256,0);CHECK(wide_compose(0,classic,pal,out));CHECK(out[20*WIDE_WIDTH+103]==pal[3]);
 mem_write16(&c,c.ss,0x3b8a,0);mem_write16(&c,c.ss,0x3b8c,8);draw(&c,0x3000e,-256,0);CHECK(wide_compose(0,classic,pal,out));CHECK(out[20*WIDE_WIDTH+103]==pal[1]);
 // Presentation observes resources, never modifying the original game state.
 unsigned char *saved=malloc(MEM_SIZE);CHECK(saved);memcpy(saved,c.mem,MEM_SIZE);wide_observe(&c);CHECK(!memcmp(saved,c.mem,MEM_SIZE));
 // Indoor framing removes the neighboring floor, preserving all 320 native
 // columns and the intended DOS pixel proportions within the 16:9 picture.
 wide_asset(&c,"UP0.PNS",0x30000,64030);draw(&c,0x3000e,-256,0);
 CHECK(wide_width()==392&&wide_height()==184);
 out[392*184]=0x12345678;CHECK(wide_compose(0,classic,pal,out));
 CHECK(out[72]==classic[0]);CHECK(out[391]==classic[319]);
 CHECK(out[183*392+72]==classic[183*320]);CHECK(out[392*184]==0x12345678);
 CHECK(!memcmp(saved,c.mem,MEM_SIZE));
 // Downstairs occupies native rows 16..199, with the neighboring floor above.
 mem_write16(&c,0x2580,0x528e,184);asset(&c,0x30000,80,184,1);
 wide_asset(&c,"DN0.PNS",0x30000,58910);draw(&c,0x3000e,-256,16);
 CHECK(wide_compose(0,classic,pal,out));CHECK(out[72]==classic[16*320]);
 CHECK(out[183*392+72]==classic[199*320]);
 // A short letter and a longer word share the original cap sprites. The
 // display page can receive a copied sign without any individual sprite draws.
 const unsigned cap_size=16+2*42*4,font=0x90000,first=font+22;
 put32(&c,font,22+2*cap_size);put16(&c,font+4,2);
 memcpy(c.mem+font+6,"endlendr",8);put32(&c,font+14,0);put32(&c,font+18,cap_size);
 for(unsigned side=0;side<2;side++){
  unsigned p=first+side*cap_size;
  put16(&c,p,2);put16(&c,p+2,42);put16(&c,p+12,0x0201);
  memset(c.mem+p+16,3+side,cap_size-16);c.mem[p+16]=255;
 }
 wide_asset(&c,"UPPER",font,22+2*cap_size);
 for(unsigned y=0;y<42;y++)for(unsigned x=24;x<80;x++)classic[y*320+x]=pal[x<32?3:x<72?9:4];
 CHECK(wide_compose(0,classic,pal,out));CHECK(out[30*392+96]==pal[3]);
 classic[24]=0x123456;CHECK(wide_compose(0,classic,pal,out));CHECK(out[96]==classic[16*320+24]);
 for(unsigned y=0;y<42;y++)for(unsigned x=72;x<224;x++)classic[y*320+x]=pal[x<216?9:4];
 classic[20*320+200]=pal[15];
 CHECK(wide_compose(0,classic,pal,out));CHECK(out[20*392+272]==pal[15]);CHECK(out[41*392+291]==pal[4]);
 // An erased native cap invalidates the sign on that same frame.
 classic[320+216]=0;CHECK(wide_compose(0,classic,pal,out));
 CHECK(out[30*392+96]==classic[46*320+24]);
 // During a pole slide only the native 320 columns receive new draws. The
 // missing right panel must follow both the camera and the smooth crop.
 uint8_t *rooms=malloc(ROOM_WIDTH*ROOM_HEIGHT);CHECK(rooms);
 for(int y=0;y<ROOM_HEIGHT;y++)memset(rooms+y*ROOM_WIDTH,y&255,ROOM_WIDTH);
 wide_use_room_art(rooms);
 asset(&c,0x30000,80,184,1);asset(&c,0x50000,64,184,2);
 wide_asset(&c,"UP0.PNS",0x30000,58910);wide_asset(&c,"UP1.PNS",0x50000,47134);
 mem_write16(&c,0x2580,0x528e,0);draw(&c,0x3000e,0,0);draw(&c,0x5000e,320,0);
 for(int offset=8;offset<=168;offset+=8){
  mem_write16(&c,0x2580,0x528e,(uint16_t)-offset);draw(&c,0x3000e,0,-offset);
  for(int y=0;y<200;y++)for(int x=0;x<320;x++)classic[y*320+x]=pal[(y+offset)&255];
  CHECK(wide_compose(0,classic,pal,out));
  for(int y=0;y<184;y++)for(int x=319;x<392;x++)
   CHECK(out[y*392+x]==pal[(y+offset+(offset*16+84)/168)&255]);
 }
 wide_use_room_art(NULL);free(rooms);
 // At the lamp, its original dark artwork reaches the left edge. All 72
 // extra columns fit in the real room on the right without splitting it.
 mem_write16(&c,0x2580,0x521a,(uint16_t)-168);mem_write16(&c,0x2580,0x528e,0);
 draw(&c,0x3000e,-168,0);draw(&c,0x5000e,152,0);
 CHECK(wide_compose(0,classic,pal,out));CHECK(out[0]==classic[0]);CHECK(out[319]==classic[319]);
 CHECK(out[391]==pal[2]);
 free(saved);free(classic);free(out);free(c.mem);puts("ok: expanded artwork, edge clamping, native center, alpha, dirty clips, and read-only observation");return 0;
}
