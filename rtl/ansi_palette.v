// 12-bit RGB, expanded to RGB888 at the final mux.
module ansi_palette(input [3:0] index, output reg [11:0] rgb);
always @* case(index)
  0:rgb=12'h012;  1:rgb=12'he55;  2:rgb=12'h5c8;  3:rgb=12'hec6;
  4:rgb=12'h69e;  5:rgb=12'hc7d;  6:rgb=12'h4cc;  7:rgb=12'hdde;
  8:rgb=12'h789;  9:rgb=12'hf88; 10:rgb=12'h8fa; 11:rgb=12'hfe8;
 12:rgb=12'h9bf; 13:rgb=12'hfaf; 14:rgb=12'h7ff; 15:rgb=12'hfff;
endcase
endmodule
