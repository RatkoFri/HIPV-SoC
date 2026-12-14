/*
 * accel.h — driver for the ADXL362 accelerometer on the Nexys A7,
 * built on the SPI master (spi_cs, spi_transfer in bsp.h).
 *
 * Every access is one SPI transaction: CSN low, a command byte, a
 * register address, then data bytes, CSN high. The sensor increments
 * the address by itself, so a burst read returns consecutive registers.
 */

#ifndef ACCEL_H
#define ACCEL_H

#include <stdint.h>

/* commands */
#define ADXL362_CMD_WRITE   0x0Au
#define ADXL362_CMD_READ    0x0Bu

/* registers */
#define ADXL362_DEVID_AD    0x00u   /* reads 0xAD */
#define ADXL362_DEVID_MST   0x01u   /* reads 0x1D */
#define ADXL362_PARTID      0x02u   /* reads 0xF2 */
#define ADXL362_XDATA       0x08u   /* signed 8-bit, about 16 mg per unit */
#define ADXL362_YDATA       0x09u
#define ADXL362_ZDATA       0x0Au
#define ADXL362_SOFT_RESET  0x1Fu   /* write 0x52 to reset */
#define ADXL362_POWER_CTL   0x2Du   /* bits 1:0 = 10: measurement mode */

#define ADXL362_RESET_KEY   0x52u
#define ADXL362_MEASURE     0x02u

/* identification bytes */
#define ADXL362_ID_AD       0xADu
#define ADXL362_ID_MST      0x1Du
#define ADXL362_ID_PART     0xF2u

uint8_t accel_read_reg(uint8_t reg);
void    accel_write_reg(uint8_t reg, uint8_t value);
void    accel_read_burst(uint8_t reg, uint8_t *buf, uint32_t n);
int     accel_init(void);                         /* 0 on success, -1 on a wrong ID */
void    accel_read_xyz(int8_t *x, int8_t *y, int8_t *z);

#endif /* ACCEL_H */
