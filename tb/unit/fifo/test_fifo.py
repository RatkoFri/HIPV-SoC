# cocotb testbench for the fifo module (homework 2, Task 1).
#
# Ports: clk, reset, Push, Din, Pop, Dout, Empty, Full, Level.
# First-word fall-through: Dout is the oldest entry whenever Empty is 0.
#
# The parameters come from the Makefile (WIDTH, DEPTH), through the
# environment, so the same tests run for any size:
#   make                       16 x 8, the size the UART uses
#   make DEPTH=4 SIM_BUILD=sim_build_d4

import os
import random
from collections import deque

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

WIDTH = int(os.environ.get("FIFO_WIDTH", "8"))
DEPTH = int(os.environ.get("FIFO_DEPTH", "16"))
MASK = (1 << WIDTH) - 1


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.Push.value = 0
    dut.Pop.value = 0
    dut.Din.value = 0
    dut.reset.value = 1
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.reset.value = 0
    await FallingEdge(dut.clk)


async def step(dut, push=False, din=0, pop=False):
    """Drive Push/Pop for one clock edge, starting from a falling edge.

    Returns the Dout seen just before the edge, which is the entry a
    pop in this cycle removes.
    """
    dut.Push.value = int(push)
    dut.Din.value = din & MASK
    dut.Pop.value = int(pop)
    await Timer(1, unit="ns")
    dout = int(dut.Dout.value)
    await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.Push.value = 0
    dut.Pop.value = 0
    return dout


def check(dut, model, where=""):
    """Compare the flags, Level and Dout with the Python model."""
    n = len(model)
    assert int(dut.Level.value) == n, \
        f"{where}: Level={int(dut.Level.value)}, expected {n}"
    assert int(dut.Empty.value) == (n == 0), \
        f"{where}: Empty={int(dut.Empty.value)} with {n} entries"
    assert int(dut.Full.value) == (n == DEPTH), \
        f"{where}: Full={int(dut.Full.value)} with {n} entries"
    if n:
        assert int(dut.Dout.value) == model[0], \
            f"{where}: Dout={int(dut.Dout.value):#x}, oldest entry is {model[0]:#x}"


@cocotb.test()
async def test_basic(dut):
    """Reset state, fill to Full in order, then drain in the same order."""
    await start(dut)
    model = deque()
    check(dut, model, "after reset")

    values = [(0xA5 + 37 * i) & MASK for i in range(DEPTH)]
    for i, v in enumerate(values):
        await step(dut, push=True, din=v)
        model.append(v)
        check(dut, model, f"after push {i}")

    for i in range(DEPTH):
        got = await step(dut, pop=True)
        assert got == model.popleft(), f"pop {i}: wrong order"
        check(dut, model, f"after pop {i}")

    # the pointers have wrapped once: a second round must work too
    for v in values[:3]:
        await step(dut, push=True, din=v)
        model.append(v)
    check(dut, model, "second round")


@cocotb.test()
async def test_corner_cases(dut):
    """The corner cases of the specification."""
    await start(dut)
    model = deque()

    # Pop while Empty is ignored
    await step(dut, pop=True)
    check(dut, model, "pop on empty")

    # Push and Pop on an empty FIFO: stored, pop ignored
    await step(dut, push=True, din=0x11, pop=True)
    model.append(0x11)
    check(dut, model, "push+pop on empty")

    # Push and Pop with 1 < n < DEPTH: Level unchanged, order kept
    await step(dut, push=True, din=0x22)
    model.append(0x22)
    got = await step(dut, push=True, din=0x33, pop=True)
    assert got == model.popleft()
    model.append(0x33)
    check(dut, model, "push+pop in the middle")

    # fill up
    while len(model) < DEPTH:
        v = (0x40 + len(model)) & MASK
        await step(dut, push=True, din=v)
        model.append(v)
    check(dut, model, "full")

    # Push while Full is ignored
    await step(dut, push=True, din=0x5A)
    check(dut, model, "push on full")

    # Push while Full is ignored even if Pop is high: only the pop happens
    got = await step(dut, push=True, din=0x6B, pop=True)
    assert got == model.popleft()
    check(dut, model, "push+pop on full")
    assert 0x6B not in model

    # reset empties a FIFO that holds data
    dut.reset.value = 1
    await RisingEdge(dut.clk)
    dut.reset.value = 0
    await FallingEdge(dut.clk)
    model.clear()
    check(dut, model, "after reset with data")


@cocotb.test()
async def test_random(dut):
    """Thousands of random pushes and pops against a Python queue."""
    await start(dut)
    rng = random.Random(2026)
    model = deque()
    for cycle in range(5000):
        # vary the bias so the FIFO spends time full, empty and between
        bias = 0.7 if (cycle // 500) % 2 == 0 else 0.3
        push = rng.random() < bias
        pop = rng.random() < 1 - bias
        din = rng.getrandbits(WIDTH)
        # what the FIFO must do depends on its state before the edge
        was_empty = len(model) == 0
        was_full = len(model) == DEPTH
        got = await step(dut, push, din, pop)
        if pop and not was_empty:
            assert got == model[0], f"cycle {cycle}: Dout {got:#x}, expected {model[0]:#x}"
            model.popleft()
        if push and not was_full:
            model.append(din)
        check(dut, model, f"cycle {cycle}")
