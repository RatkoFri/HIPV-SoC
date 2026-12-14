/*
 * accel.c — ADXL362 accelerometer driver (homework 2, Task 2, Part B).
 *
 * Built on spi_cs and spi_transfer from the BSP. See accel.h for the
 * commands and registers.
 */

#include "bsp.h"
#include "accel.h"

/* Waits in accel_init. A simulation build (-DHW2_SIM, set by
 * `make run` in sw/hw2/accel) shortens them, so that the run takes
 * seconds instead of minutes. The board build uses the real values. */
#ifdef HW2_SIM
#define ACCEL_RESET_WAIT    (CPU_HZ / 10000u)   /* 0.1 ms */
#define ACCEL_START_WAIT    (CPU_HZ / 10000u)   /* 0.1 ms */
#else
#define ACCEL_RESET_WAIT    (CPU_HZ / 1000u)    /* 1 ms   */
#define ACCEL_START_WAIT    (CPU_HZ / 10u)      /* 100 ms */
#endif

/* HW2 Task 2: read one register. */
uint8_t accel_read_reg(uint8_t reg)
{
    (void)reg;
    return 0;
}

/* HW2 Task 2: write one register. */
void accel_write_reg(uint8_t reg, uint8_t value)
{
    (void)reg;
    (void)value;
}

/* HW2 Task 2: read n consecutive registers in ONE transaction. */
void accel_read_burst(uint8_t reg, uint8_t *buf, uint32_t n)
{
    (void)reg;
    (void)buf;
    (void)n;
}

/* HW2 Task 2: soft reset, wait ACCEL_RESET_WAIT, check the three ID
 * registers (return -1 if they are wrong), select measurement mode,
 * wait ACCEL_START_WAIT, return 0. */
int accel_init(void)
{
    return -1;
}

/* HW2 Task 2: the three axes with one accel_read_burst. */
void accel_read_xyz(int8_t *x, int8_t *y, int8_t *z)
{
    *x = 0;
    *y = 0;
    *z = 0;
}
