// 128-byte stride, 32 physical rows. The LiteUART TX FIFO holds the next byte
// while an erase is in progress. A scroll blanks just the recycled row.
module terminal #(parameter integer COLS=128, ROWS=32)(input clk,reset,input valid,input [7:0] ch,output ready,
 output write,output [11:0] addr,output [7:0] value,output [17:0] view,
`ifdef TL_COLOR
 output [7:0] attr,
`endif
 output reg [15:0] stalls);
 localparam [6:0] LAST_X=COLS-1;
 localparam [4:0] LAST_Y=ROWS-1;
 localparam [11:0] END_ROW={LAST_Y,7'd127};
 reg [4:0] top,y;
 reg [6:0] x;
 reg [11:0] start,finish;
 reg clear,wrap,cursor;
 reg [1:0] state;
 reg [7:0] a,b;
 reg second,priv,extra;
 wire [11:0] pos={y,x};
 wire [11:0] point=clear?start:pos;
 wire [4:0] physical=top+point[11:7];
 wire printable=ch>=32 && ch!=127;
 wire nextline=state==0 && valid && (ch==10 || (wrap && printable));
 assign ready=!reset && !clear && !(wrap && state==0 && printable);
 assign write=!reset && (clear || (valid && ready && state==0 && printable));
 assign addr={physical,point[6:0]};
 assign value=clear?8'd32:ch;
 assign view={cursor,top,y,x};
 wire [7:0] n=a==0?1:a;
 wire [7:0] digit=second?b:a;
 wire [11:0] accum=digit*10+ch[3:0];
`ifdef TL_COLOR
 // Pending style is committed only by CSI m. A cursor address such
 // as CSI 31;42H must never leak into the foreground or background.
 // {reverse,bold,background,foreground}, low three bits in ANSI order.
 reg [9:0] style, pending;
 reg [9:0] updated;
 always @* begin
    updated=pending;
    case(digit)
      0:updated=10'h007;
      1:updated[8]=1;
      22:updated[8]=0;
      7:updated[9]=1;
      27:updated[9]=0;
      30,31,32,33,34,35,36,37:updated[3:0]={1'b0,digit[2:0]-3'd6};
      39:updated[3:0]=7;
      40,41,42,43,44,45,46,47:updated[7:4]={1'b0,digit[2:0]};
      49:updated[7:4]=0;
      90,91,92,93,94,95,96,97:updated[3:0]={1'b1,digit[2:0]-3'd2};
      100,101,102,103,104,105,106,107:updated[7:4]={1'b1,digit[2:0]-3'd4};
    endcase
 end
 wire [3:0] fg={style[8]|style[3],style[2:0]};
 assign attr=style[9]?{fg,style[7:4]}:{style[7:4],fg};
 always @(posedge clk)begin
    if(reset)begin style<=10'h007;pending<=10'h007;end
    else if(valid && ready)begin
       if(ch==27)pending<=style;
       else if(state==2 && !priv)begin
          if(ch==59)pending<=updated;
          if(ch=="m")style<=updated;
       end
    end
 end
`endif
 task erase(input [11:0] first,last);begin
    start<=first;finish<=last;clear<=1;
 end endtask
 always @(posedge clk)begin
  if(reset)begin
    top<=0;x<=0;y<=0;state<=0;wrap<=0;cursor<=1;stalls<=0;
    a<=0;b<=0;second<=0;priv<=0;extra<=0;erase(0,4095);
  end else begin
    if(valid && !ready && !(&stalls))stalls<=stalls+1'b1;
    if(clear)begin
       if(start==finish)clear<=0;
       else start<=start+1'b1;
    end else if(valid)begin
       if(ch==27)begin state<=1;a<=0;b<=0;second<=0;extra<=0;priv<=0;end
       else if(state==1)state<=ch==91?2:0;
       else if(state==2)begin
          if(ch>=48 && ch<=57)begin
             if(second)b<=accum>255?255:accum[7:0];
             else a<=accum>255?255:accum[7:0];
          end else if(ch==59)begin extra<=second;second<=1;
`ifdef TL_COLOR
             b<=0;
`endif
          end
          else if(ch==63)priv<=1;
          else begin
             state<=0;
             if(priv)begin
                if(a==25 && (ch=="h" || ch=="l"))cursor<=ch=="h";
             end else if(!extra && ch!="m")begin
                wrap<=0;
                case(ch)
                 "A":y<=n>y?0:y-n;
                 "B":y<=n>LAST_Y-y?LAST_Y:y+n;
                 "C":x<=n>LAST_X-x?LAST_X:x+n;
                 "D":x<=n>x?0:x-n;
                 "G":x<=n>COLS?LAST_X:n-1;
                 "H","f":begin y<=n>ROWS?LAST_Y:n-1;x<=b==0?0:b>COLS?LAST_X:b-1;end
                 "J":case(a)
                    0:erase(pos,4095);
                    1:erase(0,pos);
                    2:erase(0,4095);
                 endcase
                 "K":case(a)
                    0:erase(pos,{y,7'd127});
                    1:erase({y,7'd0},pos);
                    2:erase({y,7'd0},{y,7'd127});
                 endcase
                endcase
             end
          end
       end else if(nextline)begin
          if(ch!=10)x<=0;
          wrap<=0;
          if(y==LAST_Y)begin top<=top+1'b1;erase({LAST_Y,7'd0},END_ROW);end
          else y<=y+1'b1;
       end else case(ch)
          13:begin x<=0;wrap<=0;end
          8:begin if(x!=0)x<=x-1'b1;wrap<=0;end
          9:begin x<=x>=COLS-8?LAST_X:{x[6:3]+1'b1,3'b0};wrap<=0;end
          default:if(printable)begin
            if(x==LAST_X)wrap<=1;else x<=x+1'b1;
          end
       endcase
    end
  end
 end
endmodule

// Hold each snapshot until the pixel domain acknowledges it.
module term_view(input clk,pclk,input [17:0] view,output reg [17:0] visible=0);
 reg [17:0] held=0;
 reg req=0,ack=0,ack_meta=0,ack_sync=0,req_meta=0,req_sync=0,late=0;
 always @(posedge clk)begin
    ack_meta<=ack;ack_sync<=ack_meta;
    if(req==ack_sync && held!=view)begin held<=view;req<=!req;end
 end
 always @(posedge pclk)begin
    req_meta<=req;req_sync<=req_meta;late<=req_sync;
    if(late!=ack)begin visible<=held;ack<=late;end
 end
endmodule
