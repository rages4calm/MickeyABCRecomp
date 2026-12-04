#ifndef MICKEY_WIDE_H
#define MICKEY_WIDE_H
#include "recomp/cpu.h"
#define WIDE_WIDTH 426
#define WIDE_INDOOR_WIDTH 392
#define WIDE_INDOOR_HEIGHT 184
#define ROOM_WIDTH 576
#define ROOM_HEIGHT 368
void wide_use_room_art(const uint8_t *pixels);
int wide_load_room_art(const char *path);
void wide_asset(CPU *cpu,const char *name,uint32_t address,uint32_t size);
void wide_observe(CPU *cpu);
int wide_compose(uint16_t page,const uint32_t *classic,const uint32_t *palette,uint32_t *out);
int wide_scene_active(void);
int wide_width(void);
int wide_height(void);
#endif
