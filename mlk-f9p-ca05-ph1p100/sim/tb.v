`timescale 1ns/1ps
module tb;
    reg clk = 0, rst_n = 0;
    wire [3:0] led;
    wire uart;
    soc_top #(.CLOCK_HZ(16000), .UART_DIV(4)) dut(clk, rst_n, led, uart, 1'b1);
    reg [7:0] ch;
    integer bitno, received = 0;
    reg [111:0] line;
    initial forever begin
        @(negedge uart);
        repeat (6) @(posedge clk);
        for (bitno = 0; bitno < 8; bitno = bitno + 1) begin
            ch[bitno] = uart;
            repeat (4) @(posedge clk);
        end
        if (uart !== 1) $fatal(1, "Bad stop bit");
        line = {line[103:0], ch};
        received = received + 1;
        if (received == 14 && line !== {"RV32IM LED=1", 8'h0d, 8'h0a})
            $fatal(1, "Unexpected UART line %h", line);
    end
    always #10 clk = ~clk;
    integer steps = 0;
    reg [3:0] expected [0:6];
    initial begin
        expected[0]=14; expected[1]=13; expected[2]=11; expected[3]=7;
        expected[4]=11; expected[5]=13; expected[6]=14;
        repeat (4) @(negedge clk);
        rst_n = 1;
        repeat (50000) @(negedge clk);
        $fatal(1, "Timeout, PC word address=%h LED=%h", dut.ia, led);
    end
    always @(posedge clk) if (dut.take_d && dut.we && dut.addr == 32'h10012000) begin
        $display("GPIO write %h at tick %d", dut.wdata, dut.mtime);
        if (dut.wdata[3:0] !== expected[steps]) $fatal(1, "Unexpected output");
        steps = steps + 1;
        if (steps == 7) begin
            if (received < 84) $fatal(1, "Missing UART bytes");
            $display("PASS: RV32IM LED ping-pong");
            $finish;
        end
    end
endmodule
