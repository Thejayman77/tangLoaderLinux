// The destructive test is available only before the first file hold.
// A hold resets the CPU and restores the production sampling controls.
module diagnostic(input clk,reset,hold,guest_reboot,req,we,
    input [15:0] ca,input [7:0] wd,output reg ack,output reg [7:0] rd,
    input report_we,input [31:0] report,output reg reboot_pending,
    output reg run,output reg dvi,output [2:0] tap);
    reg static_zero;
    reg [7:0] sequence_id;
    reg locked,busy,done,early,dynamic_en,pulse;
    reg [6:0] target,position;
    reg [20:0] timer;
    reg [16:0] errors[0:31];
    wire selected=req && ca[15:8]==8'h0c;
    assign tap={early,dynamic_en,pulse};
    always @(posedge clk) begin
        ack<=selected || (req && !we && ca==16'h0b0b);
        if(ca==16'h0b0b) rd<={7'b0,reboot_pending};
        else
        case(ca[7:0])
            8'h80: rd<={1'b0,target};
            8'h81: rd<={5'b0,static_zero,early,dvi};
            8'h82: rd<={4'b0,locked,done,run,busy};
            8'h83: rd<={1'b0,position};
            8'h84: rd<=sequence_id;
            8'h85: rd<=8'hd6;
            default: rd<=(!ca[7] && done) ?
                (ca[1] ? {7'b0,!ca[0] && errors[ca[6:2]][16]} :
                errors[ca[6:2]][ca[0]*8+:8]) : 0;
        endcase
        if(reset || hold) begin
            sequence_id<=0; static_zero<=0; locked<=!reset; reboot_pending<=0;
            busy<=0; run<=0; done<=0; dvi<=0; early<=0;
            dynamic_en<=0; pulse<=0; target<=0; position<=0; timer<=0;
        end else begin
            if(guest_reboot) reboot_pending<=1;
            if(!locked && !busy && selected && we) begin
                if(ca[7:0]==8'h80) target<=wd[6:0];
                if(ca[7:0]==8'h81 && wd[7:3]==5'h14 && (!wd[2] || target==0)) begin
                    sequence_id<=sequence_id+1'b1; static_zero<=wd[2];
                    early<=wd[1]; dvi<=wd[0]; busy<=1; done<=0;
                    dynamic_en<=0; pulse<=0; position<=0; timer<=0;
                end
            end
            if(busy && !run) begin
                timer<=timer+1'b1;
                if(timer==7 && !static_zero) dynamic_en<=1;
                if(dynamic_en && position!=target) begin
                    if(timer[2:0]==3) pulse<=1;
                    if(timer[2:0]==7) begin pulse<=0; position<=position+1'b1; end
                end
                // Let the transmitter latch the selected mode at blanking.
                if(&timer) run<=1;
            end
            if(run && report_we) begin
                if(report[31]) begin run<=0; busy<=0; done<=1; end
                else errors[report[21:17]]<=report[16:0];
            end
        end
    end
endmodule
