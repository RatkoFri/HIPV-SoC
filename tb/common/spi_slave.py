# SPI slave model, mode 0 (CPOL = 0, CPHA = 0), 8 bits, MSB first.
#
# Watches the pins of an SPI master, not the clock of the SoC, the way
# a real slave would:
#   - CSN falling edge: a transaction starts, the first byte to send is
#     put on MISO (bit 7), so it is valid before the first SCLK edge
#   - SCLK rising edge: MOSI is sampled
#   - SCLK falling edge: MISO moves to the next bit; after the eighth
#     bit the byte is complete and the next one is put on MISO
#   - CSN rising edge: the transaction ends
#
# What the slave sends is decided by `respond(rx_bytes)`, called with
# the bytes received so far in this transaction; it returns the next
# byte to send. The default answers with bytes from `tx_queue`, and 0
# when the queue is empty.
#
# `miso_delay` (ns) delays every MISO change after the SCLK edge. A
# value that is not a multiple of the clock period moves MISO at a time
# unrelated to the SoC clock, like a real device.
#
# Every finished transaction is appended to `transactions` as a list of
# (mosi_byte, miso_byte) pairs.
#
# Usage in a test:
#   slave = SpiSlave(dut.Sclk, dut.Mosi, dut.Miso, dut.Csn)
#   slave.tx_queue.extend([0x12, 0x34])
#   slave.start()
#   ...
#   slave.transactions, slave.received

from collections import deque

import cocotb
from cocotb.triggers import Timer


class SpiSlave:
    def __init__(self, sclk, mosi, miso, csn, respond=None, miso_delay=0,
                 always_selected=False):
        self.sclk = sclk
        self.mosi = mosi
        self.miso = miso
        self.csn = csn
        self.respond = respond or self._from_queue
        self.miso_delay = miso_delay
        self.always_selected = always_selected   # ignore CSN (unit tests)
        self.tx_queue = deque()
        self.transactions = []      # list of [(mosi, miso), ...]
        self.received = []          # every MOSI byte, across transactions
        self.errors = []            # protocol problems seen on the pins
        self._tasks = []

    def _from_queue(self, rx_bytes):
        return self.tx_queue.popleft() if self.tx_queue else 0

    def start(self):
        self.miso.value = 0
        if self.selected():
            self._begin()
        self._tasks = [cocotb.start_soon(self._watch_sclk())]
        if not self.always_selected:
            self._tasks.append(cocotb.start_soon(self._watch_csn()))
        return self

    def stop(self):
        for t in self._tasks:
            t.cancel()
        self._tasks = []

    def selected(self):
        return self.always_selected or int(self.csn.value) == 0

    async def _drive(self, bit):
        if self.miso_delay:
            await Timer(self.miso_delay, unit="ns")
        self.miso.value = bit

    def _begin(self):
        self.rx = []                # bytes received in this transaction
        self.pairs = []
        self.shift_in = 0
        self.nbits = 0
        self.tx_byte = self.respond(self.rx) & 0xFF
        cocotb.start_soon(self._drive((self.tx_byte >> 7) & 1))

    def _end(self):
        if self.nbits:
            self.errors.append(f"transaction ended after {self.nbits} bits of a byte")
        if self.pairs:
            self.transactions.append(self.pairs)

    async def _watch_csn(self):
        while True:
            await self.csn.value_change
            if int(self.csn.value) == 0:
                if int(self.sclk.value):
                    self.errors.append("CSN fell while SCLK was high")
                self._begin()
            else:
                self._end()

    async def _watch_sclk(self):
        while True:
            await self.sclk.value_change
            if not self.selected():
                continue
            if int(self.sclk.value):                       # rising: sample
                self.shift_in = ((self.shift_in << 1) |
                                 int(self.mosi.value)) & 0xFF
                self.nbits += 1
            else:                                          # falling: shift
                if self.nbits == 8:
                    self.rx.append(self.shift_in)
                    self.received.append(self.shift_in)
                    self.pairs.append((self.shift_in, self.tx_byte))
                    self.nbits = 0
                    self.shift_in = 0
                    self.tx_byte = self.respond(self.rx) & 0xFF
                cocotb.start_soon(self._drive(
                    (self.tx_byte >> (7 - self.nbits)) & 1))
