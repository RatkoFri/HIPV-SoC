TOPLEVEL_DIR := $(abspath ../../..)

TOPLEVEL = fifo
MODULE   = test_fifo
VERILOG_SOURCES = $(TOPLEVEL_DIR)/config/periph.vlt \
                  $(TOPLEVEL_DIR)/rtl/generic/flopenr.sv \
                  $(TOPLEVEL_DIR)/rtl/generic/adder.sv \
                  $(TOPLEVEL_DIR)/rtl/generic/counter.sv \
                  $(TOPLEVEL_DIR)/rtl/periph/fifo.sv

# FIFO parameters; the tests read them from the environment.
#   make DEPTH=4 WIDTH=12 SIM_BUILD=sim_build_d4
WIDTH ?= 8
DEPTH ?= 16
COMPILE_ARGS += -GWIDTH=$(WIDTH) -GDEPTH=$(DEPTH)
export FIFO_WIDTH := $(WIDTH)
export FIFO_DEPTH := $(DEPTH)

include $(TOPLEVEL_DIR)/tb/common/Makefile.include
