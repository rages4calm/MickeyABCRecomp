// Minimal Sound Blaster 2.x DSP / ISA DMA boundary, driven by the game's
// statically compiled SB15 driver. 8-bit PCM stays at the original sample rate.
#include "soundblaster.h"
#include <SDL.h>
#include <stdio.h>
#include <string.h>
static CPU *cpu;
static SDL_mutex *mutex;
static uint16_t address[4],count[4];
static uint8_t page[4],flip,channel=1,cmd,args[2],need,got,reset;
static uint8_t response[8],head,tail,pcm[65536];
static unsigned length,pos,rate=7000;
static int playing,automatic,irq;
static double phase;
static unsigned long long buffers,samples;
static uint8_t held=128;
static void reply(uint8_t v){response[tail++&7]=v;}
void sb_init(CPU *c){cpu=c;mutex=SDL_CreateMutex();}
static void begin(unsigned n,int a){
    buffers++;
    unsigned base=((unsigned)page[channel]<<16)|address[channel];
    length=n>65536?65536:n;pos=0;automatic=a;playing=1;
    if(base+length>MEM_SIZE){playing=0;return;}
    memcpy(pcm,cpu->mem+base,length);
}
int sb_write(uint16_t port,uint8_t v){
    if(!((port>=0x220&&port<=0x22f)||port<=0xf||(port>=0x81&&port<=0x87)))return 0;
    SDL_LockMutex(mutex);
    if(port<=7){unsigned ch=port/2;uint16_t *r=(port&1)?&count[ch]:&address[ch];*r=flip?(*r&255)|((uint16_t)v<<8):(*r&0xff00)|v;flip^=1;}
    else if(port==0xc)flip=0;
    else if(port==0xb)channel=v&3;
    else if(port==0x87)page[0]=v;
    else if(port==0x83)page[1]=v;
    else if(port==0x81)page[2]=v;
    else if(port==0x82)page[3]=v;
    else if(port==0x226){if(reset&&!v){head=tail=0;reply(0xaa);playing=0;need=got=0;}reset=v;}
    else if(port==0x22c){
        if(need){
            args[got++]=v;
            if(got==need){need=got=0;
                if(cmd==0x40)rate=1000000/(256-v);
                else if(cmd==0xe0)reply(v^255);
                else if(cmd==0x10)held=v;
                else if(cmd==0x14||cmd==0x1c)begin(1+args[0]+((unsigned)args[1]<<8),cmd==0x1c);
            }
        }else{
            cmd=v;
            if(v==0x40||v==0xe0||v==0x10)need=1;
            else if(v==0x14||v==0x1c||v==0x48)need=2;
            else if(v==0xe1){reply(2);reply(1);}
            else if(v==0xd0)playing=0;
            else if(v==0xd4)playing=1;
            else if(v==0xda)automatic=0;
            else if(v==0xf2)irq=1;
        }
    }
    SDL_UnlockMutex(mutex);return 1;
}
int sb_read(uint16_t port,uint8_t *v){
    if(port<0x220||port>0x22f)return 0;
    SDL_LockMutex(mutex);*v=0xff;
    if(port==0x22a)*v=head!=tail?response[head++&7]:0;
    else if(port==0x22c)*v=0;
    else if(port==0x22e){*v=head!=tail?0x80:0;irq=0;}
    SDL_UnlockMutex(mutex);return 1;
}
void sb_mix(int16_t *out,unsigned frames,int output_rate){
    SDL_LockMutex(mutex);
    for(unsigned i=0;i<frames;i++){
        phase+=(double)rate/output_rate;
        while(phase>=1){
            if(playing&&length){samples++;held=pcm[pos++];if(pos>=length){irq=1;if(automatic)pos=0;else playing=0;}}
            else held=128;
            phase-=1;
        }
        int mixed=out[i]+((int)held-128)*128;
        out[i]=(int16_t)(mixed<-32768?-32768:(mixed>32767?32767:mixed));
    }
    SDL_UnlockMutex(mutex);
}
int sb_take_irq(void){SDL_LockMutex(mutex);int v=irq;irq=0;SDL_UnlockMutex(mutex);return v;}
void sb_report(void){fprintf(stderr,"PCM: buffers=%llu samples=%llu rate=%u Hz\n",buffers,samples,rate);}


