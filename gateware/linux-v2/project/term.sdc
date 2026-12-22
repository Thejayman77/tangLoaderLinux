create_clock -name clk_27 -period 37.037 [get_ports {clk_27}]
create_generated_clock -name pclk -source [get_ports {clk_27}] -master_clock clk_27 -multiply_by 32 -divide_by 15 [get_pins {pdiv/CLKOUT}]
create_generated_clock -name clk48 -source [get_ports {clk_27}] -master_clock clk_27 -multiply_by 16 -divide_by 9 [get_pins {pll/CLKOUTD}]
# First stage only. Later synchronization stages and serializer pins stay timed.
set_false_path -to [get_pins {opt1_0_s0/D opt1_2_s0/D shell/s1_5_s0/D}]
set_false_path -to [get_pins {overlay/req_meta_s0/D overlay/ack_meta_s0/D overlay/mode_s0_*_s0/D}]
# Async assertion, three destination edges to release.
set_false_path -to [get_pins {reset_pixel/release_sync_*_s0/PRESET reset_usb/release_sync_*_s0/PRESET}]
set_false_path -to [get_pins {bridge/req_meta_s0/D bridge/ack_meta_s0/D bridge/visible_*_s0/D}]
