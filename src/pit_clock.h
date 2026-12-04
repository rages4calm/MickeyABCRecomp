#ifndef MICKEY_PIT_CLOCK_H
#define MICKEY_PIT_CLOCK_H
typedef struct { double period_ms,deadline_ms; int pending; } PitClock;
void pit_clock_reset(PitClock *clock,double now_ms,double hz);
void pit_clock_update(PitClock *clock,double now_ms,double hz);
int pit_clock_take(PitClock *clock);
#endif
