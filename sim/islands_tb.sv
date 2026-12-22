// Exercise packet selection through the platform transmitter. Stop at the
// encoder inputs. No serializer or physical receiver model.
module islands;
    reg clk=0,pclk=0,rst=1,hold=0,req=0;
    reg [7:0] wd;
    wire run,dvi;
    wire [2:0] tap;
    reg finish_run=0;
    always #6 clk=~clk;
    always #5 pclk=~pclk;
    diagnostic test_mode(.clk(clk),.reset(rst),.hold(hold),.guest_reboot(1'b0),
        .req(req),.we(1'b1),.ca(16'hc81),.wd(wd),.ack(),.rd(),
        .report_we(finish_run),.report(32'h80000000),.reboot_pending(),.run(run),.dvi(dvi),.tap(tap));
    reg [10:0] x=0,y=0;
    reg [1:0] opt=0;
    reg [10:0] tick=0;
    always @(posedge pclk) begin
        opt<={opt[0],dvi};
        tick<=tick==1199?0:tick+1'b1;
        if(x==1535)begin x<=0;y<=y==639?0:y+1'b1;end
        else x<=x+1'b1;
    end
    gw_hdmi_tx #(.H_TOTAL(1536),.V_TOTAL(640)) video(
        .pclk(pclk),.sclk(1'b0),.rst(rst),.de(x<1024 && y<600),.hs(1'b1),.vs(1'b1),
        .x(x),.y(y),.rgb(24'd0),.hdmi_enable(!opt[1]),.speaker_dvi(1'b1),
        .sample_tick(tick==1199),.pcm_left(16'd0),.pcm_right(16'd0),
        .tmds_clk_p(),.tmds_clk_n(),.tmds_d_p(),.tmds_d_n());
    task automatic measure(input bit off);
        integer payload,active;
        begin
            @(negedge clk);wd=off?8'ha1:8'ha0;req=1;
            @(negedge clk);req=0;
            wait(run);
            payload=0;active=0;
            repeat(1536*640) begin
                @(negedge pclk);
                if(video.mode==3)payload++;
                if(video.mode==1)active++;
            end
            if(payload!=(off?0:20480) || active!=614400)$fatal(1,"packet count");
            $display("PASS dvi=%0d payload symbols=%0d active pixels=%0d",off,payload,active);
            @(negedge clk); finish_run=1;
            @(negedge clk); finish_run=0;
        end
    endtask
    initial begin
        repeat(8) @(negedge clk);rst=0;
        measure(1);measure(0);
        @(negedge clk);hold=1;
        @(negedge clk);hold=0;req=1;wd=8'ha3;
        repeat(20) @(negedge clk);
        if(run || tap || dvi || test_mode.busy || !test_mode.locked)$fatal(1,"lockout");
        $display("PASS hold restores defaults and locks out diagnostics");
        $finish;
    end
    initial #100000000 $fatal(1,"timeout");
endmodule
module OSER10 #(parameter GSREN="",LSREN="")(output Q,input D0,D1,D2,D3,D4,D5,D6,D7,D8,D9,PCLK,FCLK,RESET);
 assign Q=0;
endmodule
module TLVDS_OBUF(input I,output O,OB);
 assign O=I;assign OB=~I;
endmodule
module LUT1 #(parameter [1:0] INIT=0)(input I0,output F);
 assign F=INIT[I0];
endmodule
