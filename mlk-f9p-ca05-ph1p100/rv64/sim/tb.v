`timescale 1ns/1ps
module tb #(parameter UART_DIV = 8, parameter BOOTS = 1, parameter CHAPTER = 1);
    reg clk = 0, rst_n = 0;
    wire [3:0] led;
    wire tx;
    reg rx = 1;
    event prompt;
    reg [7:0] previous;
    reg [7:0] commands [0:255];
    integer pos;
    task automatic send_byte(input [7:0] data);
        integer bit_no;
        begin
            rx = 0;
            repeat (UART_DIV) @(negedge clk);
            for (bit_no = 0; bit_no < 8; bit_no = bit_no + 1) begin
                rx = data[bit_no];
                repeat (UART_DIV) @(negedge clk);
            end
            rx = 1;
            repeat (UART_DIV) @(negedge clk);
        end
    endtask
    initial if (CHAPTER == 7) begin
        $readmemh("commands.hex", commands);
        repeat (BOOTS) begin
            pos = 0;
            while (commands[pos] != 0) begin
                @prompt;
                do begin
                    send_byte(commands[pos]);
                    pos = pos + 1;
                end while (commands[pos-1] != 13);
            end
        end
    end
    soc_top #(.UART_DIV(UART_DIV)) dut(clk, rst_n, led, tx, rx);
    always #10 clk = ~clk;
    reg saw_s = 0, saw_u = 0;
    always @(posedge clk) begin
        if (!dut.reset && (dut.take_d || dut.take_i) && !(dut.boot || dut.kernel))
            $fatal(1, "Unknown memory address %h", dut.addr);
        if (dut.reset) saw_u <= 0;
        else if (dut.cpu.PrivilegedPlugin_logic_harts_0_privilege == 3'b000) saw_u <= 1;
        if (dut.reset) saw_s <= 0;
        else if (dut.cpu.PrivilegedPlugin_logic_harts_0_privilege == 3'b001) saw_s <= 1;
        if (!dut.reset && led == 0) $fatal(1, "SBI failure");
    end
    integer n;
    reg [7:0] ch;
    initial forever begin
        @(negedge tx);
        repeat (UART_DIV + UART_DIV/2) @(posedge clk);
        for (n = 0; n < 8; n = n + 1) begin
            ch[n] = tx;
            repeat (UART_DIV) @(posedge clk);
        end
        if (tx !== 1 || ^ch === 1'bx) $fatal(1, "Invalid UART frame");
        $write("%c", ch);
        $fflush();
        if (previous == "$" && ch == " ") -> prompt;
        previous = ch;
    end
    initial begin
        repeat (BOOTS) begin
            repeat (8) @(negedge clk);
            rst_n = 1;
            wait(led == 4'h5);
            wait(dut.remaining == 0);
            if (!saw_s) $fatal(1, "No S-mode execution");
            if (CHAPTER >= 2 && !saw_u) $fatal(1, "No U-mode execution");
            $display("PASS: M -> S -> SBI shutdown");
            @(negedge clk);
            rst_n = 0;
        end
        $finish;
    end
    initial begin
        repeat (BOOTS * ((CHAPTER >= 2 ? 30000000 : 600000) + 18000 * UART_DIV)) @(negedge clk);
        $fatal(1, "Timeout fetch=%h data=%h leds=%h", {dut.ia,3'b0}, {dut.da,3'b0}, led);
    end
endmodule
