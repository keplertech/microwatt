module const_src(input logic clk, output logic [3:0] data);
  assign data = '1;
endmodule
module top(input logic clk, input logic [3:0] a, output logic [3:0] q, output logic [3:0] r);
  logic [3:0] c;
  const_src src(.clk(clk), .data(c));
  assign q = a ^ c;
  assign r = a;
endmodule
