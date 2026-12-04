#include "transition_clock.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"Transition clock failed line %d\n",__LINE__);return 1;}}while(0)
int main(void){
 CHECK(transition_clock_value(1000,0,1)==1000);
 CHECK(transition_clock_value(1000,1,1)==1000);CHECK(transition_clock_value(1001,1,1)==1002);
 CHECK(transition_clock_value(1002,0,1)==1002);CHECK(transition_clock_value(1003,1,1)==1003);
 CHECK(transition_clock_value(1004,1,0)==1004);CHECK(transition_clock_value(1005,1,0)==1005);
 CHECK(transition_clock_value(0xfffffffd,1,1)==0xfffffffd);CHECK(transition_clock_value(1,1,1)==5);
 puts("ok: isolated transition pacing, original speed, reset, and counter wrap");return 0;
}
