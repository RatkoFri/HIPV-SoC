/*
 * spi_check — self-check of the SPI master (homework 2, Task 2, Part A).
 *
 * The testbench connects MOSI to MISO, so every byte sent must come
 * back. The program checks the reset values of the registers, sends
 * every byte value at the default and at a fast clock, and checks the
 * BUSY and RX_AVAIL flags around a transfer.
 *
 * Every check prints a line ending in PASS or FAIL.
 */

#include "bsp.h"

static int failures;

static void result(const char *what, int ok)
{
    uart_puts(what);
    uart_puts(ok ? ": PASS\n" : ": FAIL\n");
    if (!ok)
        failures++;
}

/* send all 256 values, return the number of wrong answers */
static uint32_t loopback_all(void)
{
    uint32_t errors = 0;

    spi_cs(1);
    for (uint32_t v = 0; v < 256u; v++)
        if (spi_transfer((uint8_t)v) != v)
            errors++;
    spi_cs(0);
    return errors;
}

int main(void)
{
    uart_init(BAUD);
    uart_puts("spi_check\n");

    /* ---- reset values ------------------------------------------- */
    result("reset DIV = 24", SPI_DIV == 24u);
    result("reset CS = 0", SPI_CS == 0u);
    result("reset STATUS = 0", SPI_STATUS == 0u);

    /* ---- the driver --------------------------------------------- */
    spi_init(1000000u);                         /* 1 MHz */
    result("spi_init(1 MHz) DIV", SPI_DIV == CPU_HZ / 2000000u - 1u);
    spi_cs(1);
    result("spi_cs(1)", SPI_CS == 1u);
    spi_cs(0);
    result("spi_cs(0)", SPI_CS == 0u);

    /* ---- flags around one transfer ------------------------------ */
    spi_cs(1);
    SPI_DATA = 0xA5u;
    uint32_t during = SPI_STATUS;
    while (SPI_STATUS & SPI_STATUS_BUSY)
        ;
    uint32_t after = SPI_STATUS;
    spi_cs(0);
    result("BUSY during a transfer", (during & SPI_STATUS_BUSY) != 0u);
    result("RX_AVAIL after a transfer", after == SPI_STATUS_RX_AVAIL);
    result("DATA after a transfer", SPI_DATA == 0xA5u);
    result("read of DATA clears RX_AVAIL", SPI_STATUS == 0u);

    /* ---- every byte value, at two clock speeds ------------------ */
    uint32_t errors = loopback_all();
    uart_puts("loopback at 1 MHz: ");
    print_udec(errors);
    uart_puts(" errors\n");
    result("loopback at 1 MHz", errors == 0u);

    SPI_DIV = 0u;                               /* fastest SCLK: f_clk / 2 */
    errors = loopback_all();
    uart_puts("loopback at DIV 0: ");
    print_udec(errors);
    uart_puts(" errors\n");
    result("loopback at DIV 0", errors == 0u);

    uart_puts(failures ? "spi_check: FAIL\n" : "spi_check: PASS\n");
    return 0;
}
