///////////////////////////////////////////////////////////////////////
// seg7
//
// Purpose: OBI slave that puts the seven-segment display core
//          (SevSegDisplay) on the HIPV bus.
//          Register map (byte offsets within the region):
//            0x00 CONFIG  bit 0 enables the display
//            0x04 DIGIT0  bits 3:0 hex value of the rightmost digit
//            0x08 DIGIT1
//            0x0C DIGIT2
//            0x10 DIGIT3
//            0x14 DIGIT4
//            0x18 DIGIT5
//            0x1C DIGIT6
//            0x20 DIGIT7  bits 3:0 hex value of the leftmost digit
//          All registers can be read back. Writes ignore the byte
//          enables (word accesses only).
//          Every access takes one cycle: Gnt is always high, Rvalid
//          follows an accepted request one cycle later.
///////////////////////////////////////////////////////////////////////

// ObiAddr/ObiWdata are only partly used: registers sit at word offsets
// below 0x80 and are narrower than 32 bits.
/* verilator lint_off UNUSEDSIGNAL */
module seg7 (
  input  logic        clk, reset,
  // OBI slave port
  input  logic        ObiReq,
  output logic        ObiGnt,
  input  logic [31:0] ObiAddr,
  input  logic        ObiWe,
  input  logic [3:0]  ObiBe,
  input  logic [31:0] ObiWdata,
  output logic        ObiRvalid,
  output logic [31:0] ObiRdata,
  // pins (active low)
  output logic [7:0]  SegAnode,
  output logic [6:0]  SegCathode);
/* verilator lint_on UNUSEDSIGNAL */

  // register word indices (ObiAddr[6:2])
  localparam logic [4:0] CONFIG = 5'd0;
  localparam logic [4:0] DIGIT0 = 5'd1;   // DIGIT7 is index 8

  logic       Accept, WeQ;
  logic [4:0] AddrQ;

  logic       Enable;                     // CONFIG bit 0
  logic [3:0] Digit0, Digit1, Digit2, Digit3, Digit4, Digit5, Digit6, Digit7;

  // ---------------------------------------------------------------
  // OBI slave interface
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

  // ---------------------------------------------------------------
  // write: decoded in the address phase
  // ---------------------------------------------------------------
  logic       WrConfig;
  logic [7:0] WrDigit;

  assign WrConfig = Accept & ObiWe & (ObiAddr[6:2] == CONFIG);
  for (genvar i = 0; i < 8; i++) begin : gen_wrdigit
    assign WrDigit[i] = Accept & ObiWe & (ObiAddr[6:2] == DIGIT0 + 5'(i));
  end

  flopenr #(1) configreg(.clk(clk), .reset(reset), .en(WrConfig),
                         .D(ObiWdata[0]), .Q(Enable));
  flopenr #(4) digit0reg(.clk(clk), .reset(reset), .en(WrDigit[0]),
                         .D(ObiWdata[3:0]), .Q(Digit0));
  flopenr #(4) digit1reg(.clk(clk), .reset(reset), .en(WrDigit[1]),
                         .D(ObiWdata[3:0]), .Q(Digit1));
  flopenr #(4) digit2reg(.clk(clk), .reset(reset), .en(WrDigit[2]),
                         .D(ObiWdata[3:0]), .Q(Digit2));
  flopenr #(4) digit3reg(.clk(clk), .reset(reset), .en(WrDigit[3]),
                         .D(ObiWdata[3:0]), .Q(Digit3));
  flopenr #(4) digit4reg(.clk(clk), .reset(reset), .en(WrDigit[4]),
                         .D(ObiWdata[3:0]), .Q(Digit4));
  flopenr #(4) digit5reg(.clk(clk), .reset(reset), .en(WrDigit[5]),
                         .D(ObiWdata[3:0]), .Q(Digit5));
  flopenr #(4) digit6reg(.clk(clk), .reset(reset), .en(WrDigit[6]),
                         .D(ObiWdata[3:0]), .Q(Digit6));
  flopenr #(4) digit7reg(.clk(clk), .reset(reset), .en(WrDigit[7]),
                         .D(ObiWdata[3:0]), .Q(Digit7));

  // ---------------------------------------------------------------
  // read: selected in the response phase
  // ---------------------------------------------------------------
  always_comb begin
    ObiRdata = '0;
    if (ObiRvalid & ~WeQ)
      case (AddrQ)
        CONFIG:  ObiRdata = 32'(Enable);
        5'd1:    ObiRdata = 32'(Digit0);
        5'd2:    ObiRdata = 32'(Digit1);
        5'd3:    ObiRdata = 32'(Digit2);
        5'd4:    ObiRdata = 32'(Digit3);
        5'd5:    ObiRdata = 32'(Digit4);
        5'd6:    ObiRdata = 32'(Digit5);
        5'd7:    ObiRdata = 32'(Digit6);
        5'd8:    ObiRdata = 32'(Digit7);
        default: ObiRdata = '0;
      endcase
  end

  // ---------------------------------------------------------------
  // display core: digit1 is the rightmost digit
  // ---------------------------------------------------------------
  SevSegDisplay display(.clock(clk), .reset(reset), .enable_7seg(Enable),
                        .digit1(Digit0), .digit2(Digit1), .digit3(Digit2),
                        .digit4(Digit3), .digit5(Digit4), .digit6(Digit5),
                        .digit7(Digit6), .digit8(Digit7),
                        .anode_select(SegAnode), .segs(SegCathode));

endmodule
