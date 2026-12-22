// CP77. Guest window onto the DOSPGA USB storage registers.
// 0xf0008180..1bf: word n (offset 4n) = DOSPGA usb_storage_cpu register n,
// low 16 bits. 0xf00081c0: arm word. Writing 0x5553 arms; reads return 1 if armed.
// Disarmed on reset and whenever the launch is not a verified normal session.
// A disarmed window acknowledges and returns zero without touching the engine.
// Accesses not selected here continue to the next slave (disk_cyc).
// One-clock acknowledge. DOS requires one clock between a pointer change and
// its data read. A new cycle cannot start until after this acknowledge.
module usb_window(
 input wire clk,reset,normal,cyc,stb,we,input wire [3:0] sel,
 input wire [9:2] addr,input wire [31:0] wdata,output wire next_cyc,
 input wire next_ack,input wire [31:0] next_data,
 output wire ack,output wire [31:0] rdata,
 output wire io_read,io_write,output wire [3:0] io_addr,output wire [15:0] io_wdata,
 input wire [15:0] io_rdata
);
 wire regs=addr[9:6]==4'b0110;          // 0x180..0x1bf
 wire arm=addr==8'h70;                   // 0x1c0
 wire selected=regs || arm;
 wire active=cyc && stb && selected;
 reg armed,done;
 reg [31:0] result;
 always @(posedge clk)begin
   if(reset || !normal)armed<=0;
   else if(active && !done && we && arm && sel==4'hf)armed<=wdata==32'h5553;
   done<=active && !done;
   if(active && !done)result<=arm ? {31'b0,armed} : armed ? {16'b0,io_rdata} : 32'b0;
 end
 wire first=active && !done;
 assign io_read=first && regs && armed && !we;
 assign io_write=first && regs && armed && we && sel[1:0]==2'b11;
 assign io_addr=addr[5:2];
 assign io_wdata=wdata[15:0];
 assign next_cyc=cyc && !selected;
 assign ack=selected ? done && active : next_ack;
 assign rdata=selected ? result : next_data;
endmodule
