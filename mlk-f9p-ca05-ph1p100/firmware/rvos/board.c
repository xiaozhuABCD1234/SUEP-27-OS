#include "os.h"

extern void schedule(void);

void uart_init(void)
{
    // Allow TX to idle high after FPGA reconfiguration before the first frame.
    uint32_t start = MMIO(MTIME);
    uint32_t settle = CLOCK_HZ / 20;
    while ((uint32_t)(MMIO(MTIME) - start) < settle) {}
}

int uart_putc(char ch)
{
    while (!(UART_STATUS & 1)) {}
    UART_DATA = (uint8_t)ch;
    return ch;
}

void uart_puts(char *s)
{
    while (*s) uart_putc(*s++);
}

void panic(char *s)
{
    w_mie(0);
    LED = 0;
    uart_puts("PANIC ");
    uart_puts(s);
    for (;;) {}
}

void plic_init(void)
{
    MMIO(0x0c000028u) = 1;
    MMIO(0x0c002000u) = 1u << UART0_IRQ;
    MMIO(0x0c200000u) = 0;
    // LiteX VexRiscv has an additional mask in front of MEIP.
    asm volatile("csrw 0xbc0, %0" :: "r"(1u) : "memory");
    w_mie(r_mie() | MIE_MEIE);
}

int plic_claim(void) { return MMIO(0x0c200004u); }
void plic_complete(int irq) { MMIO(0x0c200004u) = irq; }

void uart_isr(void)
{
    // Bound interrupt work even when the host transmits continuously.
    for (unsigned i = 0; i < 16 && (UART_STATUS & 2); ++i)
        uart_putc((char)UART_DATA);
}

static void arm_timer(void)
{
    uint32_t hi, lo;
    do {
        hi = MMIO(MTIME + 4);
        lo = MMIO(MTIME);
    } while (hi != MMIO(MTIME + 4));
    uint64_t deadline = (((uint64_t)hi << 32) | lo) + CLOCK_HZ / 2;
    // Avoid transient expiry between the two RV32 stores.
    MMIO(MTIMECMP) = ~0u;
    MMIO(MTIMECMP + 4) = deadline >> 32;
    MMIO(MTIMECMP) = (uint32_t)deadline;
}

void timer_init(void)
{
    arm_timer();
    w_mie(r_mie() | MIE_MTIE);
}

static volatile uint32_t tick;

void timer_handler(void)
{
    arm_timer();
    ++tick;
    schedule();
}

static void worker(unsigned id)
{
    uint32_t last = ~0u;
    for (;;) {
        uint32_t now = tick;
        if (last == now) continue;
        last = now;
        LED = id ? 3 : 12;
        uart_puts(id ? "RVOS B\r\n" : "RVOS A\r\n");
    }
}

static void task_a(void) { worker(0); }
static void task_b(void) { worker(1); }

void os_main(void)
{
    if (task_create(task_a) || task_create(task_b)) panic("task_create");
}
