module watchdog;
    reg clk=0, reset=1, hold=0, wr=0, req=0, we=0;
    reg [23:0] addr=0;
    reg [15:0] ca=0;
    reg [7:0] wd=0;
    wire [1:0] status;
    wire ready, ack;
    wire [7:0] rd;
    reg [7:0] payload[0:511];
    always #1 clk=~clk;
    boot_stream dut(.clk(clk),.reset(reset),.hold(hold),.wr(wr),.addr(addr),
        .data(payload[addr[8:0]]),.ready(ready),.req(req),.we(we),.ca(ca),.wd(wd),
        .ack(ack),.rd(rd),.status(status),.pop(1'b0),.commit(1'b0),.reject(1'b0));
    task start(input [31:0] len);
        begin
            hold=0; wr=0; @(negedge clk);
            hold=1; @(negedge clk);
            for(integer j=0;j<4;j++) begin
                ca=16'hb04+j;req=1;we=0;@(negedge clk);
                if(!ack || rd!==0)$fatal(1,"uncleared length");
                we=1;wd=len>>(8*j);@(negedge clk);
            end
            req=0;we=0;
        end
    endtask
    task check(input [15:0] regno,input [7:0] val);
        begin
            req=1;ca=regno;we=0;@(negedge clk);
            if(!ack || rd!==val)$fatal(1,"bad receipt %h %h",ca,rd);
            req=0;
        end
    endtask
    integer cycles=0;
    always @(posedge clk) if(cycles++>1100000)$fatal(1,"watchdog failed");
    initial begin
        $readmemh(".work/stall.hex",payload);
        repeat(4) @(negedge clk);reset=0;
        start(32);check('hb1b,0);wr=1;
        for(integer i=0;i<32;i++)begin addr=i;@(negedge clk);end
        wr=0;check('hb1b,1);
        for(integer i=0;i<4;i++)check('hb1c+i,payload[i]);
        hold=0;check('hb1b,0);
        start(32);check('hb1b,0);payload[31]^=1;wr=1;
        for(integer i=0;i<32;i++)begin addr=i;@(negedge clk);end
        wr=0;check('hb1b,0);
        if(status!==2)$fatal;
        payload[31]^=1;
        $display("PASS TLX body CRC matches packer, receipt absent for partial, corrupt, released and reset streams");
        start(512); wr=1;
        for(integer i=0;i<512;i++)begin
            addr=i;@(posedge clk);
            while(!ready)@(posedge clk);
            @(negedge clk);
        end
        if(status!==2 || cycles<480000 || cycles>481000)$fatal(1,"full FIFO");
        $display("PASS stalled full FIFO drained 512 bytes, cycles=%0d",cycles);
        start(32);wr=1;
        for(integer i=0;i<32;i++) begin addr=i;@(negedge clk);end
        wr=0;hold=0;cycles=0;
        while(status==0)@(negedge clk);
        if(status!==2 || cycles!=48000)$fatal(1,"commit watchdog cycles=%0d",cycles);
        $display("PASS release without commit, cycles=%0d",cycles);
        $finish;
    end
endmodule
