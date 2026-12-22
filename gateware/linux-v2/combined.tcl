set_device -name GW2AR-18C GW2AR-LV18QN88C8/I7
add_file project/session.cst
add_file project/term.sdc
add_file project/defines.v
add_file tangLoader/fabric/reset/tl_reset.v
add_file shell/tl_shell.v
add_file tangLoader/fabric/hotkeys/tl_hotkeys.v
add_file tangLoader/fabric/osd/tl_osd.v
source tangLoader/fabric/video/hdmi_audio.tcl
add_file tangLoaderLinux/rtl/l1_data.v
add_file project/VexRiscvLitexSmpCluster_Cc1_Iw32Is4096Iy1_Dw32Ds4096Dy1_ITs4DTs4_Ood_Wm.v
add_file project/sipeed_tang_nano_20k.v
set_option -use_mspi_as_gpio 1
set_option -use_sspi_as_gpio 1
set_option -use_ready_as_gpio 1
set_option -use_done_as_gpio 1
set_option -rw_check_on_ram 1
add_file tangLoaderLinux/rtl/boot_sha.v
add_file tangLoaderLinux/rtl/boot_stream.v
add_file tangLoaderLinux/rtl/sdr_bit.v
add_file tangLoaderLinux/rtl/guest_reset.v
add_file tangLoaderLinux/rtl/card_identity.sv
add_file tangLoaderLinux/rtl/card_mailbox.sv
add_file tangLoaderLinux/rtl/card_session.sv
add_file tangLoaderLinux/rtl/net_port.sv
add_file tangLoaderLinux/rtl/net_window.sv
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_control_transfer.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_descriptor_probe.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_host_probe.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_hub_probe.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_keyboard_enum.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_keyboard_merge.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_legacy_keyboard.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_legacy_mouse.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_mouse_cdc.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_msc_descriptor.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_pin_trace.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_probe_core.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_reg_io.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_report_cdc.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_storage_cpu.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_storage_mailbox.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usb_storage_packet.v
add_file JSJ-DOSPGA-1.0/gowin/usb/rtl/usbh_fifo_bram.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_crc16.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_crc5.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_fifo.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_host.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_host_defs.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/host/usbh_sie.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/phy/usb_fs_phy.v
add_file JSJ-DOSPGA-1.0/gowin/usb/vendor/phy/usb_transceiver.v
add_file tangLoaderLinux/rtl/dos_usb.v
add_file tangLoaderLinux/rtl/usb_keys.sv
add_file tangLoaderLinux/rtl/usb_window.sv
add_file tangLoaderLinux/rtl/ansi_palette.v
add_file project/top.v
set_option -top_module linux_fit
set_option -verilog_std sysv2017
add_file tangLoaderLinux/rtl/history.v
add_file tangLoaderLinux/rtl/terminal.v
add_file tangLoaderLinux/rtl/keyboard.v
add_file tangLoaderLinux/rtl/card_ro.sv
add_file tangLoaderLinux/rtl/card_port.sv
add_file tangLoaderLinux/rtl/card_setup.sv
set_option -place_option 1
run all
