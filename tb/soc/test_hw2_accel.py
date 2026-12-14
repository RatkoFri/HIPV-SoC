# SoC-level test of the accelerometer program (homework 2, Task 2,
# Part B): runs sw/hw2/accel against a model of the ADXL362
# (tb/common/adxl362_model.py), started with `make run` in that
# directory.
#
# Checks:
#   - the identification line, and the error line when the sensor
#     answers with a wrong part ID
#   - measurement mode was selected before the axes were read
#   - the sample lines "X=.. Y=.. Z=..", in order, with negative values
#   - CSN stayed low for the whole of every transaction, and the three
#     axes were read in one transaction
#
# Environment (set by sw/rules.mk): UART_DIV, RUN_CYCLES.

import os
import re

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

from adxl362_model import Adxl362

UART_DIV = int(os.environ.get("UART_DIV", "48"))
RUN_CYCLES = int(os.environ.get("RUN_CYCLES", "4000000"))

SCRIPT = [(1, -2, 64), (-30, 17, 60), (0, 0, -64), (127, -128, 5)]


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


async def boot(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.Rx.value = 1
    dut.GpioIn.value = 0
    dut.SpiMiso.value = 0
    dut.reset.value = 1
    for _ in range(4):
        await RisingEdge(dut.clk)
    dut.reset.value = 0


async def run_until(dut, out, done):
    for _ in range(RUN_CYCLES // 1000):
        await ClockCycles(dut.clk, 1000)
        if done("".join(out)):
            break
    text = "".join(out)
    dut._log.info("UART output:\n%s", text)
    return text


def sample_lines(text):
    """The complete sample lines (a line still being printed is left out)."""
    complete = text.split("\n")[:-1]
    return [ln for ln in complete if ln.startswith("X=")]


@cocotb.test()
async def accel_samples(dut):
    """Identification line, then the scripted samples in order."""
    await boot(dut)
    model = Adxl362(dut, SCRIPT).start()
    out = []
    cocotb.start_soon(uart_monitor(dut, out))
    text = await run_until(dut, out,
                           lambda t: len(sample_lines(t)) > len(SCRIPT))

    lines = text.splitlines()
    assert lines, "the program printed nothing"
    assert re.fullmatch(r"ADXL362 ID: ad 1d f2", lines[0], re.IGNORECASE), \
        f"identification line is {lines[0]!r}"
    assert model.soft_resets >= 1, "the sensor was not soft-reset"
    assert model.measure_selected, "measurement mode was never selected"
    assert not model.errors, model.errors[0]
    assert not model.spi.errors, model.spi.errors[0]

    got = sample_lines(text)
    expected = [f"X={x} Y={y} Z={z}" for x, y, z in SCRIPT]
    assert got[:len(SCRIPT)] == expected, \
        f"sample lines {got[:len(SCRIPT)]}, expected {expected}"
    # after the script the last sample repeats
    assert all(ln == expected[-1] for ln in got[len(SCRIPT):])
    assert model.samples_read >= len(got)


@cocotb.test()
async def accel_wrong_id(dut):
    """A wrong part ID gives the error line and no samples."""
    await boot(dut)
    model = Adxl362(dut, SCRIPT, ids=(0xAD, 0x1D, 0xF3)).start()
    out = []
    cocotb.start_soon(uart_monitor(dut, out))
    text = await run_until(dut, out, lambda t: "\n" in t)
    await ClockCycles(dut.clk, 30 * UART_DIV * 10)   # nothing may follow
    text = "".join(out)
    assert text.startswith("ADXL362 ID: ERROR\n"), f"output is {text!r}"
    assert not sample_lines(text), "samples printed after a failed init"
    assert not model.measure_selected, "measurement mode selected after a failed init"
    assert not model.errors, model.errors[0]
