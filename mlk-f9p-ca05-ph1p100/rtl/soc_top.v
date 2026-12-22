`timescale 1ns/1ps
module soc_top #(parameter [31:0] CLOCK_HZ = 50000000, parameter UART_DIV = 434) (
    input wire I_sysclk, input wire I_rstn, output reg [3:0] O_led, output wire O_uart_tx, input wire I_uart_rx
);
    wire clk = I_sysclk;
    reg [7:0] por = 8'hff;
    always @(posedge clk or negedge I_rstn)
        if (!I_rstn) por <= 8'hff;
        else por <= {por[6:0], 1'b0};
    wire reset = por[7];

    wire ic, istb, dc, dstb, we;
    wire [29:0] ia, da;
    wire [31:0] wdata;
    wire [3:0] sel;
    reg iack, dack;
    reg [31:0] io_data;
    reg [63:0] mtime, mtimecmp;
    reg msip;
    reg [2:0] irq_priority, threshold;
    reg enabled, claimed;
    wire rx_ready;
    wire pending = rx_ready && !claimed;
    wire irq = pending && enabled && irq_priority > threshold;
    reg io_read;
    wire [31:0] ram_data;

    VexRiscv cpu (
        .clk(clk), .reset(reset), .externalResetVector(32'h80000000),
        .timerInterrupt(mtime >= mtimecmp), .softwareInterrupt(msip),
        .externalInterruptArray({31'b0, irq}),
        .iBusWishbone_CYC(ic), .iBusWishbone_STB(istb), .iBusWishbone_ACK(iack),
        .iBusWishbone_ADR(ia), .iBusWishbone_DAT_MISO(ram_data), .iBusWishbone_ERR(1'b0),
        .dBusWishbone_CYC(dc), .dBusWishbone_STB(dstb), .dBusWishbone_ACK(dack),
        .dBusWishbone_ADR(da), .dBusWishbone_WE(we), .dBusWishbone_SEL(sel),
        .dBusWishbone_DAT_MOSI(wdata), .dBusWishbone_ERR(1'b0),
        .dBusWishbone_DAT_MISO(io_read ? io_data : ram_data)
    );

    // A registered ACK completes one Wishbone beat. Data wins simultaneous requests.
    wire idle = !reset && !iack && !dack;
    wire take_d = idle && dc && dstb;
    wire take_i = idle && !take_d && ic && istb;
    wire [31:0] addr = {take_d ? da : ia, 2'b00};
    wire in_ram = addr[31:17] == 15'h4000;
    wire [14:0] index = addr[16:2];
    wire [3:0] wen = (take_d && in_ram && we) ? sel : 4'b0;
    // 8N1 UART. Software polls bit 0 before sending each byte.
    reg [9:0] tx;
    reg [3:0] remaining;
    reg [15:0] baud_count;
    assign O_uart_tx = tx[0];
    always @(posedge clk) begin
        if (reset) begin
            tx <= 10'h3ff;
            remaining <= 0;
            baud_count <= 0;
        end else if (remaining == 0) begin
            if (take_d && we && sel[0] && addr == 32'h10000000) begin
                tx <= {1'b1, wdata[7:0], 1'b0};
                remaining <= 10;
                baud_count <= UART_DIV - 1;
            end
        end else if (baud_count == 0) begin
            tx <= {1'b1, tx[9:1]};
            remaining <= remaining - 1'b1;
            baud_count <= UART_DIV - 1;
        end else baud_count <= baud_count - 1'b1;
    end

    // Two-stage synchronizer and mid-bit sampling, including start/stop validation.
    reg [1:0] rx_sync;
    reg [3:0] phase;
    reg [15:0] delay_count;
    reg [7:0] shift;
    reg [7:0] fifo [0:15];
    reg [4:0] head, tail;
    assign rx_ready = head != tail;
    wire full = (head ^ tail) == 5'd16;
    wire pop = take_d && !we && addr == 32'h10000000 && rx_ready;
    always @(posedge clk) begin
        rx_sync <= {rx_sync[0], I_uart_rx};
        if (reset) begin
            phase <= 0;
            head <= 0;
            tail <= 0;
        end else begin
            if (pop) tail <= tail + 1'b1;
            if (phase == 0) begin
                if (!rx_sync[1]) begin
                    phase <= 1;
                    delay_count <= UART_DIV / 2 - 1;
                end
            end else if (delay_count != 0) delay_count <= delay_count - 1'b1;
            else begin
                delay_count <= UART_DIV - 1;
                phase <= phase + 1'b1;
                if (phase == 1) begin
                    if (rx_sync[1]) phase <= 0;
                end else if (phase <= 9) shift <= {rx_sync[1], shift[7:1]};
                else begin
                    phase <= 0;
                    if (rx_sync[1] && (!full || pop)) begin
                        fifo[head[3:0]] <= shift;
                        head <= head + 1'b1;
                    end
                end
            end
        end
    end

    // Hart 0 CLINT and UART-only PLIC (source 10, machine context).
    wire claim = enabled && pending && irq_priority != 0;
    always @(posedge clk) begin
        if (reset) begin
            mtime <= 0;
            mtimecmp <= ~64'b0;
            msip <= 0;
            irq_priority <= 0;
            threshold <= 0;
            enabled <= 0;
            claimed <= 0;
        end else begin
            mtime <= mtime + 1'b1;
            if (take_d && we && sel == 4'hf) begin
                case (addr)
                    32'h02000000: msip <= wdata[0];
                    32'h02004000: mtimecmp[31:0] <= wdata;
                    32'h02004004: mtimecmp[63:32] <= wdata;
                    32'h0c000028: irq_priority <= wdata[2:0];
                    32'h0c002000: enabled <= wdata[10];
                    32'h0c200000: threshold <= wdata[2:0];
                    32'h0c200004: if (wdata == 10) claimed <= 0;
                    default: ;
                endcase
            end
            if (take_d && !we && addr == 32'h0c200004 && claim) claimed <= 1;
        end
    end

    always @(posedge clk) begin
        iack <= take_i;
        dack <= take_d;
        io_read <= !in_ram;
        case (addr)
            32'h02000000: io_data <= {31'b0, msip};
            32'h02004000: io_data <= mtimecmp[31:0];
            32'h02004004: io_data <= mtimecmp[63:32];
            32'h0200bff8: io_data <= mtime[31:0];
            32'h0200bffc: io_data <= mtime[63:32];
            32'h0c000028: io_data <= {29'b0, irq_priority};
            32'h0c001000: io_data <= {21'b0, pending, 10'b0};
            32'h0c002000: io_data <= {21'b0, enabled, 10'b0};
            32'h0c200000: io_data <= {29'b0, threshold};
            32'h0c200004: io_data <= claim ? 32'd10 : 0;
            32'h10000000: io_data <= rx_ready ? {24'b0, fifo[tail[3:0]]} : 0;
            32'h10000004: io_data <= {30'b0, rx_ready, remaining == 0};
            32'h10012000: io_data <= {28'b0, O_led};
            32'h10012004: io_data <= mtime[31:0];
            32'h10012008: io_data <= CLOCK_HZ;
            default: io_data <= 0;
        endcase
        if (reset) begin
            O_led <= 4'hf;
        end else begin
            if (take_d && we && sel[0] && addr == 32'h10012000)
                O_led <= wdata[3:0];
        end
    end

    reg [31:0] ram [0:32767];
    initial $readmemh("firmware.hex", ram);
    reg [31:0] q;
    always @(posedge clk) begin
        if (wen[0]) ram[index][7:0]   <= wdata[7:0];
        if (wen[1]) ram[index][15:8]  <= wdata[15:8];
        if (wen[2]) ram[index][23:16] <= wdata[23:16];
        if (wen[3]) ram[index][31:24] <= wdata[31:24];
        q <= ram[index];
    end
    assign ram_data = q;
endmodule
