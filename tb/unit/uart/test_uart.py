# cocotb testbench for the uart peripheral with TX and RX FIFOs
# (homework 2, Task 1).
#
# Register map:
#   0x00 CONF, 0x04 SPEED (clk cycles per bit),
#   0x08 TX      write pushes into the TX FIFO, read returns 0
#   0x0C RX      read pops the RX FIFO (0 if empty)
#   0x10 STATUS  bit 0 TX_EMPTY, 1 RX_AVAIL, 2 TX_FULL, 3 RX_FULL,
#                bit 4 RX_OVERRUN, 5 TX_OVERFLOW (sticky, write 1 to clear)
#   0x14 LEVEL   bits 4:0 TX level, bits 20:16 RX level
#
# The host side of the serial line is modelled by tx_monitor (decodes
# the Tx pin) and rx_send (drives frames onto the Rx pin).

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ClockCycles, Timer

from obi_master import obi_check_protocol, obi_read, obi_write

CONF, SPEED, TX, RX, STATUS, LEVEL = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14
TX_EMPTY, RX_AVAIL, TX_FULL, RX_FULL, RX_OVERRUN, TX_OVERFLOW = \
    1 << 0, 1 << 1, 1 << 2, 1 << 3, 1 << 4, 1 << 5
DEPTH = 16
LIMIT = 16  # clk cycles per bit; must be a multiple of 16 for the receiver


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for sig in (dut.ObiReq, dut.ObiAddr, dut.ObiWe, dut.ObiBe, dut.ObiWdata):
        sig.value = 0
    dut.Rx.value = 1                    # UART line idles high
    dut.reset.value = 1
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.reset.value = 0
    await FallingEdge(dut.clk)


async def tx_monitor(dut, frames, nframes=1, limit=LIMIT):
    """Decode 8N1 frames from the Tx pin by mid-bit sampling."""
    for _ in range(nframes):
        while dut.Tx.value == 1:        # wait for a start bit
            await RisingEdge(dut.clk)
        await ClockCycles(dut.clk, limit // 2)   # middle of start bit
        assert dut.Tx.value == 0, "start bit not low at mid-bit"
        byte = 0
        for i in range(8):              # LSB first
            await ClockCycles(dut.clk, limit)
            byte |= int(dut.Tx.value) << i
        await ClockCycles(dut.clk, limit)        # stop bit
        assert dut.Tx.value == 1, "stop bit not high"
        frames.append(byte)


async def rx_send(dut, byte, limit=LIMIT):
    """Drive one 8N1 frame onto the Rx pin, LSB first."""
    for bit in [0] + [(byte >> i) & 1 for i in range(8)] + [1]:
        dut.Rx.value = bit
        await ClockCycles(dut.clk, limit)


async def wait_status(dut, mask, value, timeout=400):
    """Poll STATUS until (STATUS & mask) == value."""
    for _ in range(timeout):
        status = await obi_read(dut, STATUS)
        if status & mask == value:
            return status
    raise AssertionError(f"STATUS & {mask:#x} never became {value:#x}")


def tx_level(level):
    return level & 0x1F


def rx_level(level):
    return (level >> 16) & 0x1F


# ---------------------------------------------------------------------
# basic behaviour, unchanged from the single-buffer UART
# ---------------------------------------------------------------------

@cocotb.test()
async def test_register_access(dut):
    """CONF and SPEED read back; STATUS, LEVEL, TX and RX after reset."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    assert await obi_read(dut, SPEED) == LIMIT
    await obi_write(dut, CONF, 0x1)
    assert await obi_read(dut, CONF) == 0x1
    assert await obi_read(dut, STATUS) == TX_EMPTY, "STATUS after reset"
    assert await obi_read(dut, LEVEL) == 0, "LEVEL after reset"
    assert await obi_read(dut, TX) == 0, "TX does not read as 0"
    assert await obi_read(dut, RX) == 0, "RX of an empty FIFO does not read 0"
    assert await obi_read(dut, 0x18) == 0, "unused offset does not read 0"


@cocotb.test()
async def test_transmit_frame(dut):
    """A write to TX produces one correct 8N1 frame on the Tx pin."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    frames = []
    mon = cocotb.start_soon(tx_monitor(dut, frames, nframes=1))
    await obi_write(dut, TX, 0x55)
    await ClockCycles(dut.clk, LIMIT * 12)
    assert frames == [0x55], f"frames={[hex(f) for f in frames]}"
    mon.cancel()


@cocotb.test()
async def test_loopback(dut):
    """Tx looped to Rx: the receiver delivers the byte and STATUS shows it."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)

    async def loop():
        while True:
            await RisingEdge(dut.clk)
            dut.Rx.value = dut.Tx.value

    lp = cocotb.start_soon(loop())
    await obi_write(dut, TX, 0x96)
    await wait_status(dut, RX_AVAIL, RX_AVAIL)
    got = await obi_read(dut, RX)
    assert got == 0x96, f"received {got:#04x}, sent 0x96"
    status = await obi_read(dut, STATUS)
    assert status & RX_AVAIL == 0, "rx-available flag did not clear"
    lp.cancel()


@cocotb.test()
async def test_obi_protocol(dut):
    """Back-to-back requests get one response each; no request, no response."""
    await start(dut)
    await obi_check_protocol(dut, STATUS)


@cocotb.test()
async def test_programmable_speed(dut):
    """The bit time follows SPEED, in both directions."""
    await start(dut)
    for limit, byte in ((16, 0x3C), (48, 0xA5)):
        await obi_write(dut, SPEED, limit)
        frames = []
        mon = cocotb.start_soon(tx_monitor(dut, frames, 1, limit))
        await obi_write(dut, TX, byte)
        await ClockCycles(dut.clk, limit * 12)
        assert frames == [byte], \
            f"limit={limit}: frames={[hex(f) for f in frames]}, wrote {byte:#04x}"
        mon.cancel()
        await rx_send(dut, byte ^ 0xFF, limit)
        assert await obi_read(dut, RX) == byte ^ 0xFF, f"limit={limit}: rx"


# ---------------------------------------------------------------------
# FIFOs
# ---------------------------------------------------------------------

@cocotb.test()
async def test_tx_burst(dut):
    """16 writes to TX without waiting: all 16 appear in order on the pin."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    data = [(0x30 + 7 * i) & 0xFF for i in range(DEPTH)]
    frames = []
    mon = cocotb.start_soon(tx_monitor(dut, frames, nframes=DEPTH))
    for b in data:
        await obi_write(dut, TX, b)
    level = await obi_read(dut, LEVEL)
    # the first byte has already moved into the transmitter
    assert tx_level(level) == DEPTH - 1, f"TX level {tx_level(level)} after the burst"
    status = await obi_read(dut, STATUS)
    assert status & (TX_EMPTY | TX_OVERFLOW) == 0, f"STATUS={status:#x} after the burst"
    await ClockCycles(dut.clk, LIMIT * 10 * (DEPTH + 1))
    assert frames == data, f"frames={[hex(f) for f in frames]}"
    assert await obi_read(dut, LEVEL) == 0
    assert await obi_read(dut, STATUS) & TX_EMPTY
    mon.cancel()


@cocotb.test()
async def test_tx_overflow(dut):
    """With the FIFO full, the next write is dropped and sets TX_OVERFLOW.

    The first byte is written alone and taken by the transmitter. Then
    16 writes fill the FIFO, and the 17th of them is dropped. The flag
    is sticky: it survives reads and a write of 0, and a write of 1
    clears it.
    """
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    frames = []
    mon = cocotb.start_soon(tx_monitor(dut, frames, nframes=DEPTH + 2))
    await obi_write(dut, TX, 0xF0)
    await wait_status(dut, TX_EMPTY, TX_EMPTY)          # now in the transmitter
    data = [0x41 + i for i in range(DEPTH)]
    for b in data:
        await obi_write(dut, TX, b)
    status = await obi_read(dut, STATUS)
    assert status & TX_FULL, f"TX_FULL not set, STATUS={status:#x}"
    assert not status & TX_OVERFLOW, "TX_OVERFLOW set before any byte was dropped"
    assert tx_level(await obi_read(dut, LEVEL)) == DEPTH

    await obi_write(dut, TX, 0xEE)                      # dropped
    status = await obi_read(dut, STATUS)
    assert status & TX_OVERFLOW, f"TX_OVERFLOW not set, STATUS={status:#x}"
    assert tx_level(await obi_read(dut, LEVEL)) == DEPTH

    await obi_write(dut, STATUS, 0)                     # write 0: no effect
    assert await obi_read(dut, STATUS) & TX_OVERFLOW, "flag cleared by writing 0"
    await ClockCycles(dut.clk, LIMIT * 10 * (DEPTH + 2))
    assert await obi_read(dut, STATUS) & TX_OVERFLOW, "flag is not sticky"
    assert frames == [0xF0] + data, f"frames={[hex(f) for f in frames]}"

    await obi_write(dut, STATUS, TX_OVERFLOW)           # write 1: clear
    assert not await obi_read(dut, STATUS) & TX_OVERFLOW, "flag not cleared"
    mon.cancel()


@cocotb.test()
async def test_rx_burst(dut):
    """16 frames back to back, read later: all there, in order."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    data = [(0xC3 + 11 * i) & 0xFF for i in range(DEPTH)]
    for b in data:
        await rx_send(dut, b)
    await ClockCycles(dut.clk, LIMIT * 4)
    status = await obi_read(dut, STATUS)
    assert status & (RX_AVAIL | RX_FULL) == (RX_AVAIL | RX_FULL), f"STATUS={status:#x}"
    assert not status & RX_OVERRUN, "RX_OVERRUN without an overrun"
    assert rx_level(await obi_read(dut, LEVEL)) == DEPTH
    got = [await obi_read(dut, RX) for _ in range(DEPTH)]
    assert got == data, f"read {[hex(g) for g in got]}"
    assert await obi_read(dut, STATUS) & (RX_AVAIL | RX_FULL) == 0
    assert await obi_read(dut, LEVEL) == 0


@cocotb.test()
async def test_rx_overrun(dut):
    """A 17th frame sets RX_OVERRUN; the first 16 bytes are intact."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    data = [0x80 | i for i in range(DEPTH)]
    for b in data + [0x7F]:
        await rx_send(dut, b)
    await ClockCycles(dut.clk, LIMIT * 4)
    status = await obi_read(dut, STATUS)
    assert status & RX_OVERRUN, f"RX_OVERRUN not set, STATUS={status:#x}"
    got = [await obi_read(dut, RX) for _ in range(DEPTH)]
    assert got == data, f"read {[hex(g) for g in got]}"
    assert await obi_read(dut, RX) == 0, "the dropped byte was stored"
    assert await obi_read(dut, STATUS) & RX_OVERRUN, "flag is not sticky"
    await obi_write(dut, STATUS, RX_OVERRUN)
    assert not await obi_read(dut, STATUS) & RX_OVERRUN, "flag not cleared"
    # the FIFO works normally afterwards
    await rx_send(dut, 0x5A)
    assert await obi_read(dut, RX) == 0x5A


async def read_every_cycle(dut, addr, ncycles):
    """Back-to-back reads, one accepted per cycle; returns all the data."""
    dut.ObiAddr.value = addr
    dut.ObiWe.value = 0
    dut.ObiBe.value = 0xF
    dut.ObiReq.value = 1
    data = []
    for _ in range(ncycles):
        await FallingEdge(dut.clk)
        await Timer(1, unit="ns")
        if dut.ObiRvalid.value:
            data.append(int(dut.ObiRdata.value))
    dut.ObiReq.value = 0
    await FallingEdge(dut.clk)
    await Timer(1, unit="ns")
    if dut.ObiRvalid.value:
        data.append(int(dut.ObiRdata.value))
    return data


@cocotb.test()
async def test_read_empty(dut):
    """Reads of an empty RX return 0 and do not disturb a byte that arrives.

    RX is read in every cycle while a frame comes in, so one of the
    reads falls exactly on the cycle in which the byte is stored. The
    byte must be returned exactly once.
    """
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)

    # reads in every cycle while the frame arrives
    for byte in (0xA7, 0x01, 0xFF):
        reader = cocotb.start_soon(read_every_cycle(dut, RX, LIMIT * 12))
        await rx_send(dut, byte)
        data = await reader
        nonzero = [d for d in data if d]
        assert nonzero == [byte], f"byte {byte:#x}: reads returned {[hex(d) for d in nonzero]}"
        assert await obi_read(dut, LEVEL) == 0, "a byte was left in the FIFO"

    # a single read, placed at every cycle around the moment the byte
    # is stored; a second read later collects the byte if the first
    # one was too early
    byte = 0x6D
    for delay in range(9 * LIMIT, 11 * LIMIT):
        sender = cocotb.start_soon(rx_send(dut, byte))
        await ClockCycles(dut.clk, delay)
        first = await obi_read(dut, RX)
        await sender
        await ClockCycles(dut.clk, LIMIT)
        second = await obi_read(dut, RX)
        got = [d for d in (first, second) if d]
        assert got == [byte], \
            f"read {delay} cycles into the frame: reads returned {hex(first)}, {hex(second)}"
        assert await obi_read(dut, LEVEL) == 0, f"delay {delay}: a byte was left in the FIFO"


@cocotb.test()
async def test_status_compat(dut):
    """Bits 0 and 1 of STATUS behave as before."""
    await start(dut)
    await obi_write(dut, SPEED, LIMIT)
    status = await obi_read(dut, STATUS)
    assert status & (TX_EMPTY | RX_AVAIL) == TX_EMPTY
    # two bytes: the second waits in the FIFO while the first is sent
    await obi_write(dut, TX, 0x12)
    await obi_write(dut, TX, 0x34)
    assert await obi_read(dut, STATUS) & TX_EMPTY == 0, "TX_EMPTY with a byte waiting"
    await wait_status(dut, TX_EMPTY, TX_EMPTY)
    # one received byte sets RX_AVAIL, reading it clears it
    await rx_send(dut, 0x9C)
    assert await obi_read(dut, STATUS) & RX_AVAIL
    assert await obi_read(dut, RX) == 0x9C
    assert await obi_read(dut, STATUS) & RX_AVAIL == 0
