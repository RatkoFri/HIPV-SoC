# Model of the ADXL362 accelerometer on its SPI pins, for the
# simulation of sw/hw2/accel (homework 2, Task 2, Part B).
#
# Built on spi_slave.SpiSlave (mode 0). What it implements:
#   - command 0x0B read, 0x0A write; the register address follows
#   - the address increases by one for every data byte (bursts)
#   - DEVID_AD 0xAD, DEVID_MST 0x1D, PARTID 0xF2 (changeable, to test
#     the error path of the driver)
#   - SOFT_RESET: writing 0x52 returns to standby
#   - POWER_CTL: bits 1:0 = 10 select measurement mode
#   - XDATA, YDATA, ZDATA: 0 in standby; in measurement mode, the
#     current sample of `script`, a list of (x, y, z) in signed 8-bit.
#     The sample advances after every transaction that read any axis,
#     and the last one repeats when the script runs out.
#   - other registers read as 0 and ignore writes
# Bytes returned during the command and the address are 0.
#
# Protocol problems are collected in `errors`: an unknown command, a
# transaction that ends in the middle of a byte or before its address,
# or a read of the axes that is split over several transactions.

from spi_slave import SpiSlave

CMD_WRITE, CMD_READ = 0x0A, 0x0B
DEVID_AD, DEVID_MST, PARTID = 0x00, 0x01, 0x02
XDATA, YDATA, ZDATA = 0x08, 0x09, 0x0A
SOFT_RESET, POWER_CTL = 0x1F, 0x2D
AXES = (XDATA, YDATA, ZDATA)


class Adxl362:
    def __init__(self, dut, script, ids=(0xAD, 0x1D, 0xF2), miso_delay=3.3):
        self.script = list(script)
        self.ids = ids
        self.sample = 0                 # index into script
        self.measuring = False
        self.measure_selected = False   # POWER_CTL measurement mode was written
        self.soft_resets = 0
        self.samples_read = 0           # transactions that read all three axes
        self.errors = []
        self.spi = SpiSlave(dut.SpiSclk, dut.SpiMosi, dut.SpiMiso, dut.SpiCsn,
                            respond=self._respond, miso_delay=miso_delay)
        self.spi._end = self._end_wrapper(self.spi._end)

    def start(self):
        self.spi.start()
        return self

    # ---- registers ------------------------------------------------

    def _read(self, addr):
        if addr == DEVID_AD:
            return self.ids[0]
        if addr == DEVID_MST:
            return self.ids[1]
        if addr == PARTID:
            return self.ids[2]
        if addr == POWER_CTL:
            return 0x02 if self.measuring else 0x00
        if addr in AXES:
            if not self.measuring or not self.script:
                return 0
            x, y, z = self.script[min(self.sample, len(self.script) - 1)]
            return {XDATA: x, YDATA: y, ZDATA: z}[addr] & 0xFF
        return 0

    def _write(self, addr, value):
        if addr == SOFT_RESET and value == 0x52:
            self.measuring = False
            self.soft_resets += 1
        elif addr == POWER_CTL:
            self.measuring = (value & 0x03) == 0x02
            if self.measuring:
                self.measure_selected = True

    # ---- SPI protocol ---------------------------------------------

    def _respond(self, rx):
        """Next byte to send, given the bytes received in this transaction."""
        n = len(rx)
        if n < 2:                       # command and address still coming
            if n == 1 and rx[0] not in (CMD_READ, CMD_WRITE):
                self.errors.append(f"unknown command {rx[0]:#04x}")
            return 0
        cmd, addr = rx[0], rx[1]
        if cmd == CMD_READ:
            return self._read((addr + n - 2) & 0xFF)
        if cmd == CMD_WRITE and n >= 3:
            self._write((addr + n - 3) & 0xFF, rx[-1])
        return 0

    def _end_wrapper(self, end):
        def wrapped():
            if self.spi.nbits:
                self.errors.append(
                    f"CSN went high after {self.spi.nbits} bits of a byte")
            pairs = self.spi.pairs
            if 0 < len(pairs) < 2:
                self.errors.append("CSN went high before the register address")
            # the axes whose value was actually sent in this transaction
            axes = set()
            if len(pairs) > 2 and pairs[0][0] == CMD_READ:
                first = pairs[1][0]
                axes = {(first + i) & 0xFF for i in range(len(pairs) - 2)} & set(AXES)
            if axes:
                if axes != set(AXES):
                    self.errors.append(
                        "the three axes were not read in one transaction "
                        f"(this one read {sorted(axes)})")
                else:
                    self.samples_read += 1
                if self.measuring:
                    self.sample += 1
            end()
        return wrapped
