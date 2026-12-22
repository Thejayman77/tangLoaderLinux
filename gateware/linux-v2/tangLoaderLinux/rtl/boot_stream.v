// External to guest reset. One ready/valid handshake per shell byte.
// Frame = CRC32(body), "TLX1", kernel length, DTB length, SBI length,
// kernel, DTB, SBI. First two payloads are padded to four-byte boundaries
// by the packer and their lengths include that padding. All fields LE.
module boot_stream #(parameter STALL_LIMIT=480000, COMMIT_LIMIT=48000)(
    input clk, reset, hold, input wr, input [23:0] addr, input [7:0] data,
    output ready, input req,we, input [15:0] ca, input [7:0] wd,
    output reg ack, output reg [7:0] rd, output [1:0] status,
    output [31:0] word, output [31:0] flags, input pop, commit, reject);
    reg held, active, committed, failed;
    reg [31:0] length, expected, crc;
    reg [3:0] written;
    reg [23:0] seen;
    reg [23:0] pack_bytes;
    reg [31:0] fifo[0:15];
    reg [4:0] front, back;
    reg [19:0] watchdog;
    wire full = (front ^ back)==16;
    wire empty = front==back;
    wire legal = &written && length>20 && length<=32'h800000;
    wire done = legal && seen==length[23:0];
    wire last = legal && seen+1'b1==length[23:0];
    wire discard = !active || failed || !legal || done || !hold || addr[23];
    wire finishing = seen[1:0]==3 || last;
    wire hash_ready,hash_valid;
    wire [255:0] digest;
    assign ready = discard || (hash_ready && (!full || !finishing));
    wire take = wr && ready && !discard;
`ifdef TL_BOOT_SHA
    boot_sha sha(clk,reset || !hold || !held,take,last,data,hash_ready,hash_valid,digest);
    wire sha_hit=!we && (ca==16'hb1a || ca[15:5]==11'h05c);
    wire [7:0] sha_data=ca==16'hb1a ?
        {7'd0,hash_valid && active && hold && done && !failed} :
        digest[255-8*ca[4:0]-:8];
`else
    assign hash_ready=1;
    wire sha_hit=0;
    wire [7:0] sha_data=0;
`endif
    wire [31:0] assembled = (seen[1:0]==0) ? {24'b0,data} :
                            (seen[1:0]==1) ? {16'b0,data,pack_bytes[7:0]} :
                            (seen[1:0]==2) ? {8'b0,data,pack_bytes[15:0]} :
                                             {data,pack_bytes};
    assign word = fifo[front[3:0]];
    assign status = {failed,active && !hold && committed && !failed};
    // flags[31:8] exact length, [5:3] head byte count, [2:1] status, [0] valid
    wire [2:0] bytes = done && front+5'd1==back && length[1:0]!=0 ?
                       {1'b0,length[1:0]} : 3'd4;
    assign flags = {length[23:0],2'b0,bytes,status,!empty && !failed};
    function [31:0] update;
        input [31:0] state;
        input [7:0] b;
        integer j;
        begin
            update=state ^ {24'b0,b};
            for(j=0;j<8;j=j+1)
                update=(update>>1) ^ (update[0]?32'hedb88320:0);
        end
    endfunction
    localparam [255:0] MESSAGE = {"Linux bundle load failed",64'b0};
    wire len_reg = ca[15:2]==14'h2c1;
    wire message_reg = ca[15:5]==11'h059;
    // The TLX header contains the expected CRC. Report only the independently
    // accumulated body CRC and mark it usable only after complete ingestion.
    wire crc_reg=ca[15:2]==14'h2c7;
    wire receipt=ca==16'hb1b;
    wire waiting = active && !failed && !committed && (!hold || (full && !pop));
    always @(posedge clk) begin
        held<=hold;
        ack<=req && (len_reg || message_reg || crc_reg || receipt || sha_hit);
        rd<=sha_hit ? sha_data : receipt ? {7'd0,active && hold && done && !failed} :
            crc_reg ? ~crc[ca[1:0]*8+:8] : len_reg ? length[ca[1:0]*8+:8] : MESSAGE[255-ca[4:0]*8-:8];
        if(reset || (hold && !held)) begin
            active<=!reset;
            if(reset) held<=0;
            length<=0; written<=0; seen<=0; front<=0; back<=0;
            failed<=0; committed<=0; watchdog<=0; crc<=32'hffffffff;
        end else if(active && !failed && !committed) begin
            if(req && we && len_reg && hold) begin
                if(seen!=0) failed<=1;
                else begin
                    length[ca[1:0]*8+:8]<=wd;
                    written[ca[1:0]]<=1;
                end
            end
            if(wr && hold && !addr[23] && !legal) failed<=1;
            if(take) begin
                if(addr!=seen) failed<=1;
                seen<=seen+1'b1;
                pack_bytes<=assembled[23:0];
                if(seen<4) begin
                    if(seen==3) expected<=assembled;
                end else begin
                    crc<=update(crc,data);
                    if(last && ~update(crc,data)!=expected) failed<=1;
                    if(finishing) begin
                        fifo[back[3:0]]<=assembled;
                        back<=back+1'b1;
                    end
                end
            end
            if(pop && !empty) front<=front+1'b1;
            if(!hold && !done) failed<=1;
            if(reject) failed<=1;
            if(commit) begin
                if(done && empty) committed<=1;
                else failed<=1;
            end
            if(waiting) begin
                if(watchdog>=(hold ? STALL_LIMIT-1 : COMMIT_LIMIT-1)) failed<=1;
                else watchdog<=watchdog+1'b1;
            end else watchdog<=0;
        end
    end
endmodule
