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
static uint8_t direct_value=128;
static int direct_active;
// The original driver alternates single-cycle DMA buffers. Keep 12 ms of
// source samples in reserve so servicing the guest IRQ a few milliseconds
// late cannot insert a burst of digital silence between adjacent buffers.
enum { HISTORY_SIZE=256, HISTORY_MASK=HISTORY_SIZE-1 };
static uint8_t history[HISTORY_SIZE];
static unsigned write_index,presentation_delay,refill_gap,previous_base;
static int awaiting_refill;
static unsigned long long joined_buffers,joined_samples;

static void clear_history(void){
    memset(history,128,sizeof history);
    write_index=refill_gap=0;
    awaiting_refill=0;
    presentation_delay=(rate*12+999)/1000;
    if(presentation_delay>=HISTORY_SIZE)presentation_delay=HISTORY_MASK;
}
static void reply(uint8_t v){response[tail++&7]=v;}
void sb_init(CPU *c){cpu=c;mutex=SDL_CreateMutex();clear_history();}
static void begin(unsigned n,int a){
    buffers++;
    unsigned base=((unsigned)page[channel]<<16)|address[channel];
    unsigned old_length=length;
    length=n>65536?65536:n;pos=0;automatic=a;playing=1;
    if(base+length>MEM_SIZE){playing=awaiting_refill=0;return;}
    direct_active=0;
    memcpy(pcm,cpu->mem+base,length);
    if(awaiting_refill&&!a&&refill_gap<length&&length==old_length&&
       (base==previous_base||base+length==previous_base||previous_base+length==base)){
        // Refill only samples still waiting for presentation. Preserve the
        // source clock and raise the next IRQ at its original sample boundary.
        for(unsigned i=0;i<refill_gap;i++)
            history[(write_index-refill_gap+i)&HISTORY_MASK]=pcm[i];
        pos=refill_gap;
        samples+=pos;
        if(pos){joined_buffers++;joined_samples+=pos;}
    }
    previous_base=base;
    awaiting_refill=0;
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
    else if(port==0x226){if(reset&&!v){head=tail=0;reply(0xaa);playing=irq=direct_active=0;length=pos=need=got=0;phase=0;clear_history();}reset=v;}
    else if(port==0x22c){
        if(need){
            args[got++]=v;
            if(got==need){need=got=0;
                if(cmd==0x40){unsigned new_rate=1000000/(256-v);if(new_rate!=rate){rate=new_rate;phase=0;clear_history();}}
                else if(cmd==0xe0)reply(v^255);
                else if(cmd==0x10){direct_value=v;direct_active=1;}
                else if(cmd==0x14||cmd==0x1c)begin(1+args[0]+((unsigned)args[1]<<8),cmd==0x1c);
            }
        }else{
            cmd=v;
            if(v==0x40||v==0xe0||v==0x10)need=1;
            else if(v==0x14||v==0x1c||v==0x48)need=2;
            else if(v==0xe1){reply(2);reply(1);}
            else if(v==0xd0){playing=awaiting_refill=0;}
            else if(v==0xd4&&pos<length){playing=1;direct_active=0;}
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
            uint8_t source=128;
            if(playing&&pos<length){
                source=pcm[pos++];
                samples++;
                if(pos==length){
                    irq=1;
                    if(automatic)pos=0;
                    else {playing=0;awaiting_refill=1;refill_gap=0;}
                }
            }else if(awaiting_refill&&++refill_gap>=presentation_delay){
                awaiting_refill=0;
            }
            history[write_index]=source;
            write_index=(write_index+1)&HISTORY_MASK;
            phase-=1;
        }
        unsigned index=(write_index-1-presentation_delay)&HISTORY_MASK;
        // Interpolate at the host rate to attenuate audible spectral images
        // above the original 13.9 kHz stream's Nyquist frequency.
        int left=history[index];
        double value=direct_active ? direct_value : left+(history[(index+1)&HISTORY_MASK]-left)*phase;
        int mixed=out[i]+(int)((value-128)*128);
        out[i]=(int16_t)(mixed<-32768?-32768:(mixed>32767?32767:mixed));
    }
    SDL_UnlockMutex(mutex);
}
int sb_take_irq(void){SDL_LockMutex(mutex);int v=irq;irq=0;SDL_UnlockMutex(mutex);return v;}
void sb_report(void){
    fprintf(stderr,"PCM: buffers=%llu samples=%llu rate=%u Hz\n",buffers,samples,rate);
    fprintf(stderr,"PCM continuity: joined_buffers=%llu restored_source_samples=%llu\n",joined_buffers,joined_samples);
}
