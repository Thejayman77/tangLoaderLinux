"""Build-local changes to the pinned platform archive only."""
from pathlib import Path

def replace(unit,old,new):
    path=Path('.work/platform/fabric')/unit
    text=path.read_text()
    assert text.count(old)==1,unit
    path.write_text(text.replace(old,new))

# One ER1 transaction prevents any intervening S3 poll from redirecting a write.
replace("shell/tl_shell.v", "8'h24: begin creg_we", """8'h25: if (cmd[23:9]==15'h4c58) begin
                        creg_addr <= {15'h0640,cmd[8]};
                        creg_wdata <= cmd[7:0]; creg_we <= 1; creg_req <= 1;
                        ctmo <= 0; busy <= 1; st <= S_CREG;
                    end else err <= 1;
                    8'h24: begin creg_we""")
replace("osd/tl_osd.v", """// pclk copies (they change rarely; a torn frame is harmless)
	reg [7:0] mode_s0 = 0, mode_p = 0;
	always @(posedge pclk) begin mode_s0 <= mode; mode_p <= mode_s0; nodim <= mode_p[7]; end""","""// Coalesce writes while a transfer is outstanding. Keep the snapshot
    // stable until the destination has consumed it and acknowledged.
    reg [7:0] snapshot=0, mode_s0=0, mode_s1=0, mode_p=0;
    reg request_toggle=0, consumed=0;
    reg ack_meta=0, ack_sync=0, req_meta=0, req_sync=0, req_stable=0;
    always @(posedge wclk) begin
        ack_meta <= consumed;
        ack_sync <= ack_meta;
        if (ack_sync==request_toggle && snapshot!=mode) begin
            snapshot <= mode;
            request_toggle <= !request_toggle;
        end
    end
    always @(posedge pclk) begin
        mode_s0 <= snapshot;
        mode_s1 <= mode_s0;
        req_meta <= request_toggle;
        req_sync <= req_meta;
        req_stable <= req_sync;
        if (consumed!=req_stable) begin
            mode_p <= mode_s1;
            consumed <= req_stable;
        end
        nodim <= mode_p[7];
    end""")
replace("video/gw_hdmi_tx.sv","wire [3:0] ser;","""// Single registered pixel-domain reset for all four serializers.
    reg ser_reset=1;
    always @(posedge pclk) ser_reset <= rst;
    // Keep a single common path and check both timing corners on each route.
    wire reset_buf, reset_b, reset_c, lane_reset;
    LUT1 #(.INIT(2'b10)) rst_buf_a(.I0(ser_reset), .F(reset_buf));
    LUT1 #(.INIT(2'b10)) rst_buf_b(.I0(reset_buf), .F(reset_b));
    LUT1 #(.INIT(2'b10)) rst_buf_c(.I0(reset_b), .F(reset_c));
    LUT1 #(.INIT(2'b10)) rst_buf_d(.I0(reset_c), .F(lane_reset));
    wire [3:0] ser;""")
replace("video/gw_hdmi_tx.sv",".RESET(rst)",".RESET(lane_reset)")
