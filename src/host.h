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
#endif

