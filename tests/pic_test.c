#include "pic.h"
#include <stdio.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"PIC failed line %d\n",__LINE__);return 1;}}while(0)
int main(void){
 CHECK(native_pic_mask()==0xb8);CHECK(native_pic_can_deliver(0));CHECK(!native_pic_can_deliver(7));
 native_pic_set_mask(0x38);CHECK(native_pic_can_deliver(7));
 native_pic_begin(7);CHECK(!native_pic_can_deliver(7));CHECK(native_pic_can_deliver(0));
 native_pic_begin(0);CHECK(!native_pic_can_deliver(0));CHECK(!native_pic_can_deliver(7));
 native_pic_eoi(0x20);CHECK(native_pic_can_deliver(0));CHECK(!native_pic_can_deliver(7));
 native_pic_eoi(0x67);CHECK(native_pic_can_deliver(7));
 native_pic_set_mask(0xff);CHECK(!native_pic_can_deliver(0));CHECK(!native_pic_can_deliver(7));
 CHECK(!native_pic_can_deliver(8));puts("ok: PIC masks, priority, and EOI");return 0;
}
