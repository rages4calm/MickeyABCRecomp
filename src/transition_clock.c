// Shorten only the frame wait following an actual camera movement.
// Original camera steps and audio/DSP/PIT clock rates remain unchanged.
#include "transition_clock.h"
static int previous_x,previous_y,valid;
int transition_frame(int x,int y,int scene_active){
    int moving=valid&&scene_active&&(x!=previous_x||y!=previous_y);
    previous_x=x;previous_y=y;valid=scene_active;return moving;
}
uint32_t transition_delay_ticks(uint32_t ticks,int fast){
    return fast?ticks/2u+(ticks&1u):ticks;
}
