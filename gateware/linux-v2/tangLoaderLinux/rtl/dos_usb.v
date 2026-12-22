// CP77. DOSPGA USB host for the Linux core: hub, boot keyboard, BOT storage.
// Same core, PHY and transceiver wiring as DOSPGA usb_host_probe, with the
// mouse and game pad disabled. Source: JSJ-DOSPGA-1.0 gowin/usb (unchanged).
module dos_usb(
 input clk,rst,inout usb_dp,usb_dn,
 input storage_read,storage_write,input [3:0] storage_addr,
 input [15:0] storage_wdata,output [15:0] storage_rdata,
 output report_valid,output [63:0] report,
 output [7:0] stage,error,output success);
 wire [7:0] rxdata,txdata;wire txready,rxvalid,rxactive,rxerror,txvalid;
 wire [1:0] linestate,opmode,xcvr;wire term,dp_pull,dn_pull;
 wire tx_dp,tx_dn,tx_oen,rx_dp,rx_dn,rx_rcv;
 usb_probe_core #(.KEYBOARD(1),.HUB_ONLY(1),.MOUSE_ENABLE(0),.STORAGE(1),.PAD_ENABLE(0)) core(
  .pad_en(1'b0),.pad_if(8'd0),.pad_wr(),.pad_waddr(),.pad_wdata(),.pad_pub(),.pad_present(),
  .phy_released(tx_oen),.trace_pins({rx_dp,rx_dn}),.storage_clk(clk),.storage_read(storage_read),.storage_write(storage_write),
  .storage_addr(storage_addr),.storage_wdata(storage_wdata),.storage_rdata(storage_rdata),
  .mouse_ready(1'b1),.mouse_valid(),.mouse_report(),.led_state(3'd0),.report_ready(1'b1),
  .clk(clk),.rst(rst),.rxdata(rxdata),.txready(txready),.rxvalid(rxvalid),.rxactive(rxactive),.rxerror(rxerror),.linestate(linestate),
  .txdata(txdata),.txvalid(txvalid),.opmode(opmode),.xcvr(xcvr),.term(term),.dp_pull(dp_pull),.dn_pull(dn_pull),
  .stage(stage),.error(error),.descriptor(),.success(success),.last_status(),
  .report_valid(report_valid),.report(report),.report_count());
 usb_fs_phy phy(.clk_i(clk),.rst_i(rst),.utmi_data_out_i(txdata),.utmi_txvalid_i(txvalid),.utmi_op_mode_i(opmode),
  .utmi_xcvrselect_i(xcvr),.utmi_termselect_i(term),.utmi_dppulldown_i(dp_pull),.utmi_dmpulldown_i(dn_pull),
  .usb_rx_rcv_i(rx_rcv),.usb_rx_dp_i(rx_dp),.usb_rx_dn_i(rx_dn),.usb_reset_assert_i(1'b0),
  .utmi_data_in_o(rxdata),.utmi_txready_o(txready),.utmi_rxvalid_o(rxvalid),.utmi_rxactive_o(rxactive),
  .utmi_rxerror_o(rxerror),.utmi_linestate_o(linestate),.usb_tx_dp_o(tx_dp),.usb_tx_dn_o(tx_dn),.usb_tx_oen_o(tx_oen),
  .usb_reset_detect_o(),.usb_en_o());
 usb_transceiver pads(.usb_phy_tx_dp_i(tx_dp),.usb_phy_tx_dn_i(tx_dn),.usb_phy_tx_oen_i(tx_oen),.mode_i(1'b1),
  .usb_dp_io(usb_dp),.usb_dn_io(usb_dn),.usb_phy_rx_rcv_o(rx_rcv),.usb_phy_rx_dp_o(rx_dp),.usb_phy_rx_dn_o(rx_dn));
endmodule
