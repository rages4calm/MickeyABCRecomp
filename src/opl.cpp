// Native AdLib boundary for the statically compiled DOS sound driver.
// Yamaha synthesis: Aaron Giles' ymfm (BSD-3-Clause).
#include "opl.h"
#include "ymfm_opl.h"
#include <SDL.h>
#include <mutex>
#include <algorithm>
namespace {
std::mutex lock;
class Interface: public ymfm::ymfm_interface {
public:
    uint64_t clocks=0,deadline[2]={0,0};
    void ymfm_set_timer(uint32_t n,int32_t d) override {deadline[n]=d<0?0:clocks+d;}
    void update(){
        clocks=std::max(clocks+12,(uint64_t)((long double)SDL_GetPerformanceCounter()*3579545/SDL_GetPerformanceFrequency()));
        for(unsigned n=0;n<2;n++)if(deadline[n]&&clocks>=deadline[n]){deadline[n]=0;m_engine->engine_timer_expired(n);}
    }
} iface;
ymfm::ym3812 chip(iface);
double phase;
int sample;
}
extern "C" void opl_init(){std::lock_guard<std::mutex> g(lock);chip.reset();}
extern "C" void opl_port_write(uint16_t p,uint8_t v){std::lock_guard<std::mutex> g(lock);iface.update();chip.write(p&1,v);}
extern "C" uint8_t opl_port_read(uint16_t p){std::lock_guard<std::mutex> g(lock);iface.update();return chip.read(p&1);}
extern "C" void opl_mix(int16_t *out,unsigned frames,int rate,int volume_percent){
    std::lock_guard<std::mutex> g(lock);
    for(unsigned i=0;i<frames;i++){
        phase+=(double)chip.sample_rate(3579545)/rate;
        while(phase>=1){ymfm::ym3812::output_data data;chip.generate(&data);sample=data.data[0];phase-=1;}
        int music=(sample/2)*volume_percent/100;
        out[i]=(int16_t)std::clamp((int)out[i]+music,-32768,32767);
    }
}
