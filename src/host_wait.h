#ifndef MICKEY_HOST_WAIT_H
#define MICKEY_HOST_WAIT_H
void host_wait_init(void);
void host_wait_ms(unsigned milliseconds);
void host_wait_close(void);
int host_wait_precise(void);
#endif
