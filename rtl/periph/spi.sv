///////////////////////////////////////////////////////////////////////
// spi.sv
//
// SPI master peripheral, mode 0 (CPOL = 0, CPHA = 0), 8 bits per
// transfer, MSB first. One file, hierarchy:
//   spi          OBI slave interface, registers, TX and RX buffers
//     spibuffer  one-word buffer (a copy of interface_circuit from
//                uart_system.sv), used once for TX and once for RX
//     spiengine  shift registers and counters of one transfer
//       spictrl  transfer FSM (IDLE, LOW, HIGH)
//
// HW2 Task 2: this is a draft. The ports of spi are fixed: the tests
// and hipv_soc.sv use them. The ports of spibuffer, spiengine and
// spictrl are a suggestion; change them if your design needs it.
// Remove the lint waivers and the tie-offs when you fill in a block.
///////////////////////////////////////////////////////////////////////

///////////////////////////////////////////////////////////////////////
// spi
//
// Purpose: SPI master, OBI slave.
//          Register map (byte offsets):
//            0x00 DIV     bits 15:0 clock divider, reset value 24.
//                         SCLK changes every DIV+1 clock cycles.
//            0x04 CS      bit 0: 1 drives CSN low (selected)
//            0x08 DATA    write: put bits 7:0 into the TX buffer;
//                         the engine sends it as soon as it is
//                         idle. A write while a byte is still
//                         waiting replaces that byte.
//                         read: the RX buffer, the byte received in
//                         the last finished transfer; the read
//                         empties the buffer (clears RX_AVAIL)
//            0x0C STATUS  bit 0 BUSY: a transfer is running or a
//                         byte waits in the TX buffer
//                         bit 1 RX_AVAIL: the RX buffer holds a byte
//                         that has not been read
//          Unlisted bits read as 0.
//          Every access takes one cycle: Gnt is always high, Rvalid
//          follows an accepted request one cycle later.
// Author:
// Date:
///////////////////////////////////////////////////////////////////////

// ObiAddr/ObiWdata are only partly used: registers sit at word offsets below
// 0x80 and are narrower than 32 bits.
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */
module spi (input  logic        clk, reset,
            // OBI slave port
            input  logic        ObiReq,
            output logic        ObiGnt,
            input  logic [31:0] ObiAddr,
            input  logic        ObiWe,
            input  logic [3:0]  ObiBe,
            input  logic [31:0] ObiWdata,
            output logic        ObiRvalid,
            output logic [31:0] ObiRdata,
            // SPI pins
            output logic        Sclk,
            output logic        Mosi,
            input  logic        Miso,
            output logic        Csn);

  // register word indices (ObiAddr[6:2])
  localparam logic [4:0] DIV    = 5'd0;
  localparam logic [4:0] CS     = 5'd1;
  localparam logic [4:0] DATA   = 5'd2;
  localparam logic [4:0] STATUS = 5'd3;

  // reset value of DIV: 1 MHz SCLK at 50 MHz
  localparam logic [15:0] DIV_RESET = 16'd24;

  logic        Accept, WeQ;
  logic [4:0]  AddrQ;
  logic [31:0] ByteMask, MaskedWdata;

  // ---------------------------------------------------------------
  // OBI slave interface (given)
  // ---------------------------------------------------------------
  // Every access completes in one cycle, so a new request can always
  // be accepted. Gnt does not depend on Req.
  assign ObiGnt = 1'b1;
  assign Accept = ObiReq & ObiGnt;

  // the response follows the accepted request one cycle later
  flopenr #(1) validreg(.clk(clk), .reset(reset), .en(1'b1),
                        .D(Accept), .Q(ObiRvalid));
  flopenr #(1) wereg(.clk(clk), .reset(reset), .en(Accept),
                     .D(ObiWe), .Q(WeQ));
  flopenr #(5) addrreg(.clk(clk), .reset(reset), .en(Accept),
                       .D(ObiAddr[6:2]), .Q(AddrQ));

  assign ByteMask    = {{8{ObiBe[3]}}, {8{ObiBe[2]}}, {8{ObiBe[1]}}, {8{ObiBe[0]}}};
  assign MaskedWdata = ObiWdata & ByteMask;

  // ---------------------------------------------------------------
  // TODO 1: write logic, decoded in the address phase
  //   - write enables for DIV, CS and DATA:
  //       Accept & ObiWe & (ObiAddr[6:2] == ...)
  //   - DIV: flopenr, 16 bits. flopenr resets to 0, but DIV must
  //     read 24 after reset: think of how to store it.
  //   - CS: flopenr, 1 bit. CSN is its inverse.
  // ---------------------------------------------------------------
  assign Csn = 1'b1;

  // ---------------------------------------------------------------
  // TODO 2: TX buffer
  //   - an instance of spibuffer, 8 bits wide
  //   - loaded by a write to DATA, emptied when the engine starts
  //   - the engine starts when it is idle and the buffer is not empty
  // ---------------------------------------------------------------


  // ---------------------------------------------------------------
  // TODO 3: SPI engine
  //   - an instance of spiengine with the divider, the byte from the
  //     TX buffer, the start condition and the pins
  //   - BUSY in STATUS is the engine's Busy or a byte waiting in the
  //     TX buffer
  // ---------------------------------------------------------------
  assign Sclk = 1'b0;
  assign Mosi = 1'b0;

  // ---------------------------------------------------------------
  // TODO 4: RX buffer
  //   - an instance of spibuffer, 8 bits wide
  //   - loaded by the engine's Done pulse with the received byte
  //   - emptied by a read of DATA. Decide in which phase of the read
  //     (address or response) it must be emptied, as in the UART.
  // ---------------------------------------------------------------


  // ---------------------------------------------------------------
  // TODO 5: read logic, selected in the response phase
  //   - ObiRdata is zero unless there is a read response:
  //       if (ObiRvalid & ~WeQ) case (AddrQ) ...
  //   - DIV, CS, DATA (the RX buffer) and STATUS {RX_AVAIL, BUSY},
  //     zero-extended
  // ---------------------------------------------------------------
  always_comb begin
    ObiRdata = '0;
  end

endmodule
/* verilator lint_on UNUSEDPARAM */
/* verilator lint_on UNUSEDSIGNAL */

///////////////////////////////////////////////////////////////////////
// spibuffer
//
// Purpose: One-word buffer, a copy of interface_circuit from
//          uart_system.sv, renamed so that both can be in one build.
//          write_req loads r_input and marks the buffer full;
//          read_req marks it empty. write_req wins over read_req in
//          the same cycle. r_out keeps the last word written.
///////////////////////////////////////////////////////////////////////

// TODO 6: copy the body of interface_circuit here.
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */
module spibuffer #(
    parameter DATA_WIDTH = 8
) (
    input logic clock,
    input logic reset,
    input logic [DATA_WIDTH-1:0] r_input,
    input logic write_req, // load the buffer
    input logic read_req,  // empty the buffer
    output logic rx_empty,
    output logic [DATA_WIDTH-1:0] r_out
);
/* verilator lint_on UNUSEDPARAM */
/* verilator lint_on UNUSEDSIGNAL */

    assign rx_empty = 1'b1;
    assign r_out    = '0;

endmodule

///////////////////////////////////////////////////////////////////////
// spiengine
//
// Purpose: One SPI mode-0 transfer of 8 bits, MSB first. A Start pulse
//          while idle loads TxData and begins the transfer. Each bit
//          takes two phases of Div+1 cycles: LOW (MOSI shows the bit,
//          SCLK low) and HIGH (SCLK high). MISO is sampled at the end
//          of LOW, as SCLK rises; MOSI moves to the next bit at the
//          end of HIGH, as SCLK falls. Done is a one-cycle pulse in
//          the last cycle of the eighth bit; in that cycle RxData
//          holds the received byte.
///////////////////////////////////////////////////////////////////////

// TODO 7: the engine
//   - a phase counter (counter, 16 bits): cycles of the current SCLK
//     phase, cleared while idle and at the end of every phase
//   - a bit counter (counter, 3 bits): bits already sent
//   - the transmit shift register: loaded with TxData on Start,
//     shifted left as SCLK falls. MOSI is its top bit.
//   - the receive shift register: takes MISO in at the bottom as
//     SCLK rises
//   - an instance of spictrl
/* verilator lint_off UNUSEDSIGNAL */
module spiengine (
  input  logic        clk, reset,
  input  logic        Start,
  input  logic [7:0]  TxData,
  input  logic [15:0] Div,
  input  logic        Miso,
  output logic        Busy, Done,
  output logic [7:0]  RxData,
  output logic        Sclk, Mosi);
/* verilator lint_on UNUSEDSIGNAL */

  assign Busy   = 1'b0;
  assign Done   = 1'b0;
  assign RxData = '0;
  assign Sclk   = 1'b0;
  assign Mosi   = 1'b0;

endmodule

///////////////////////////////////////////////////////////////////////
// spictrl
//
// Purpose: Control FSM of the SPI engine.
//            IDLE  no transfer; Start loads the byte and goes to LOW
//            LOW   first half of a bit, SCLK low, for Div+1 cycles
//            HIGH  second half of a bit, SCLK high, for Div+1 cycles;
//                  back to LOW for the next bit, or to IDLE after the
//                  eighth
//          CntEnd marks the last cycle of a phase, LastBit the eighth
//          bit. Decode SCLK from the state register alone, so that it
//          does not glitch.
///////////////////////////////////////////////////////////////////////

// TODO 8: the state register, the next-state logic and the outputs
//   (see the state diagram in the homework text)
/* verilator lint_off UNUSEDSIGNAL */
module spictrl (
  input  logic clk, reset,
  input  logic Start, CntEnd, LastBit,
  output logic Idle, Sclk,
  output logic Load, Sample, Shift, Finish, BitEnd);
/* verilator lint_on UNUSEDSIGNAL */

  typedef enum logic [1:0] {IDLE, LOW, HIGH} statetype;

  assign Idle   = 1'b1;
  assign Sclk   = 1'b0;
  assign Load   = 1'b0;
  assign Sample = 1'b0;
  assign Shift  = 1'b0;
  assign Finish = 1'b0;
  assign BitEnd = 1'b0;

endmodule
