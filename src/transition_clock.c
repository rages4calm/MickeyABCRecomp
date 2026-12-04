// Accelerate only the guest's explicitly simulation-frozen screen wipes.
// Audio/DSP/PIT clock rates are unchanged by this option.
#include "transition_clock.h"
static uint32_t origin;
static int active;
uint32_t transition_clock_value(uint32_t raw,int frozen,int fast){
    if(!frozen||!fast){active=0;return raw;}
    if(!active){origin=raw;active=1;}
    return origin+(uint32_t)(raw-origin)*2u;
}
