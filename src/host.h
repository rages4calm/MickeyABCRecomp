#ifndef MICKEY_HOST_H
#define MICKEY_HOST_H
#include "recomp/cpu.h"
#include "recomp/dos_compat.h"
#include <stdio.h>
#include <stdlib.h>
int native_step(CPU *cpu);
void unsupported(CPU *cpu);
void changed_code(CPU *cpu);
void native_delay(CPU *cpu);
void native_io_delay(CPU *cpu);
void native_halt(CPU *cpu);
void recomp_div0(const char *operation);
int recomp_dispatch(CPU *cpu, uint16_t seg, uint16_t off);
void native_asset_begin(CPU *cpu);
void native_asset_end(CPU *cpu);
void native_bitmap_observe(CPU *cpu);
void native_activity_observe(CPU *cpu);
void native_word_observe(CPU *cpu);
void native_activity_key(uint16_t key);
void native_transition_wait(CPU *cpu);
void native_transition_frame(CPU *cpu);
#endif
