# cocotb unit testbench for the seg7 peripheral.
# Lives in tb/unit/seg7/ of the HIPV repository; run `make` there.

# repository root, three levels up from tb/unit/seg7/
TOPLEVEL_DIR := $(abspath ../../..)

# the HDL module under test, and the Python file with the tests (no .py)
TOPLEVEL = seg7
MODULE   = test_seg7

# every source the module needs, lower-level modules first
VERILOG_SOURCES = $(TOPLEVEL_DIR)/config/periph.vlt \
                  $(TOPLEVEL_DIR)/rtl/generic/flopenr.sv \
                  $(TOPLEVEL_DIR)/rtl/periph/sevseg_display.sv \
                  $(TOPLEVEL_DIR)/rtl/periph/seg7.sv

# shared settings: Verilator, -Wall, WAVES=1, PYTHONPATH for tb/common
include $(TOPLEVEL_DIR)/tb/common/Makefile.include
