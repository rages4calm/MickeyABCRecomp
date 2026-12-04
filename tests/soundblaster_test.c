#include "soundblaster.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
static unsigned checks;
#define CHECK(x) do{checks++;if(!(x)){fprintf(stderr,"Failed line %d: %s\n",__LINE__,#x);return 1;}}while(0)
int main(void){
    CHECK(SDL_Init(SDL_INIT_TIMER)==0);
    CPU cpu={0};cpu.mem=calloc(1,MEM_SIZE);CHECK(cpu.mem!=NULL);sb_init(&cpu);
    uint8_t v;sb_write(0x226,1);sb_write(0x226,0);
    CHECK(sb_read(0x22e,&v)&&v==0x80);CHECK(sb_read(0x22a,&v)&&v==0xaa);
    sb_write(0x22c,0xf2);CHECK(sb_take_irq()==1);CHECK(sb_take_irq()==0);
    cpu.mem[0x12000]=0;cpu.mem[0x12001]=64;cpu.mem[0x12002]=128;cpu.mem[0x12003]=255;
    sb_write(0xc,0);sb_write(0xb,0x49);sb_write(2,0);sb_write(2,0x20);sb_write(0x83,1);
    sb_write(0x22c,0x40);sb_write(0x22c,128);
    sb_write(0x22c,0x14);sb_write(0x22c,3);sb_write(0x22c,0);
    int16_t samples[4]={0};sb_mix(samples,4,7812);
    CHECK(samples[0]==-16384);CHECK(samples[1]==-8192);CHECK(samples[2]==0);CHECK(samples[3]==16256);
    CHECK(sb_take_irq()==1);CHECK(sb_take_irq()==0);
    int16_t silence=0;sb_mix(&silence,1,7812);CHECK(silence==0);
    free(cpu.mem);SDL_Quit();printf("ok: %u DSP/DMA/PCM/IRQ checks\n",checks);return 0;
}
