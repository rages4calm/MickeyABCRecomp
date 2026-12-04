// A PIT edge has an independent phase; CPU polling must not restart it.
#include "pit_clock.h"
#include <math.h>
void pit_clock_reset(PitClock *clock,double now,double hz){
    clock->period_ms=1000.0/(hz>0?hz:18.2065);
    clock->deadline_ms=now+clock->period_ms;clock->pending=0;
}
void pit_clock_update(PitClock *clock,double now,double hz){
    double period=1000.0/(hz>0?hz:18.2065);
    if(clock->period_ms!=period){clock->period_ms=period;clock->deadline_ms=now+period;return;}
    if(now>=clock->deadline_ms){
        // The 8259 latches one pending edge while the CPU/PIC masks it.
        // Preserve fractional phase, coalescing missed edges rather than
        // delivering an interrupt storm when the CPU becomes available.
        clock->pending=1;
        clock->deadline_ms+=(floor((now-clock->deadline_ms)/period)+1)*period;
    }
}
int pit_clock_take(PitClock *clock){int pending=clock->pending;clock->pending=0;return pending;}
