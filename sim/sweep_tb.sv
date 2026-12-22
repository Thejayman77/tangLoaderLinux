module sweep;
    reg clk=0, hold=0, request=0, write=0, platform_reset=1;
    wire reset, ack, bus, evict;
    reg [29:0] address;
    reg [31:0] backing;
    wire [31:0] data;
    integer hits=0, misses=0;
    always #5 clk=~clk;
    guest_reset controller(clk,platform_reset,hold,reset);
    l2 dut(.sys_clk(clk),.sys_rst(reset),.m_adr(address),.m_dat_w(32'haabbccdd),
        .m_dat_r(data),.m_sel(4'hf),.m_cyc(request),.m_stb(request),.m_ack(ack),
        .m_we(write),.m_cti(3'b0),.s_dat_r({4{backing}}),.s_cyc(bus),.s_ack(1'b1),
        .s_we(evict),.s_cti(3'b0));
    task word_at(input integer index, input wr, input [31:0] expected, input miss);
        reg seen;
        begin
            address=30'h10000000+index; write=wr; request=1; seen=0;
            do begin
                @(negedge clk);
                if(reset || (bus && evict)) $fatal(1,"unexpected reset/eviction");
                seen=seen|bus;
            end while(!ack);
            if(!wr && data!==expected) $fatal(1,"stale word %h at %h",data,address);
            if(seen!==miss) $fatal(1,"unexpected hit/miss");
            if(seen) misses=misses+1; else hits=hits+1;
            @(negedge clk); request=0;
        end
    endtask
    initial begin #50000; $fatal(1,"timeout"); end
    initial begin
        repeat(3) @(negedge clk); platform_reset=0;
        for(integer pass=0;pass<4;pass=pass+1) begin
            if(pass!=0) begin hold=1; @(negedge clk); end
            repeat(8) begin
                if(!reset) $fatal(1,"short reset");
                @(negedge clk);
            end
            if(reset) $fatal(1,"long reset");
            backing=32'h12340000+pass;
            for(integer i=0;i<32;i=i+1) word_at(i,0,backing,i%4==0);
            for(integer i=0;i<32;i=i+1) word_at(i,1,0,0);
            for(integer i=0;i<32;i=i+1) word_at(i,0,32'haabbccdd,0);
            hold=0; @(negedge clk);
        end
        $display("PASS: cold + 3 warm starts, all 8 indices, hits=%0d misses=%0d",hits,misses);
        $finish;
    end
endmodule
