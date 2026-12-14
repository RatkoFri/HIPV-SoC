/*
 * accel — print the acceleration measured by the ADXL362 on the
 * Nexys A7 (homework 2, Task 2, Part B).
 *
 * Output:
 *   ADXL362 ID: ad 1d f2          (or ADXL362 ID: ERROR, then stop;
 *                                 print_hex8 prints lower case)
 *   X=1 Y=-2 Z=64                 twice a second
 */

#include "bsp.h"
#include "accel.h"

/* time between two samples; shorter in a simulation build */
#ifdef HW2_SIM
#define SAMPLE_PERIOD  (CPU_HZ / 200u)     /* 5 ms */
#else
#define SAMPLE_PERIOD  (CPU_HZ / 2u)       /* 0.5 s */
#endif

int main(void)
{
    uart_init(BAUD);
    timer_start();

    /* HW2 Task 2: initialize the SPI master and the sensor, print the
     * identification line (or the error line, and stop), then print
     * the three axes every SAMPLE_PERIOD, in exactly the format above.
     * Use print_hex8 and print_dec. */

    for (;;)
        ;
}
