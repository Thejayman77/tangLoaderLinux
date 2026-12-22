// SHA-256 over the exact TLX stream including the four CRC bytes.
// A paused SPI source holds the next byte while the compressor is busy.
module boot_sha(input clk,clear,take,last,input [7:0] data,
                output ready,output reg valid,output reg [255:0] digest);
    localparam [2:0] INPUT_BYTES=0, ROUND0=1, ROUND1=2, ROUND2=3, ROUND3=4, ADD=5, FINISHED=6;
    reg [2:0] state;
    reg [5:0] index_,round;
    reg [26:0] bits;
    reg padding,marker,final_block;
    reg [511:0] w;
    reg [31:0] a,b,c,d,e,f,g,h;
    reg [31:0] x,y,z,u,v,t1,t2;
    reg [31:0] k;
    always @* case(round)
        6'd0: k=32'h428a2f98;
        6'd1: k=32'h71374491;
        6'd2: k=32'hb5c0fbcf;
        6'd3: k=32'he9b5dba5;
        6'd4: k=32'h3956c25b;
        6'd5: k=32'h59f111f1;
        6'd6: k=32'h923f82a4;
        6'd7: k=32'hab1c5ed5;
        6'd8: k=32'hd807aa98;
        6'd9: k=32'h12835b01;
        6'd10: k=32'h243185be;
        6'd11: k=32'h550c7dc3;
        6'd12: k=32'h72be5d74;
        6'd13: k=32'h80deb1fe;
        6'd14: k=32'h9bdc06a7;
        6'd15: k=32'hc19bf174;
        6'd16: k=32'he49b69c1;
        6'd17: k=32'hefbe4786;
        6'd18: k=32'h0fc19dc6;
        6'd19: k=32'h240ca1cc;
        6'd20: k=32'h2de92c6f;
        6'd21: k=32'h4a7484aa;
        6'd22: k=32'h5cb0a9dc;
        6'd23: k=32'h76f988da;
        6'd24: k=32'h983e5152;
        6'd25: k=32'ha831c66d;
        6'd26: k=32'hb00327c8;
        6'd27: k=32'hbf597fc7;
        6'd28: k=32'hc6e00bf3;
        6'd29: k=32'hd5a79147;
        6'd30: k=32'h06ca6351;
        6'd31: k=32'h14292967;
        6'd32: k=32'h27b70a85;
        6'd33: k=32'h2e1b2138;
        6'd34: k=32'h4d2c6dfc;
        6'd35: k=32'h53380d13;
        6'd36: k=32'h650a7354;
        6'd37: k=32'h766a0abb;
        6'd38: k=32'h81c2c92e;
        6'd39: k=32'h92722c85;
        6'd40: k=32'ha2bfe8a1;
        6'd41: k=32'ha81a664b;
        6'd42: k=32'hc24b8b70;
        6'd43: k=32'hc76c51a3;
        6'd44: k=32'hd192e819;
        6'd45: k=32'hd6990624;
        6'd46: k=32'hf40e3585;
        6'd47: k=32'h106aa070;
        6'd48: k=32'h19a4c116;
        6'd49: k=32'h1e376c08;
        6'd50: k=32'h2748774c;
        6'd51: k=32'h34b0bcb5;
        6'd52: k=32'h391c0cb3;
        6'd53: k=32'h4ed8aa4a;
        6'd54: k=32'h5b9cca4f;
        6'd55: k=32'h682e6ff3;
        6'd56: k=32'h748f82ee;
        6'd57: k=32'h78a5636f;
        6'd58: k=32'h84c87814;
        6'd59: k=32'h8cc70208;
        6'd60: k=32'h90befffa;
        6'd61: k=32'ha4506ceb;
        6'd62: k=32'hbef9a3f7;
        6'd63: k=32'hc67178f2;
    endcase
    wire [31:0] w1=w[479:448],w14=w[63:32];
    wire [31:0] s0={w1[6:0],w1[31:7]}^{w1[17:0],w1[31:18]}^(w1>>3);
    wire [31:0] s1={w14[16:0],w14[31:17]}^{w14[18:0],w14[31:19]}^(w14>>10);
    wire [31:0] big0={a[1:0],a[31:2]}^{a[12:0],a[31:13]}^{a[21:0],a[31:22]};
    wire [31:0] big1={e[5:0],e[31:6]}^{e[10:0],e[31:11]}^{e[24:0],e[31:25]};
    wire [31:0] maj=(a&b)^(b&c)^(a&c),ch=(e&f)^(~e&g);
    assign ready=state==INPUT_BYTES && !padding;
    // The final length fits in 27 bits (8 MiB loader limit).
    wire [7:0] padbyte=marker ? 8'h80 :
        !final_block ? 0 : index_==60 ? {5'b0,bits[26:24]} :
        index_==61 ? bits[23:16] : index_==62 ? bits[15:8] :
        index_==63 ? bits[7:0] : 0;
    always @(posedge clk) begin
        if(clear) begin
            state<=INPUT_BYTES; valid<=0; padding<=0; marker<=0; final_block<=0;
            index_<=0; bits<=0;
            digest<=256'h6a09e667bb67ae853c6ef372a54ff53a510e527f9b05688c1f83d9ab5be0cd19;
        end else case(state)
        INPUT_BYTES: if(take || padding) begin
            w<={w[503:0],padding ? padbyte : data};
            if(!padding) begin
                bits<=bits+8;
                if(last) begin
                    padding<=1;marker<=1;final_block<=index_<55;
                end
            end else marker<=0;
            index_<=index_+1'b1;
            if(index_==63) begin
                {a,b,c,d,e,f,g,h}<=digest;
                round<=0;state<=ROUND0;
            end
        end
        ROUND0: begin
            x<=h+k; y<=big1+ch; t2<=big0+maj;
            u<=w[511:480]+s0; v<=w[223:192]+s1;
            state<=ROUND1;
        end
        ROUND1: begin
            z<=x+y; w<={w[479:0],u+v}; x<=w[511:480];
            state<=ROUND2;
        end
        ROUND2: begin t1<=z+x;state<=ROUND3;end
        ROUND3: begin
            {a,b,c,d,e,f,g,h}<={t1+t2,a,b,c,d+t1,e,f,g};
            round<=round+1'b1;state<=round==63 ? ADD : ROUND0;
        end
        ADD: begin
            digest<={digest[223:0],digest[255:224]+a};
            {a,b,c,d,e,f,g,h}<={b,c,d,e,f,g,h,a};
            round<=round+1'b1;
            if(round==7) begin
                if(final_block) begin valid<=1;state<=FINISHED;end
                else begin state<=INPUT_BYTES;final_block<=padding;end
            end
        end
        default: state<=FINISHED;
        endcase
    end
endmodule
