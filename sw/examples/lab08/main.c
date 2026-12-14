/*
 * lab08 - show the seconds since start-up on the seven-segment display.
 *
 * The file has two parts:
 *   - a small driver for the display peripheral at 0x2000_3000
 *     (register macros and seg7_* functions), and
 *   - the application in main(), which uses only the driver functions.
 */

#include "bsp.h"

/* ------------------------------------------------------------------ */
/* seven-segment display driver                                       */
/* ------------------------------------------------------------------ */

#define SEG7_CONFIG      REG32(SEG7_BASE + 0x00)
#define SEG7_DIGIT(i)    REG32(SEG7_BASE + 0x04 + 4u * (i))   /* i = 0 ... 7 */

#define SEG7_NUM_DIGITS  8

/* Turn the display on (on != 0) or off (on == 0). */
static void seg7_enable(int on)
{
    SEG7_CONFIG = on ? 1u : 0u;
}

/* Show a number as eight hex digits. Given, as an example of how to
 * walk over the digit registers: DIGIT0 is the rightmost digit, so
 * the lowest nibble goes there.                                       */
static void seg7_show_hex(uint32_t value)
{
    for (int i = 0; i < SEG7_NUM_DIGITS; i++) {
        SEG7_DIGIT(i) = value & 0xFu;
        value >>= 4;
    }
}

/* Show a number as eight decimal digits, with leading zeros. */
static void seg7_show_dec(uint32_t value)
{
    for (int i = 0; i < SEG7_NUM_DIGITS; i++) {
        SEG7_DIGIT(i) = value % 10u;
        value /= 10u;
    }
}

/* ------------------------------------------------------------------ */
/* application                                                        */
/* ------------------------------------------------------------------ */

/* One second in clock cycles. For a quick simulation run, temporarily
 * set it to a small value such as 300000 (6 ms of simulated time).    */
#define SECOND  CPU_HZ

int main(void)
{
    uart_init(BAUD);
    timer_start();

    seg7_enable(1);

    /* bring-up: a known pattern shows that the digits are in order */
    seg7_show_hex(0x12345678u);
    uart_puts("seg7 test pattern 12345678\n");
    delay_cycles(SECOND);

    uint32_t seconds = 0;

    while (1) {
        seg7_show_dec(seconds);

        uart_puts("seconds = ");
        print_udec(seconds);
        uart_putc('\n');

        /* wait for the next whole second of the free-running timer,
         * so the time spent printing does not add up */
        while (timer_get() / SECOND == seconds)
            ;
        seconds = (uint32_t)(timer_get() / SECOND);
    }

    return 0;
}
