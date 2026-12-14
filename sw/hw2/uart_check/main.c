/*
 * uart_check — self-check of the UART with FIFOs (homework 2, Task 1).
 *
 * 1. Benchmark: prints a line of 16 and a line of 40 characters, once
 *    with the old uart_putc (wait until the TX FIFO is empty) and once
 *    with the BSP's uart_putc, and reports how many cycles each took.
 *    The numbers go into the report.
 * 2. TX FIFO: queues 16 characters with no waiting at all, and checks
 *    that none was dropped.
 * 3. RX FIFO: asks the other side to send 16 characters, stays busy
 *    long enough for all of them to arrive, and only then reads them.
 *    In simulation the testbench sends them; on the board, paste
 *    exactly 16 characters into the terminal within a second.
 *
 * Every check prints a line ending in PASS or FAIL.
 */

#include "bsp.h"

#define BURST_LEN   16

/* one UART frame (10 bits) in clock cycles */
#define FRAME_CYCLES  (10u * (CPU_HZ / BAUD))

static const char line16[] = "16 characters!\r\n";
static const char line40[] = "A line of exactly forty characters ....\n";

/* the characters the testbench sends; must match test_hw2_uart.py */
static const char burst[] = "HIPV FIFO burst!";

static int failures;

static void result(const char *what, int ok)
{
    uart_puts(what);
    uart_puts(ok ? ": PASS\n" : ": FAIL\n");
    if (!ok)
        failures++;
}

/* uart_putc as it was for the single-buffer UART */
static void uart_putc_old(char c)
{
    while (!(UART_STATUS & UART_STATUS_TX_EMPTY))
        ;
    UART_TX = (uint8_t)c;
}

/* wait until the last character has left the pin */
static void uart_drain(void)
{
    while (!(UART_STATUS & UART_STATUS_TX_EMPTY))
        ;
    delay_cycles(FRAME_CYCLES + FRAME_CYCLES / 2u);
}

static uint32_t time_line(const char *s, int old)
{
    uart_drain();
    uint64_t t0 = timer_get();
    while (*s) {
        if (old)
            uart_putc_old(*s++);
        else
            uart_putc(*s++);
    }
    uint64_t t1 = timer_get();
    return (uint32_t)(t1 - t0);
}

static void report(const char *name, uint32_t old_cycles, uint32_t new_cycles)
{
    uart_drain();
    uart_puts(name);
    uart_puts(": old uart_putc ");
    print_udec(old_cycles);
    uart_puts(" cycles, new uart_putc ");
    print_udec(new_cycles);
    uart_puts(" cycles\n");
}

int main(void)
{
    uart_init(BAUD);
    timer_start();
    uart_puts("uart_check\n");

    /* ---- 1. benchmark ------------------------------------------- */
    uint32_t old16 = time_line(line16, 1);
    uint32_t new16 = time_line(line16, 0);
    uint32_t old40 = time_line(line40, 1);
    uint32_t new40 = time_line(line40, 0);
    report("bench 16", old16, new16);
    report("bench 40", old40, new40);
    /* 16 characters fit in the FIFO: queuing them takes no frame time */
    result("bench 16 queued without waiting", new16 < FRAME_CYCLES);
    /* 40 characters: the first 17 go at once, the rest at line speed */
    result("bench 40 faster than the old uart_putc", new40 < old40);

    /* ---- 2. TX FIFO: 16 writes with no waiting ------------------ */
    uart_drain();
    UART_STATUS = UART_STATUS_TX_OVERFLOW;           /* clear */
    for (int i = 0; i < BURST_LEN - 1; i++)
        UART_TX = (uint8_t)('a' + i);
    UART_TX = '\n';
    result("tx burst no overflow", !(UART_STATUS & UART_STATUS_TX_OVERFLOW));

    /* ---- 3. RX FIFO: a burst that arrives while we are busy ----- */
    UART_STATUS = UART_STATUS_RX_OVERRUN;            /* clear */
    while (uart_rx_ready())                          /* discard old input */
        (void)UART_RX;
    uart_puts("rx: send 16\n");
    uart_drain();
    /* busy: the testbench sends 16 frames back to back meanwhile */
    delay_cycles(20u * FRAME_CYCLES);

    uint32_t level = UART_LEVEL_RX(UART_LEVEL);
    char got[BURST_LEN + 1];
    int n = 0;
    while (uart_rx_ready() && n < BURST_LEN)
        got[n++] = (char)(UART_RX & 0xFFu);
    got[n] = '\0';

    uart_puts("rx level ");
    print_udec(level);
    uart_puts(", received \"");
    uart_puts(got);
    uart_puts("\"\n");

    int same = (n == BURST_LEN);
    for (int i = 0; same && i < BURST_LEN; i++)
        same = (got[i] == burst[i]);
    result("rx burst level", level == BURST_LEN);
    result("rx burst data", same);
    result("rx burst no overrun", !(UART_STATUS & UART_STATUS_RX_OVERRUN));

    uart_puts(failures ? "uart_check: FAIL\n" : "uart_check: PASS\n");
    return 0;
}
