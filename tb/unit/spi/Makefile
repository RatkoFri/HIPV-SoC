TOPLEVEL_DIR := $(abspath ../../..)

TOPLEVEL = spi
MODULE   = test_spi
VERILOG_SOURCES = $(TOPLEVEL_DIR)/config/periph.vlt \
                  $(TOPLEVEL_DIR)/rtl/generic/flopenr.sv \
                  $(TOPLEVEL_DIR)/rtl/generic/mux2.sv \
                  $(TOPLEVEL_DIR)/rtl/generic/adder.sv \
                  $(TOPLEVEL_DIR)/rtl/generic/counter.sv \
                  $(TOPLEVEL_DIR)/rtl/periph/spi.sv

include $(TOPLEVEL_DIR)/tb/common/Makefile.include
