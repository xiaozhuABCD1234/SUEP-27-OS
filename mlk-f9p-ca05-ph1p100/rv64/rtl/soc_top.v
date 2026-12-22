`timescale 1ns/1ps
// PH1P100: one RV64IMAC hart, 4 KiB firmware RAM and 128 or 384 KiB RAM.
module soc_top #(parameter UART_DIV = 434, parameter RAM_KIB = 128) (
    input wire I_sysclk, input wire I_rstn, output reg [3:0] O_led,
    output wire O_uart_tx, input wire I_uart_rx
);
    wire clk = I_sysclk;
    reg [7:0] por = 8'hff;
    always @(posedge clk or negedge I_rstn)
        if (!I_rstn) por <= 8'hff;
        else por <= {por[6:0], 1'b0};
    wire reset = por[7];

    wire ic, istb, dc, dstb, dwe, ioc, iostb, iowe;
    wire [28:0] ia, da, ioa;
    wire [63:0] dw, iow;
    wire [7:0] iosel;
    reg iack, dack, ioack;
    reg [63:0] ticks, ioq, mtimecmp;
    reg mtip;
    wire [63:0] memq;
    VexiiRiscv cpu (
        .clk(clk), .reset(reset),
        .PrivilegedPlugin_logic_rdtime(ticks),
        .PrivilegedPlugin_logic_harts_0_int_m_timer(mtip),
        .PrivilegedPlugin_logic_harts_0_int_m_software(1'b0),
        .PrivilegedPlugin_logic_harts_0_int_m_external(1'b0),
        .PrivilegedPlugin_logic_harts_0_int_s_external(1'b0),
        .FetchL1WishbonePlugin_logic_bus_CYC(ic),
        .FetchL1WishbonePlugin_logic_bus_STB(istb),
        .FetchL1WishbonePlugin_logic_bus_ADR(ia),
        .FetchL1WishbonePlugin_logic_bus_ACK(iack),
        .FetchL1WishbonePlugin_logic_bus_DAT_MISO(memq),
        .FetchL1WishbonePlugin_logic_bus_ERR(1'b0),
        .LsuL1WishbonePlugin_logic_bus_CYC(dc),
        .LsuL1WishbonePlugin_logic_bus_STB(dstb),
        .LsuL1WishbonePlugin_logic_bus_ADR(da),
        .LsuL1WishbonePlugin_logic_bus_ACK(dack),
        .LsuL1WishbonePlugin_logic_bus_WE(dwe),
        .LsuL1WishbonePlugin_logic_bus_DAT_MISO(memq),
        .LsuL1WishbonePlugin_logic_bus_DAT_MOSI(dw),
        .LsuL1WishbonePlugin_logic_bus_ERR(1'b0),
        .LsuCachelessWishbonePlugin_logic_bridge_down_CYC(ioc),
        .LsuCachelessWishbonePlugin_logic_bridge_down_STB(iostb),
        .LsuCachelessWishbonePlugin_logic_bridge_down_ADR(ioa),
        .LsuCachelessWishbonePlugin_logic_bridge_down_ACK(ioack),
        .LsuCachelessWishbonePlugin_logic_bridge_down_WE(iowe),
        .LsuCachelessWishbonePlugin_logic_bridge_down_SEL(iosel),
        .LsuCachelessWishbonePlugin_logic_bridge_down_DAT_MISO(ioq),
        .LsuCachelessWishbonePlugin_logic_bridge_down_DAT_MOSI(iow),
        .LsuCachelessWishbonePlugin_logic_bridge_down_ERR(1'b0)
    );

    // One registered ACK per beat. Only cache-line transfers use these ports.
    // Both caches use 64-bit beats. The D-cache always writes complete words.
    wire idle = !reset && !iack && !dack;
    wire take_d = idle && dc && dstb;
    wire take_i = idle && !take_d && ic && istb;
    wire [31:0] addr = {take_d ? da : ia, 3'b000};
    wire boot = addr[31:12] == 20'h80000;
    localparam WORDS = RAM_KIB * 128;
    localparam ADDR_BITS = $clog2(WORDS);
    wire kernel = addr >= 32'h80200000 && addr < 32'h80200000 + RAM_KIB*1024;
    reg [63:0] boot_ram [0:511];
    reg [63:0] kernel_ram [0:WORDS-1];
    reg [63:0] boot_q, kernel_q;
    reg boot_sel;
    initial begin
        $readmemh("sbi.hex", boot_ram);
        $readmemh("kernel.hex", kernel_ram);
    end
    always @(posedge clk) begin
        iack <= take_i;
        dack <= take_d;
        boot_sel <= boot;
        if (take_d && dwe && boot) boot_ram[addr[11:3]] <= dw;
        if (take_d && dwe && kernel) kernel_ram[addr[ADDR_BITS+2:3]] <= dw;
        boot_q <= boot_ram[addr[11:3]];
        kernel_q <= kernel_ram[addr[ADDR_BITS+2:3]];
    end
    assign memq = boot_sel ? boot_q : kernel_q;

    // Uncached port: the upper 32-bit lane at UART+4 holds TX ready.
    wire take_io = !reset && !ioack && ioc && iostb;
    wire [31:0] io_addr = {ioa, 3'b000};
    wire write_lo = take_io && iowe && iosel[0];
    // Two-stage synchronizer and mid-bit sampling, including start/stop validation.
    reg [1:0] rx_sync;
    reg [3:0] phase;
    reg [15:0] delay_count;
    reg [7:0] shift;
    reg [7:0] fifo [0:63];
    reg [6:0] head, tail;
    wire rx_ready = head != tail;
    wire full = (head ^ tail) == 7'd64;
    wire pop = take_io && !iowe && iosel[0] && io_addr == 32'h10000000 && rx_ready;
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
                        fifo[head[5:0]] <= shift;
                        head <= head + 1'b1;
                    end
                end
            end
        end
    end

    reg [9:0] tx;
    reg [3:0] remaining;
    reg [15:0] baud_count;
    assign O_uart_tx = tx[0];
    always @(posedge clk) begin
        ioack <= take_io;
        case (io_addr)
            32'h10000000: ioq <= {30'b0, rx_ready, remaining == 0, 24'b0, fifo[tail[5:0]]};
            32'h10012000: ioq <= {60'b0, O_led};
            default: ioq <= 0;
        endcase
        if (reset) begin
            ticks <= 0;
            mtimecmp <= ~64'b0;
            mtip <= 0;
            tx <= 10'h3ff;
            remaining <= 0;
            baud_count <= 0;
            O_led <= 4'hf;
        end else begin
            ticks <= ticks + 1'b1;
            mtip <= ticks >= mtimecmp;
            if (write_lo && &iosel && io_addr == 32'h10012008)
                mtimecmp <= iow;
            if (write_lo && io_addr == 32'h10012000) O_led <= iow[3:0];
            if (remaining == 0) begin
                if (write_lo && io_addr == 32'h10000000) begin
                    tx <= {1'b1, iow[7:0], 1'b0};
                    remaining <= 10;
                    baud_count <= UART_DIV - 1;
                end
            end else if (baud_count == 0) begin
                tx <= {1'b1, tx[9:1]};
                remaining <= remaining - 1'b1;
                baud_count <= UART_DIV - 1;
            end else baud_count <= baud_count - 1'b1;
        end
    end
endmodule
