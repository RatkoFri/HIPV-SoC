# spi_check: self-checking program for homework 2, Task 2, Part A.
#
#   make run        run it on the SoC testbench (tb/soc/test_hw2_spi.py),
#                   which connects MOSI to MISO
#
# On the board, MISO comes from the accelerometer, not from MOSI, so
# the loopback checks fail there; use sw/hw2/accel on the board.

PROG = spi_check
SRCS = main.c

RUN_MODULE  = test_hw2_spi
RUN_CYCLES ?= 3000000
# a fast UART keeps the simulation short; the program is not meant for
# the board (see above)
BAUD        = 115200

include ../../rules.mk
