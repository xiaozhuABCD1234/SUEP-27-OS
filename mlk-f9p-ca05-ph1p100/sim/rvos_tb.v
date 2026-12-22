`timescale 1ns/1ps
module tb;
    reg clk = 0, rst_n = 0, rx = 1;
    wire [3:0] led;
    wire tx;
    soc_top #(.CLOCK_HZ(24000), .UART_DIV(8)) dut(clk, rst_n, led, tx, rx);
    always #10 clk = ~clk;
    integer bitno, steps = 0;
    reg [7:0] ch;
    reg [111:0] line = 0;
    reg boot = 0, echo = 0, complete = 0;
    always @(posedge clk)
        if (dut.take_d && dut.we && dut.addr == 32'h0c200004 && dut.wdata == 10)
            complete <= 1;
    initial forever begin
        @(negedge tx);
        repeat (12) @(posedge clk);
        for (bitno = 0; bitno < 8; bitno = bitno + 1) begin
            ch[bitno] = tx;
            repeat (8) @(posedge clk);
        end
        if (tx !== 1) $fatal(1, "Bad stop bit");
        $write("%c", ch);
        line = {line[103:0], ch};
        if (line == {"Hello, RVOS!", 8'h0d, 8'h0a}) boot = 1;
        if (ch == 8'h5a) echo = 1;
        if (line[63:0] == {"RVOS A", 8'h0d, 8'h0a} ||
            line[63:0] == {"RVOS B", 8'h0d, 8'h0a}) begin
            if (!boot || led !== (steps % 2 ? 4'h3 : 4'hc) ||
                line[23:16] !== (steps % 2 ? "B" : "A")) $fatal(1, "Bad schedule");
            steps = steps + 1;
            if (steps == 4) begin
                if (!echo || !complete) $fatal(1, "No IRQ echo/complete");
                $display("PASS: RVOS preemption and PLIC UART echo");
                $finish;
            end
        end
    end
    integer n;
    reg [7:0] probe = "Z";
    initial begin
        wait(steps == 1);
        repeat (100) @(negedge clk);
        rx = 0;
        for (n = 0; n < 8; n = n + 1) begin
            repeat (8) @(negedge clk);
            rx = probe[n];
        end
        repeat (8) @(negedge clk);
        rx = 1;
    end
    initial begin
        repeat (4) @(negedge clk);
        rst_n = 1;
        repeat (120000) @(negedge clk);
        $fatal(1, "Timeout PC=%h cause=%h timer=%d cmp=%d", dut.ia,
               dut.cpu.CsrPlugin_mcause_exceptionCode, dut.mtime, dut.mtimecmp);
    end
endmodule
