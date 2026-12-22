// USB boot reports in the 48 MHz domain. Each entry is a complete keystroke.
// The CPU can stall RX indefinitely without stalling USB polling.
module keyboard #(parameter FIRST=24000000,PERIOD=1600000)(
 input clk,reset,hidden,input [63:0] keys,input strobe,
 output f12,output valid,input ready,output [7:0] data,output reg [15:0] dropped);
 function automatic contains(input [47:0] report,input [7:0] code);
 integer j;
 begin
    contains=0;
    for(j=0;j<6;j=j+1)if(report[j*8+:8]==code)contains=1;
 end endfunction
 assign f12=contains(keys[63:16],69);
 wire suppress=hidden || f12;
 reg blocked;
 reg [47:0] prev,scan;
 reg [2:0] left;
 reg caps;
 reg [7:0] held;
 reg [24:0] timer;
 wire shift=keys[1] || keys[5];
 wire control=keys[0] || keys[4];
 wire [7:0] code=left!=0?scan[7:0]:held;
 wire fresh=left!=0 && code!=0 && !contains(prev,code);
 wire repeat_now=left==0 && held!=0 && timer==0;
 reg [7:0] ascii;
 reg escape;
 always @* begin
    ascii=0;escape=0;
    if(code>=4 && code<=29)
       ascii=code+(control?8'hfd:(shift^caps)?8'd61:8'd93);
    else case(code)
      30:ascii=shift?33:49;
      31:ascii=shift?64:50;
      32:ascii=shift?35:51;
      33:ascii=shift?36:52;
      34:ascii=shift?37:53;
      35:ascii=shift?94:54;
      36:ascii=shift?38:55;
      37:ascii=shift?42:56;
      38:ascii=shift?40:57;
      39:ascii=shift?41:48;
      45:ascii=shift?95:45;
      46:ascii=shift?43:61;
      47:ascii=shift?123:91;
      48:ascii=shift?125:93;
      49:ascii=shift?124:92;
      51:ascii=shift?58:59;
      52:ascii=shift?34:39;
      53:ascii=shift?126:96;
      54:ascii=shift?60:44;
      55:ascii=shift?62:46;
      56:ascii=shift?63:47;
      40,88:ascii=13;
      41:ascii=27;
      42:ascii=127;
      43:ascii=9;
      44:ascii=32;
      74:begin escape=1;ascii="H";end
      76:begin escape=1;ascii="3";end // Delete sends CSI 3 ~
      77:begin escape=1;ascii="F";end
      79:begin escape=1;ascii="C";end
      80:begin escape=1;ascii="D";end
      81:begin escape=1;ascii="B";end
      82:begin escape=1;ascii="A";end
    endcase
 end
 reg [8:0] fifo[0:15];
 reg [4:0] head,tail;
 reg [1:0] phase;
 wire [8:0] key=fifo[head[3:0]];
 wire full=(tail-head)==16;
 assign valid=!reset && !suppress && !blocked && tail!=head;
 wire del=key=={1'b1,8'h33};
 assign data=!key[8]?key[7:0]:phase==0?27:phase==1?91:phase==2?key[7:0]:126;
 always @(posedge clk) begin
    if(reset)begin caps<=0;dropped<=0;end
    if(reset || suppress || blocked)begin
       blocked<=reset || suppress || |keys;
       prev<=0;scan<=0;left<=0;held<=0;timer<=0;
       head<=0;tail<=0;phase<=0;
    end else begin
       if(valid && ready)begin
          if(key[8] && phase!=(del?3:2))phase<=phase+1'b1;
          else begin phase<=0;head<=head+1'b1;end
       end
       if(strobe)begin
          scan<=keys[63:16];left<=6;
          if(!contains(keys[63:16],held))held<=0;
       end else begin
          if(left!=0)begin
             scan<=scan>>8;left<=left-1'b1;
             if(left==1)prev<=keys[63:16];
             if(fresh && code==57)caps<=!caps;
          end
          if(timer!=0)timer<=timer-1'b1;
          if((fresh || repeat_now) && ascii!=0)begin
             held<=code;timer<=fresh?FIRST-1:PERIOD-1;
             if(!full)begin fifo[tail[3:0]]<={escape,ascii};tail<=tail+1'b1;end
             else if(!(&dropped))dropped<=dropped+1'b1;
          end
       end
    end
 end
endmodule
