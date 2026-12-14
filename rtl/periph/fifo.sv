///////////////////////////////////////////////////////////////////////
// fifo
//
// Purpose: Synchronous first-in, first-out buffer with first-word
//          fall-through: Dout is the oldest entry whenever Empty is 0,
//          so no read cycle is needed before the data can be used.
//          Push stores Din, Pop removes the oldest entry, both in the
//          same clock edge if both are requested.
//          Corner cases (checked by the tests):
//            - Push while Full is ignored, even if Pop is high.
//            - Pop while Empty is ignored.
//            - Push and Pop together when the FIFO is neither empty
//              nor full leave Level unchanged.
//            - Push and Pop together on an empty FIFO store the entry
//              and ignore the pop.
//            - After reset the FIFO is empty.
//          DEPTH is a power of two.
//
//          The interface is fixed: do not change the ports or the
//          parameters.
// Author:
// Date:
///////////////////////////////////////////////////////////////////////

// HW2 Task 1: write the FIFO. Remove the lint waiver and the tie-offs
// below when you do.
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNUSEDPARAM */
module fifo #(parameter WIDTH = 8, parameter DEPTH = 16) (
  input  logic                     clk, reset,
  input  logic                     Push,
  input  logic [WIDTH-1:0]         Din,
  input  logic                     Pop,
  output logic [WIDTH-1:0]         Dout,
  output logic                     Empty, Full,
  output logic [$clog2(DEPTH):0]   Level);
/* verilator lint_on UNUSEDPARAM */
/* verilator lint_on UNUSEDSIGNAL */

  assign Dout  = '0;
  assign Empty = 1'b1;
  assign Full  = 1'b0;
  assign Level = '0;

endmodule
