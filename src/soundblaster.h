#ifndef MICKEY_SOUNDBLASTER_H
#define MICKEY_SOUNDBLASTER_H
#include "recomp/cpu.h"
void sb_init(CPU *cpu);
int sb_write(uint16_t port,uint8_t value);
int sb_read(uint16_t port,uint8_t *value);
void sb_mix(int16_t *out,unsigned frames,int rate);
int sb_take_irq(void);
void sb_report(void);
#endif
