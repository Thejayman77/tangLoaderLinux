module IOBUF(input I,OEN, output O, inout IO);
 assign IO=OEN?1'bz:I;
 assign O=IO;
endmodule
// Functional only. Board sweep measures the analog delay.
module IODELAY #(parameter C_STATIC_DLY=0)(input DI, SDTAP, SETN, VALUE, output DO,DF);
 assign DO=DI;
 assign DF=0;
endmodule
module IDDR(input CLK,D,output reg Q0,Q1);
 reg first,second;
 always @(negedge CLK) second<=D;
 always @(posedge CLK) begin first<=D; Q0<=first; Q1<=second; end
endmodule
