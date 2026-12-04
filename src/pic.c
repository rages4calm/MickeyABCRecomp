// Master 8259 boundary: interrupt masks, fixed priority, and EOI.
#include "pic.h"
static uint8_t service,mask=0xb8;
uint8_t native_pic_mask(void){return mask;}
void native_pic_set_mask(uint8_t value){mask=value;}
int native_pic_can_deliver(unsigned irq){
    return irq<8&&!(mask&(1u<<irq))&&!(service&((1u<<(irq+1))-1));
}
void native_pic_begin(unsigned irq){if(irq<8)service|=(uint8_t)(1u<<irq);}
void native_pic_eoi(uint8_t command){
    if(!(command&0x20))return;
    if(command&0x40)service&=(uint8_t)~(1u<<(command&7));
    else for(unsigned n=0;n<8;n++)if(service&(1u<<n)){service&=(uint8_t)~(1u<<n);break;}
}
