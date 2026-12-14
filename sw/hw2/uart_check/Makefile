# uart_check: self-checking program for homework 2, Task 1 (UART FIFOs).
#
#   make            build build/uart_check.hex
#   make run        run it on the SoC testbench (tb/soc/test_hw2_uart.py),
#                   which also sends the burst of characters it asks for
#
# On the board: make APP=hw2/uart_check all, from the repository root.

PROG = uart_check
SRCS = main.c

RUN_MODULE  = test_hw2_uart
RUN_CYCLES ?= 16000000

include ../../rules.mk
