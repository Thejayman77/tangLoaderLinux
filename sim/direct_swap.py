"""Exercise Linux's released USB host and PHY using DOSPGA's direct fixture."""
import os, subprocess as sp, tempfile, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dos = Path(os.environ.get('DOSPGA', Path.home()/'gen_dev/JSJ-DOSPGA-1.0'))/'gowin/usb'
compare = '--dos' in sys.argv
host = dos if compare else root/'gateware/linux-v2/JSJ-DOSPGA-1.0/gowin/usb'
tb = (dos/'sim/tb_direct.v').read_text()
if compare:
    tb = tb.replace(".pad_en(1'b0)",".pad_en(1'b1)")
    tb = tb.replace('.STORAGE(STORAGE),.DEVICE_ADDRESS', '.PAD_ENABLE(1),.STORAGE(1),.DEVICE_ADDRESS')
else:
    tb = tb.replace('.MOUSE_ENABLE(1),.STORAGE(STORAGE)', '.MOUSE_ENABLE(0),.STORAGE(1)').replace('.trace_pins(','.phy_released(hoen),.trace_pins(')
# Retain the storage test. Model two vendor interfaces in DOS, or
# non-boot HID plus a mouse in Linux (mouse and pad are disabled).
tb = tb.replace(' repeat(8)@(posedge clk);rst<=0;', """
 if(mode==3)begin
   config_bytes[31]=0;config_bytes[32]=0;
   if(DOS_TEST)begin config_bytes[14]=255;config_bytes[30]=255;end
 end
 repeat(8)@(posedge clk);rst<=0;""".replace('DOS_TEST',str(int(compare))))
tb = tb.replace(' wait(saw_release && mouse_events>=1);', """
 if(mode==4)begin
   wait(saw_release && key_polls>=4);
   unplug_device;
   wait(error!=0);
   repeat(48*20)@(posedge clk);
   @(negedge clk);config_bytes[31]=0;config_bytes[32]=0;attached=1;
   wait(set_addresses==2 && success && error==0);
   saw_release=0;saw_a=0;
 end
 if(mode==3 || mode==4)begin
   if(dut.hub.keyboard_mask || dut.hub.mouse_mask || dut.hub.pad_mask)
     $fatal(1,"expected an unsupported device");
   // A short line disturbance must not reset a connected device.
   force dut.linestate=0;
   repeat(100)@(posedge clk);
   release dut.linestate;
   repeat(1000)@(posedge clk);
   if(!success || set_addresses!=(mode==4?2:1) || error!=0)$fatal(1,"spurious reset");
   unplug_device;
   repeat(48*200)@(posedge clk);
   @(negedge clk);config_bytes[14]=3;config_bytes[30]=3;
   config_bytes[31]=1;config_bytes[32]=1;attached=1;
   repeat(160000)@(posedge clk);
   if(set_addresses!=(mode==4?3:2) || !saw_release || !success || error!=0)
      $fatal(1,"swap: addresses=%d polls=%d error=%h success=%b",set_addresses,key_polls,error,success);
   $display("PASS unsupported device to direct keyboard: typing and release (mode %0d)",mode);$finish;
 end
 wait(saw_release);""")
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'swap.v'
    src.write_text(tb)
    files=[f for d in ['rtl','vendor/host','vendor/phy'] for f in (host/d).glob('*.v')]
    for storage in ([0] if compare else [0,1]):
        exe=Path(tmp)/'test'
        sp.run(['iverilog','-g2012','-s','tb_direct',f'-Ptb_direct.STORAGE={storage}',
                '-I',host/'vendor/host','-o',exe,src,*files],check=True)
        for mode in ([3] if compare else [2] if storage else [3,4,1]):
            sp.run(['vvp',exe,f'+MODE={mode}'],check=True,timeout=90)
