# cocotb testbench for the spi master (homework 2, Task 2, Part A).
#
# Register map:
#   0x00 DIV     bits 15:0, reset 24; SCLK changes every DIV+1 cycles
#   0x04 CS      bit 0: 1 drives CSN low
#   0x08 DATA    write: into the one-word TX buffer, sent as soon as
#                the engine is idle (a waiting byte is replaced);
#                read: the one-word RX buffer, the byte received in the
#                last finished transfer; the read clears RX_AVAIL
#   0x0C STATUS  bit 0 BUSY (transfer running or byte waiting),
#                bit 1 RX_AVAIL (received byte not read yet)
# Pins: Sclk, Mosi, Miso, Csn. Mode 0, 8 bits, MSB first.
#
# Cycle numbering in the timing tests: cycle 0 is the address phase of
# the write to DATA. The byte is in the TX buffer in cycle 1 and the
# transfer runs in cycles 2 ... 16*T+1, T = DIV+1. BUSY is high in
# cycles 1 ... 16*T+1.

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ClockCycles, Timer

from obi_master import obi_check_protocol, obi_read, obi_write
from spi_slave import SpiSlave

DIV, CS, DATA, STATUS = 0x00, 0x04, 0x08, 0x0C
BUSY, RX_AVAIL = 1 << 0, 1 << 1
DIV_RESET = 24


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for sig in (dut.ObiReq, dut.ObiAddr, dut.ObiWe, dut.ObiBe, dut.ObiWdata):
        sig.value = 0
    dut.Miso.value = 0
    dut.reset.value = 1
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.reset.value = 0
    await FallingEdge(dut.clk)


async def wait_idle(dut, timeout=100000):
    for _ in range(timeout):
        if not (await obi_read(dut, STATUS)) & BUSY:
            return
    raise AssertionError("BUSY never fell")


async def transfer(dut, byte):
    """Send one byte, wait for the end, return the byte received."""
    await obi_write(dut, DATA, byte)
    await wait_idle(dut)
    return await obi_read(dut, DATA)


async def bus_sequence(dut, reqs):
    """Issue one request per cycle, back to back, from a falling edge.

    reqs is a list of (addr, data) for writes or (addr, None) for reads.
    Request i has its address phase in cycle i and its response in
    cycle i+1. Returns the read data of every request (0 for writes).
    """
    resp = []
    dut.ObiReq.value = 1
    dut.ObiBe.value = 0xF
    for addr, data in reqs:
        dut.ObiAddr.value = addr
        dut.ObiWe.value = int(data is not None)
        dut.ObiWdata.value = data or 0
        await RisingEdge(dut.clk)                 # accepted
        await FallingEdge(dut.clk)
        await Timer(1, unit="ns")
        assert dut.ObiRvalid.value, "no response one cycle after the request"
        resp.append(int(dut.ObiRdata.value))
    dut.ObiReq.value = 0
    dut.ObiWe.value = 0
    return resp


async def sample_pins(dut, ncycles):
    """(Sclk, Mosi) in the middle of each of the next ncycles cycles."""
    out = []
    for _ in range(ncycles):
        await FallingEdge(dut.clk)
        await Timer(1, unit="ns")
        out.append((int(dut.Sclk.value), int(dut.Mosi.value)))
    return out


def new_slave(dut, **kw):
    return SpiSlave(dut.Sclk, dut.Mosi, dut.Miso, dut.Csn, **kw).start()


# ---------------------------------------------------------------------

@cocotb.test()
async def test_registers(dut):
    """Reset values, read-back of DIV and CS, unused bits read as 0."""
    await start(dut)
    assert await obi_read(dut, DIV) == DIV_RESET, "DIV reset value"
    assert await obi_read(dut, CS) == 0, "CS reset value"
    assert await obi_read(dut, DATA) == 0, "DATA reset value"
    assert await obi_read(dut, STATUS) == 0, "STATUS reset value"
    await obi_write(dut, DIV, 0xFFFF_FFFF)
    assert await obi_read(dut, DIV) == 0xFFFF, "DIV keeps bits 15:0"
    await obi_write(dut, DIV, 0x0000_1234)
    assert await obi_read(dut, DIV) == 0x1234
    await obi_write(dut, DIV, 0)
    assert await obi_read(dut, DIV) == 0
    await obi_write(dut, CS, 0xFFFF_FFFE)
    assert await obi_read(dut, CS) == 0, "CS keeps bit 0 only"
    await obi_write(dut, CS, 0xFFFF_FFFF)
    assert await obi_read(dut, CS) == 1
    await obi_write(dut, STATUS, 0xFFFF_FFFF)            # read-only
    assert await obi_read(dut, STATUS) == 0
    for off in (0x10, 0x14, 0x7C):
        assert await obi_read(dut, off) == 0, f"unused offset {off:#x}"
    await obi_check_protocol(dut, STATUS)


@cocotb.test()
async def test_cs(dut):
    """CSN follows the CS register and nothing else."""
    await start(dut)
    assert dut.Csn.value == 1, "CSN low after reset"
    await obi_write(dut, CS, 1)
    assert dut.Csn.value == 0
    await obi_write(dut, DIV, 2)
    await transfer(dut, 0x5A)
    assert dut.Csn.value == 0, "a transfer changed CSN"
    await obi_write(dut, CS, 0)
    assert dut.Csn.value == 1
    await transfer(dut, 0xA5)
    assert dut.Csn.value == 1, "a transfer changed CSN"


@cocotb.test()
async def test_idle(dut):
    """SCLK is low and BUSY is 0 when idle, before and after a transfer."""
    await start(dut)
    pins = await sample_pins(dut, 100)
    assert all(s == 0 for s, _ in pins), "SCLK not low after reset"
    assert not (await obi_read(dut, STATUS)) & BUSY
    await obi_write(dut, DIV, 1)
    await transfer(dut, 0xFF)
    pins = await sample_pins(dut, 100)
    assert all(s == 0 for s, _ in pins), "SCLK not low after a transfer"
    assert await obi_read(dut, STATUS) == 0, "transfer() read DATA: STATUS must be 0"


@cocotb.test()
async def test_transfer_all_bytes(dut):
    """All 256 values go out MSB first on MOSI, as the slave samples them."""
    await start(dut)
    await obi_write(dut, CS, 1)
    slave = new_slave(dut)
    await obi_write(dut, DIV, 2)
    for v in range(256):
        await transfer(dut, v)
    await obi_write(dut, CS, 0)
    assert slave.received == list(range(256)), \
        f"first mismatch at {next(i for i, r in enumerate(slave.received) if r != i)}"
    assert not slave.errors, slave.errors
    slave.stop()


@cocotb.test()
async def test_receive(dut):
    """Random bytes from the slave are received correctly, at several DIV."""
    await start(dut)
    rng = random.Random(7)
    slave = new_slave(dut)
    for div in (0, 1, 2, 3, 7, DIV_RESET):
        await obi_write(dut, DIV, div)
        data = [rng.getrandbits(8) for _ in range(32)]
        slave.tx_queue.extend(data)       # the slave sends them from CSN low
        await obi_write(dut, CS, 1)
        got = [await transfer(dut, 0) for _ in data]
        await obi_write(dut, CS, 0)
        assert got == data, f"DIV={div}: received {got}, sent {data}"
        # the RX buffer keeps the last byte until the next transfer ends
        assert await obi_read(dut, DATA) == data[-1]
    assert not slave.errors, slave.errors
    slave.stop()


@cocotb.test()
async def test_clock_period(dut):
    """SCLK low for T, high for T, eight times; MOSI holds each bit for 2T."""
    await start(dut)
    for div in (0, 1, 2, 5, 24):
        t = div + 1
        await obi_write(dut, DIV, div)
        byte = 0xB4 ^ div
        sampler = cocotb.start_soon(sample_pins(dut, 16 * t + 4))
        await bus_sequence(dut, [(DATA, byte)])
        pins = await sampler
        sclk = [s for s, _ in pins]
        mosi = [m for _, m in pins]
        # samples start in cycle 1, while the byte is in the TX buffer
        expect = [0] + ([0] * t + [1] * t) * 8 + [0] * 3
        assert sclk == expect, f"DIV={div}: SCLK per cycle {sclk}"
        for bit in range(8):
            period = mosi[1 + 2 * t * bit: 1 + 2 * t * (bit + 1)]
            want = (byte >> (7 - bit)) & 1
            assert period == [want] * (2 * t), \
                f"DIV={div}: bit {7 - bit} on MOSI is {period}, expected {want}"
        await wait_idle(dut)


@cocotb.test()
async def test_busy_timing(dut):
    """BUSY is high for exactly 16*(DIV+1)+1 cycles; RX_AVAIL rises as it falls."""
    await start(dut)
    for div in (0, 1, 3, 24):
        t = div + 1
        await obi_write(dut, DIV, div)
        # write in cycle 0, then read STATUS in every cycle; the read in
        # cycle j answers in cycle j+1
        n = 16 * t + 3
        resp = await bus_sequence(dut, [(DATA, 0x3C)] + [(STATUS, None)] * n)
        status = resp[1:]                          # cycles 2, 3, ...
        busy_cycles = [j + 2 for j, s in enumerate(status) if s & BUSY]
        assert busy_cycles == list(range(2, 16 * t + 2)), \
            f"DIV={div}: BUSY in cycles {busy_cycles[:3]}...{busy_cycles[-3:]}, " \
            f"expected 2...{16 * t + 1} (and cycle 1, the write's response)"
        for j, s in enumerate(status):
            cycle = j + 2
            want_avail = cycle > 16 * t + 1
            assert bool(s & RX_AVAIL) == want_avail, \
                f"DIV={div}: RX_AVAIL={bool(s & RX_AVAIL)} in cycle {cycle}"
        await obi_read(dut, DATA)


@cocotb.test()
async def test_rx_buffer(dut):
    """RX_AVAIL is set by a finished transfer and cleared only by a read of DATA."""
    await start(dut)
    slave = new_slave(dut)
    await obi_write(dut, DIV, 1)
    slave.tx_queue.extend([0x5A, 0xC6])
    await obi_write(dut, CS, 1)
    await obi_write(dut, DATA, 0x00)
    await wait_idle(dut)
    for _ in range(3):                    # reading STATUS changes nothing
        assert await obi_read(dut, STATUS) == RX_AVAIL
    assert await obi_read(dut, DATA) == 0x5A
    assert await obi_read(dut, STATUS) == 0, "a read of DATA did not clear RX_AVAIL"
    assert await obi_read(dut, DATA) == 0x5A, "the buffer keeps the last byte"
    # a byte that is not read is replaced by the next one
    await obi_write(dut, DATA, 0x00)
    await wait_idle(dut)
    assert await obi_read(dut, STATUS) == RX_AVAIL
    await obi_write(dut, CS, 0)
    assert await obi_read(dut, DATA) == 0xC6
    assert not slave.errors, slave.errors
    slave.stop()


@cocotb.test()
async def test_write_while_busy(dut):
    """A write during a transfer waits in the TX buffer; a later write replaces it."""
    await start(dut)
    await obi_write(dut, CS, 1)
    slave = new_slave(dut)
    for div in (0, 2):
        t = div + 1
        await obi_write(dut, DIV, div)
        slave.received.clear()
        # writes in cycle 1 (as the engine takes 0xA5), in the middle
        # and in the last cycle of the transfer: only the last is sent
        reqs = [(DATA, 0xA5)] + [(STATUS, None)] * (16 * t + 2)
        reqs[1] = (DATA, 0x11)
        reqs[8 * t] = (DATA, 0x22)
        reqs[16 * t + 1] = (DATA, 0x33)
        sampler = cocotb.start_soon(sample_pins(dut, 16 * t + 2))
        await bus_sequence(dut, reqs)
        pins = await sampler
        await wait_idle(dut)
        assert slave.received == [0xA5, 0x33], \
            f"DIV={div}: slave received {[hex(b) for b in slave.received]}"
        mosi = [m for _, m in pins]
        for bit in range(8):
            want = (0xA5 >> (7 - bit)) & 1
            assert mosi[1 + 2 * t * bit: 1 + 2 * t * (bit + 1)] == [want] * (2 * t), \
                f"DIV={div}: MOSI changed by a write during the transfer"
        await obi_read(dut, DATA)
    await obi_write(dut, CS, 0)
    slave.stop()


@cocotb.test()
async def test_back_to_back(dut):
    """A byte written during a transfer starts one idle cycle after it ends."""
    await start(dut)
    slave = new_slave(dut)
    for div in (0, 1, 4):
        t = div + 1
        await obi_write(dut, DIV, div)
        slave.received.clear()
        slave.tx_queue.extend([0x81, 0x7E])
        await obi_write(dut, CS, 1)
        reqs = [(DATA, 0xC3), (STATUS, None), (DATA, 0x3C)]
        reqs += [(STATUS, None)] * (32 * t + 4)
        sampler = cocotb.start_soon(sample_pins(dut, 32 * t + 4))
        resp = await bus_sequence(dut, reqs)
        pins = await sampler
        # BUSY without a gap: first transfer, the waiting byte, second.
        # Request j answers in cycle j+1; only the STATUS reads count.
        reads = [(j + 1, s) for j, s in enumerate(resp) if reqs[j][1] is None]
        busy = [c for c, s in reads if s & BUSY]
        assert busy == [c for c, _ in reads if c <= 32 * t + 2], \
            f"DIV={div}: BUSY in cycles {busy[:3]}...{busy[-3:]}"
        # SCLK from cycle 1: the byte in the TX buffer, a transfer, one
        # idle cycle, the next transfer
        one = ([0] * t + [1] * t) * 8
        sclk = [s for s, _ in pins]
        assert sclk[:32 * t + 3] == [0] + one + [0] + one + [0], f"DIV={div}: SCLK {sclk}"
        await wait_idle(dut)
        assert slave.received == [0xC3, 0x3C], \
            f"DIV={div}: slave received {[hex(b) for b in slave.received]}"
        # the first received byte was not read, so the second replaced it
        assert await obi_read(dut, DATA) == 0x7E
        await obi_write(dut, CS, 0)
    slave.stop()


@cocotb.test()
async def test_async_miso(dut):
    """MISO changes at times unrelated to the clock; the bytes are still right."""
    await start(dut)
    rng = random.Random(11)
    for delay in (0.3, 3.7, 6.1, 9.9):
        slave = new_slave(dut, miso_delay=delay)
        for div in (0, 1, 2, 5, DIV_RESET):
            await obi_write(dut, DIV, div)
            data = [rng.getrandbits(8) for _ in range(16)]
            slave.tx_queue.extend(data)
            await obi_write(dut, CS, 1)
            got = [await transfer(dut, 0) for _ in data]
            await obi_write(dut, CS, 0)
            assert got == data, f"delay={delay} ns, DIV={div}: received {got}, sent {data}"
        slave.stop()
