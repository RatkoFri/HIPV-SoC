# cocotb testbench for the seg7 display peripheral (given to students).
#
# Copy this file and its Makefile into tb/unit/seg7/ of the HIPV
# repository and run `make` there. All five tests must pass.

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

from obi_master import obi_check_protocol, obi_read, obi_write

# register offsets, from the register map in the lab text
CONFIG = 0x00


def DIGIT(i):
    return 0x04 + 4 * i


# active-low segment patterns {G,F,E,D,C,B,A} for the hex digits 0 ... F
SEGS = [0x40, 0x79, 0x24, 0x30, 0x19, 0x12, 0x02, 0x78,
        0x00, 0x10, 0x08, 0x03, 0x46, 0x21, 0x06, 0x0E]

TICK = 40000          # GP_counter limit in SevSegDisplay: cycles per digit


async def start(dut):
    """Start a 100 MHz clock, drive the inputs idle and reset the DUT."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for sig in (dut.ObiReq, dut.ObiAddr, dut.ObiWe, dut.ObiBe, dut.ObiWdata):
        sig.value = 0
    dut.reset.value = 1
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.reset.value = 0
    await FallingEdge(dut.clk)


async def obi_read_moving_addr(dut, addr, other_addr):
    """Read addr, but put other_addr on the bus in the response phase.

    A crossbar may already drive the next address while the slave
    answers. A slave that selects the read data from the live ObiAddr
    instead of the captured AddrQ returns the wrong register here.
    """
    dut.ObiAddr.value = addr
    dut.ObiWe.value = 0
    dut.ObiBe.value = 0xF
    dut.ObiReq.value = 1
    await FallingEdge(dut.clk)
    await Timer(1, unit="ns")
    assert dut.ObiGnt.value, "no grant"
    await RisingEdge(dut.clk)            # address phase ends here
    dut.ObiReq.value = 0
    dut.ObiAddr.value = other_addr       # the bus moves on
    await FallingEdge(dut.clk)
    await Timer(1, unit="ns")
    assert dut.ObiRvalid.value, "no response one cycle after the grant"
    return int(dut.ObiRdata.value)


@cocotb.test()
async def test_readback(dut):
    """Every register reads back what was written; upper bits read 0."""
    await start(dut)
    await obi_write(dut, CONFIG, 0xFFFF_FFFF)
    assert await obi_read(dut, CONFIG) == 1, "CONFIG keeps only bit 0"
    for i in range(8):
        await obi_write(dut, DIGIT(i), 0xABCD_EF00 | (i + 3))
    for i in range(8):
        got = await obi_read(dut, DIGIT(i))
        assert got == (i + 3) & 0xF, f"DIGIT{i} read {got:#x}"
    assert await obi_read(dut, 0x24) == 0, "unused offset does not read 0"


@cocotb.test()
async def test_read_uses_captured_address(dut):
    """Read data comes from AddrQ, and ObiRdata is 0 without a read."""
    await start(dut)
    for i in range(8):
        await obi_write(dut, DIGIT(i), i + 1)
    got = await obi_read_moving_addr(dut, DIGIT(2), DIGIT(5))
    assert got == 3, f"read DIGIT2 returned {got:#x} (the live address was DIGIT5)"
    await FallingEdge(dut.clk)
    assert int(dut.ObiRdata.value) == 0, "ObiRdata not 0 without a read response"


@cocotb.test()
async def test_disabled_is_dark(dut):
    """With CONFIG=0 all anodes stay high (off)."""
    await start(dut)
    await obi_write(dut, DIGIT(0), 8)
    for _ in range(3 * TICK):
        await RisingEdge(dut.clk)
        assert int(dut.SegAnode.value) == 0xFF, "a digit is lit while disabled"


@cocotb.test()
async def test_display_scan(dut):
    """Enabled, all eight digits are lit in turn, each with its own value."""
    await start(dut)
    values = [1, 2, 3, 4, 5, 6, 7, 0xE]
    for i, v in enumerate(values):
        await obi_write(dut, DIGIT(i), v)
    await obi_write(dut, CONFIG, 1)
    seen = {}
    for _ in range(10 * TICK):
        await RisingEdge(dut.clk)
        an = int(dut.SegAnode.value)
        if an != 0xFF:
            assert bin(an ^ 0xFF).count("1") == 1, f"more than one anode low: {an:08b}"
            pos = (an ^ 0xFF).bit_length() - 1
            seen[pos] = int(dut.SegCathode.value)
        if len(seen) == 8:
            break
    assert len(seen) == 8, f"only digits {sorted(seen)} were lit"
    for pos, v in enumerate(values):
        assert seen[pos] == SEGS[v], \
            f"digit {pos} shows segments {seen[pos]:07b}, expected {SEGS[v]:07b} ({v:X})"


@cocotb.test()
async def test_obi_protocol(dut):
    """Back-to-back requests get one response each; no request, no response."""
    await start(dut)
    await obi_check_protocol(dut, CONFIG)
    await obi_check_protocol(dut, DIGIT(3))
