#include "pit_clock.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"PIT phase failed line %d\n",__LINE__);return 1;}}while(0)
int main(void){
 PitClock c={0};unsigned count=0;pit_clock_reset(&c,0,582.608);
 for(unsigned n=1;n<=10000;n++){pit_clock_update(&c,n*.1,582.608);count+=pit_clock_take(&c);}
 CHECK(count==582); // restarting each edge from observed time loses ticks
 pit_clock_reset(&c,0,100);pit_clock_update(&c,99,100);
 CHECK(pit_clock_take(&c)==1);CHECK(pit_clock_take(&c)==0);
 pit_clock_update(&c,99.5,100);CHECK(pit_clock_take(&c)==0);
 pit_clock_update(&c,100,100);CHECK(pit_clock_take(&c)==1);
 pit_clock_update(&c,100,200);pit_clock_update(&c,104.99,200);CHECK(!pit_clock_take(&c));
 pit_clock_update(&c,105,200);CHECK(pit_clock_take(&c));
 pit_clock_reset(&c,5000,200);pit_clock_update(&c,5004,200);CHECK(!pit_clock_take(&c));
 puts("ok: PIT fractional phase, masked coalescing, reload, and pause reset");return 0;
}
