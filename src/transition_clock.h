#ifndef MICKEY_TRANSITION_CLOCK_H
#define MICKEY_TRANSITION_CLOCK_H
#include <stdint.h>
uint32_t transition_delay_ticks(uint32_t ticks,int fast);
int transition_frame(int x,int y,int scene_active);
#endif
