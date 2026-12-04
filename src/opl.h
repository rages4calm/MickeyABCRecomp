#ifndef MICKEY_OPL_H
#define MICKEY_OPL_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
void opl_init(void);
void opl_port_write(uint16_t port,uint8_t value);
uint8_t opl_port_read(uint16_t port);
void opl_mix(int16_t *out,unsigned frames,int rate,int volume_percent);
#ifdef __cplusplus
}
#endif
#endif
