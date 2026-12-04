// A private high-resolution wait avoids coarse/occluded-window Sleep ticks.
// https://learn.microsoft.com/windows/win32/api/synchapi/nf-synchapi-createwaitabletimerexw
#include "host_wait.h"
#include <windows.h>
#include <SDL.h>
static HANDLE timer;
void host_wait_init(void){timer=CreateWaitableTimerExW(NULL,NULL,0x00000002,TIMER_MODIFY_STATE|SYNCHRONIZE);}
int host_wait_precise(void){return timer!=NULL;}
void host_wait_ms(unsigned milliseconds){
    if(timer){LARGE_INTEGER due;due.QuadPart=-(LONGLONG)milliseconds*10000;
        if(SetWaitableTimer(timer,&due,0,NULL,NULL,FALSE)&&WaitForSingleObject(timer,INFINITE)==WAIT_OBJECT_0)return;
    }
    SDL_Delay(milliseconds);
}
void host_wait_close(void){if(timer){CloseHandle(timer);timer=NULL;}}
