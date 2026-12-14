# SoC-level test of the UART FIFOs (homework 2, Task 1): runs
# sw/hw2/uart_check, started with `make run` in that directory.
#
# The testbench decodes the Tx pin. When the program prints
# "rx: send 16", it sends 16 frames back to back on Rx, while the
# program is busy and does not read them. The program checks
# everything itself and prints PASS or FAIL for each check.
#
# Environment (set by sw/rules.mk): UART_DIV, RUN_CYCLES.

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

UART_DIV = int(os.environ.get("UART_DIV", "48"))
RUN_CYCLES = int(os.environ.get("RUN_CYCLES", "16000000"))

TRIGGER = "rx: send 16\n"
BURST = "HIPV FIFO burst!"          # must match sw/hw2/uart_check/main.c

REQUIRED = [
    "bench 16 queued without waiting: PASS",
    "bench 40 faster than the old uart_putc: PASS",
    "tx burst no overflow: PASS",
    "rx burst level: PASS",
    "rx burst data: PASS",
    "rx burst no overrun: PASS",
    "uart_check: PASS",
]


async def uart_monitor(dut, out):
    """Decode 8N1 frames off Tx forever, appending characters to out."""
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


async def uart_send(dut, text):
    """Frames back to back on Rx: no idle time between them."""
    for ch in text:
        byte = ord(ch)
        for bit in [0] + [(byte >> i) & 1 for i in range(8)] + [1]:
            dut.Rx.value = bit
            await ClockCycles(dut.clk, UART_DIV)


@cocotb.test()
async def uart_check(dut):
    """Run uart_check, answer its request for a burst, check its verdicts."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.Rx.value = 1
    dut.GpioIn.value = 0
    dut.SpiMiso.value = 0
    dut.reset.value = 1
    for _ in range(4):
        await RisingEdge(dut.clk)
    dut.reset.value = 0

    out = []
    cocotb.start_soon(uart_monitor(dut, out))
    sent = False
    for _ in range(RUN_CYCLES // 1000):
        await ClockCycles(dut.clk, 1000)
        text = "".join(out)
        if not sent and TRIGGER in text:
            cocotb.start_soon(uart_send(dut, BURST))
            sent = True
        if "uart_check: PASS\n" in text or "uart_check: FAIL\n" in text:
            break

    text = "".join(out)
    dut._log.info("UART output:\n%s", text)
    assert sent, "the program never asked for the burst"
    for line in REQUIRED:
        assert line in text, f"missing {line!r}"
