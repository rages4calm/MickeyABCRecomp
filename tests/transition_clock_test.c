#include "transition_clock.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"Transition clock failed line %d\n",__LINE__);return 1;}}while(0)
int main(void){
 CHECK(!transition_frame(0,0,0));CHECK(!transition_frame(0,0,1));
 CHECK(!transition_frame(0,0,1));CHECK(transition_frame(-8,0,1));
 CHECK(!transition_frame(-8,0,1));CHECK(transition_frame(-8,8,1));
 CHECK(!transition_frame(0,0,0));CHECK(!transition_frame(128,184,1));
 CHECK(transition_delay_ticks(4,1)==2);CHECK(transition_delay_ticks(0,1)==0);
 CHECK(transition_delay_ticks(1,1)==1);CHECK(transition_delay_ticks(3,1)==2);
 CHECK(transition_delay_ticks(7,0)==7);CHECK(transition_delay_ticks(0xffffffffu,1)==0x80000000u);
 puts("ok: camera-only pacing, stationary frames, scene reset, odd and full-width thresholds");return 0;
}
