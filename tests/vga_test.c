#include "recomp/ega.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"VGA failed line %d: %s\n",__LINE__,#x);return 1;}}while(0)
unsigned long g_last_enter;
static void gc(unsigned r,unsigned v){ega_port_write(0x3ce,r);ega_port_write(0x3cf,v);}
static void seq(unsigned r,unsigned v){ega_port_write(0x3c4,r);ega_port_write(0x3c5,v);}
static unsigned read_plane(unsigned p,unsigned a){gc(4,p);return ega_read8(a);}
int main(void){
 ega_set_format(0x13);seq(4,4);
 CHECK(ega_port_read(0x3c5)==4);gc(5,0);CHECK(ega_port_read(0x3cf)==0);
 for(unsigned p=0;p<4;p++){seq(2,1<<p);ega_write8(20,0x31+p);}
 // One read loads all four latches; mode 1 copies them, ignoring CPU data.
 (void)read_plane(0,20);gc(5,1);seq(2,15);ega_write8(40,0xff);
 for(unsigned p=0;p<4;p++)CHECK(read_plane(p,40)==0x31+p);
 // A masked latch copy must preserve the disabled destination planes.
 gc(5,0);seq(2,15);ega_write8(60,0xaa);(void)read_plane(0,20);
 gc(5,1);seq(2,5);ega_write8(60,0);
 for(unsigned p=0;p<4;p++)CHECK(read_plane(p,60)==((p&1)?0xaa:0x31+p));
 // Read mode 1 compares latched planes, rather than returning one plane.
 gc(2,15);gc(7,15);gc(5,8);CHECK(ega_read8(40)==(0x31&0x32&0x33&0x34));
 // Mode 0 merges CPU data and the retained latch through the bit mask.
 gc(5,0);seq(2,1);(void)read_plane(0,20);gc(8,0x0f);ega_write8(80,0xa5);
 CHECK(read_plane(0,80)==0x35);
 // Chain-4 addresses one byte in one plane, while still loading all latches.
 ega_set_format(0x13);for(unsigned p=0;p<4;p++)ega_write8(4*10+p,0x60+p);
 CHECK(ega_read8(4*10+2)==0x62);gc(5,1);ega_write8(4*30+2,0xff);
 CHECK(ega_read8(4*30+2)==0x62);CHECK(ega_read8(4*30+1)==0);
 // Mode 3 uses set/reset and the rotated mask, bypassing the logical op.
 ega_set_format(0x13);seq(4,4);seq(2,15);ega_write8(0,0xaa);(void)ega_read8(0);
 gc(0,1);gc(3,0x18);gc(5,3);gc(8,0xff);ega_write8(1,0x0f);
 CHECK(read_plane(0,1)==0xaf);CHECK(read_plane(1,1)==0xa0);
 puts("VGA latch, write modes, read compare, plane masks and chain-4 passed");return 0;
}
