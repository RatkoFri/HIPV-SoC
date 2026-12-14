# SoC-level test of the SPI master (homework 2, Task 2, Part A): runs
# sw/hw2/spi_check, started with `make run` in that directory.
#
# MOSI is connected to MISO, so every byte the program sends comes
# back. The program checks the bytes itself and prints PASS or FAIL;
# the testbench also checks the pins: SCLK low while CSN is high.
#
# Environment (set by sw/rules.mk): UART_DIV, RUN_CYCLES.

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

UART_DIV = int(os.environ.get("UART_DIV", "48"))
RUN_CYCLES = int(os.environ.get("RUN_CYCLES", "3000000"))

REQUIRED = [
    "reset DIV = 24: PASS",
    "reset CS = 0: PASS",
    "reset STATUS = 0: PASS",
    "spi_init(1 MHz) DIV: PASS",
    "spi_cs(1): PASS",
    "spi_cs(0): PASS",
    "BUSY during a transfer: PASS",
    "RX_AVAIL after a transfer: PASS",
    "DATA after a transfer: PASS",
    "read of DATA clears RX_AVAIL: PASS",
    "loopback at 1 MHz: PASS",
    "loopback at DIV 0: PASS",
    "spi_check: PASS",
]


async def uart_monitor(dut, out):
    while True:
        while dut.Tx.value == 1:
            await RisingEdge(dut.clk)
        await ClockCycles(dut.clk, UART_DIV // 2)
        byte = 0
        for i in range(8):
            await ClockCycles(dut.clk, UART_DIV)
            byte |= int(dut.Tx.value) << i
        await ClockCycles(dut.clk, UART_DIV)
        out.append(chr(byte))


async def loopback(dut):
    """MISO follows MOSI, like a wire between the two pins."""
    while True:
        dut.SpiMiso.value = dut.SpiMosi.value
        await dut.SpiMosi.value_change


async def pin_check(dut, problems):
    """Note any SCLK pulse while the slave is not selected."""
    while True:
        await RisingEdge(dut.SpiSclk)
        if dut.SpiCsn.value == 1:
            problems.append("SCLK pulse while CSN was high")


@cocotb.test()
async def spi_check(dut):
    """Run spi_check with MOSI looped back to MISO."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.Rx.value = 1
    dut.GpioIn.value = 0
    dut.SpiMiso.value = 0
    dut.reset.value = 1
    for _ in range(4):
        await RisingEdge(dut.clk)
    dut.reset.value = 0

    out = []
    problems = []
    cocotb.start_soon(uart_monitor(dut, out))
    cocotb.start_soon(loopback(dut))
    cocotb.start_soon(pin_check(dut, problems))
    for _ in range(RUN_CYCLES // 1000):
        await ClockCycles(dut.clk, 1000)
        text = "".join(out)
        if "spi_check: PASS\n" in text or "spi_check: FAIL\n" in text:
            break

    text = "".join(out)
    dut._log.info("UART output:\n%s", text)
    for line in REQUIRED:
        assert line in text, f"missing {line!r}"
    assert not problems, problems[0]
    assert dut.SpiCsn.value == 1, "CSN still low at the end"
    assert dut.SpiSclk.value == 0, "SCLK not low at the end"
