wire [7:0] trace_byte,receipt;
wire [31:0] answer;
wire inspect=req && !we && ca[15:4]==12'h0ca && load_status==1;
wire trace_snap=req && !we && ca==16'h0cc0;
reg [7:0] debug_rd;
reg debug_hit;
always @(posedge TRACE_CLK) begin
    debug_hit<=req && !we && ca[15:8]==8'h0c && (ca[7:6]==3 || ca[7:4]==9);
    debug_rd<=ca[6] ? trace_byte : ca[2] ? receipt : answer[8*ca[1:0]+:8];
end
