#ifndef MICKEY_PIC_H
#define MICKEY_PIC_H
#include <stdint.h>
uint8_t native_pic_mask(void);
void native_pic_set_mask(uint8_t mask);
void native_pic_eoi(uint8_t command);
int native_pic_can_deliver(unsigned irq);
void native_pic_begin(unsigned irq);
#endif
