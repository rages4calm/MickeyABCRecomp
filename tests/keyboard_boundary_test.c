#include "recomp/dos_compat.h"
#include <stdlib.h>

static DosState dos;
static unsigned delivered, consumed;
static uint8_t arriving;
unsigned long g_last_enter;

/* The DOS service pumps events inside AH=01. Force the letter to arrive on
 * the first check made by the drain, after the ordinary sample saw nothing. */
static void arrive_on_poll(void *context, void *state, const void *cpu)
{
    (void)context;
    (void)cpu;
    if (arriving) {
        keyboard_push(&((DosState *)state)->keyboard, 0x23, arriving);
        arriving = 0;
        delivered++;
    }
}

static int available(CPU *cpu)
{
    cpu->ah = 1;
    bios_int16(cpu);
    return !zf(cpu);
}

static uint16_t read_key(CPU *cpu)
{
    cpu->ah = 0;
    bios_int16(cpu);
    return cpu->ax;
}

static void caller(CPU *cpu, uint16_t seg, uint16_t offset)
{
    mem_write16(cpu, cpu->ss, cpu->sp, offset);
    mem_write16(cpu, cpu->ss, (uint16_t)(cpu->sp + 2), seg);
}

/* AH=01/AH=00 loop of the original far procedure 1811:07BB. */
static void drain(CPU *cpu)
{
    for (unsigned i = 0; available(cpu); i++) {
        if (i == 32) abort();
        read_key(cpu);
    }
}

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)

int main(void)
{
    static CPU cpu;
    cpu.mem = calloc(1, MEM_SIZE);
    CHECK(cpu.mem);
    dos_init(&dos, &cpu, ".");
    dos.poll_events = arrive_on_poll;
    cpu.cs = 0x1811;
    cpu.ss = 0x2cfc;
    cpu.bp = 0x680;
    cpu.sp = 0x650;

    const char *letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
    for (unsigned i = 0; letters[i]; i++) {
        caller(&cpu, 0x1811, 0x076a); /* 026A:2C8A's ordinary input wrapper */
        CHECK(!available(&cpu));
        arriving = (uint8_t)letters[i];
        caller(&cpu, 0x026a, 0x2e25);
        drain(&cpu);
        CHECK(delivered == i + 1 && consumed == i);
        caller(&cpu, 0x1811, 0x076a);
        CHECK(available(&cpu));
        CHECK(read_key(&cpu) == (0x2300u | (uint8_t)letters[i]));
        CHECK(!available(&cpu) && consumed == i + 1);
    }

    /* Every other far-call return address for 1811:07BB in the shaded
     * release, plus the same idle caller when it is leaving the prompt. */
    static const struct { uint16_t cs, ip, leaving; } flushes[] = {
        {0x0110, 0x0a6f, 0}, {0x0110, 0x0ab5, 0}, {0x0110, 0x0cd7, 0},
        {0x0110, 0x0e70, 0}, {0x026a, 0x0caa, 0}, {0x026a, 0x2c14, 0},
        {0x026a, 0x2d0d, 0}, {0x0629, 0x27d1, 0}, {0x094a, 0x08ba, 0},
        {0x094a, 0x09f1, 0}, {0x094a, 0x1932, 0}, {0x094a, 0x1d35, 0},
        {0x1e1d, 0x2a5e, 0}, {0x1e1d, 0x2a66, 0}, {0x1e1d, 0x2a6f, 0},
        {0x026a, 0x2e25, 1}
    };
    unsigned flush_count = sizeof flushes / sizeof *flushes;
    for (unsigned i = 0; i < flush_count; i++) {
        mem_write16(&cpu, cpu.ss, (uint16_t)(cpu.bp - 2), flushes[i].leaving);
        caller(&cpu, flushes[i].cs, flushes[i].ip);
        arriving = 'H';
        drain(&cpu);
        CHECK(!keyboard_available(&dos.keyboard));
    }
    CHECK(consumed == 52 + flush_count);
    mem_write16(&cpu, cpu.ss, (uint16_t)(cpu.bp - 2), 0);
    caller(&cpu, 0x026a, 0x2e25);
    keyboard_push(&dos.keyboard, 0x39, ' ');
    keyboard_push(&dos.keyboard, 0x11, 'w');
    drain(&cpu);
    CHECK(consumed == 53 + flush_count);
    caller(&cpu, 0x1811, 0x076a);
    CHECK(available(&cpu) && read_key(&cpu) == 0x1177 && !available(&cpu));
    puts("52 late letters preserved once each; other flushes, nonletters, and FIFO order verified");
    free(cpu.mem);
    return 0;
}

/* This BIOS fixture never starts SDL or accesses peripherals. Any accidental
 * use of one of the unrelated DOS service callbacks is a test failure. */
void native_key_consumed(uint16_t key) { (void)key; consumed++; }
unsigned native_uptime(void) { return 0; }
void native_pic_eoi(uint8_t v) { (void)v; abort(); }
void native_pic_set_mask(uint8_t v) { (void)v; abort(); }
uint8_t native_pic_mask(void) { abort(); }
void recomp_tick_now(void) { abort(); }
void opl_port_write(uint16_t p, uint8_t v) { (void)p; (void)v; abort(); }
uint8_t opl_port_read(uint16_t p) { (void)p; abort(); }
int sb_write(uint16_t p, uint8_t v) { (void)p; (void)v; abort(); }
int sb_read(uint16_t p, uint8_t *v) { (void)p; (void)v; abort(); }
