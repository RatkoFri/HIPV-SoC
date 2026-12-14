# accel: read the ADXL362 accelerometer (homework 2, Task 2, Part B).
#
#   make            board build, build/accel.hex (real delays)
#   make run        simulation against tb/common/adxl362_model.py
#                   (tb/soc/test_hw2_accel.py). Built separately in
#                   build-sim/ with -DHW2_SIM, which shortens the waits
#                   so the run takes seconds, not minutes.
#
# On the board: make APP=hw2/accel all, from the repository root, and
# open a serial terminal at 19200 baud.

PROG = accel
SRCS = main.c

RUN_MODULE  = test_hw2_accel
RUN_CYCLES ?= 4000000

ifneq ($(filter run,$(MAKECMDGOALS)),)
BUILD = build-sim
endif

include ../../rules.mk

ifneq ($(filter run,$(MAKECMDGOALS)),)
CFLAGS += -DHW2_SIM
endif
