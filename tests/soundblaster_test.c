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
    // IRQ timing remains on the DMA clock. Presentation is delayed by 12 ms.
    enum { RATE=7812, RESERVE=(RATE*12+999)/1000 };
    int16_t samples[RESERVE+9]={0};sb_mix(samples,4,RATE);
    CHECK(sb_take_irq()==1);CHECK(sb_take_irq()==0);
    sb_mix(samples+4,2,RATE);  // Two sample periods spent servicing the IRQ
    sb_write(0x22c,0x14);sb_write(0x22c,3);sb_write(0x22c,0);
    sb_mix(samples+6,2,RATE);
    CHECK(sb_take_irq()==1);CHECK(sb_take_irq()==0);
    sb_mix(samples+8,RESERVE+1,RATE);
    for(unsigned i=0;i<RESERVE;i++)CHECK(samples[i]==0);
    const int16_t original[4]={-16384,-8192,0,16256};
    for(unsigned i=0;i<8;i++)CHECK(samples[RESERVE+i]==original[i%4]);
    CHECK(samples[RESERVE+8]==0);
    // A later, distinct sound starts after genuine silence. Its first two
    // source samples interpolate exactly at double the original sample rate.
    sb_write(0x22c,0x14);sb_write(0x22c,3);sb_write(0x22c,0);
    int16_t up[(RESERVE+4)*2]={0};sb_mix(up,(RESERVE+4)*2,RATE*2);
    CHECK(up[2*RESERVE+1]==-16384);CHECK(up[2*RESERVE+2]==-12288);
    CHECK(up[2*RESERVE+3]==-8192);
    // DSP reset must discard queued sound immediately.
    sb_write(0x226,1);sb_write(0x226,0);
    int16_t silence=0;sb_mix(&silence,1,RATE);CHECK(silence==0);
    // Direct DAC writes hold their level immediately, including across a
    // resume command with no live DMA. Starting a real DMA replaces it.
    sb_write(0x22c,0x10);sb_write(0x22c,255);sb_write(0x22c,0xd4);
    int16_t direct[4]={0};sb_mix(direct,4,RATE);
    for(unsigned i=0;i<4;i++)CHECK(direct[i]==16256);
    CHECK(sb_take_irq()==0);
    sb_write(0x22c,0x14);sb_write(0x22c,3);sb_write(0x22c,0);
    int16_t replacement[4]={0};sb_mix(replacement,4,RATE);
    CHECK(sb_take_irq()==1);CHECK(replacement[0]==0);
    sb_write(0x22c,0xd4);sb_mix(replacement,4,RATE);CHECK(sb_take_irq()==0);
    free(cpu.mem);SDL_Quit();printf("ok: %u DSP/DMA/PCM/IRQ checks\n",checks);return 0;
}
