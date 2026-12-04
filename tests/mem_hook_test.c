#include "cpu.h"
#include <stdio.h>
#include <stdlib.h>
static unsigned reads,writes;
int recomp_mem_read8(CPU *c,uint32_t a,uint8_t *v){(void)c;(void)a;reads++;*v=0x5a;return 1;}
int recomp_mem_write8(CPU *c,uint32_t a,uint8_t v){(void)c;(void)a;(void)v;writes++;return 1;}
#define CHECK(x) do{if(!(x)){fprintf(stderr,"Memory hook failed line %d\n",__LINE__);return 1;}}while(0)
int main(void){CPU c={0};c.mem=calloc(1,MEM_SIZE);CHECK(c.mem);
 mem_write16(&c,0x1234,0xffff,0x2187);CHECK(c.mem[0x2233f]==0x87);CHECK(c.mem[0x12340]==0x21);
 CHECK(mem_read16(&c,0x1234,0xffff)==0x2187);CHECK(!reads&&!writes);
 CHECK(mem_read16(&c,0xa000,0)==0x5a5a);CHECK(reads==2);
 mem_write16(&c,0xa000,0,0x1234);CHECK(writes==2);CHECK(c.mem[0xa0000]==0);
 mem_write8(&c,0xb000,0,0x42);CHECK(writes==2);CHECK(mem_read8(&c,0xb000,0)==0x42);
 free(c.mem);puts("ok: RAM fast path, video hooks, and 16-bit segment wrapping");return 0;}
