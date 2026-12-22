#include <stdint.h>

#define MMIO(offset) (*(volatile uint32_t *)(0x10012000u + (offset)))
#define LED MMIO(0)
#define TICKS MMIO(4)
#define CLOCK_HZ MMIO(8)

static void send_byte(char ch) {
    volatile uint32_t *uart = (volatile uint32_t *)0x10000000u;
    while (!(uart[1] & 1u)) {}
    uart[0] = ch;
}

int main(void) {
    // Volatile operands keep the RV32M power-on check in the executable.
    volatile uint32_t a = 12345, b = 37;
    if (a * b != 456765 || a / b != 333 || a % b != 24) {
        LED = 0;
        for (;;) {}
    }
    const uint32_t interval = CLOCK_HZ / 4;
    const uint8_t pattern[] = {1, 2, 4, 8, 4, 2};
    for (;;) {
        for (unsigned i = 0; i < sizeof pattern; ++i) {
            LED = (~pattern[i]) & 15u;
            uint32_t start = TICKS;
            const char *msg = "RV32IM LED=";
            while (*msg) send_byte(*msg++);
            send_byte('0' + pattern[i]);
            send_byte('\r');
            send_byte('\n');
            while ((uint32_t)(TICKS - start) < interval) {}
        }
    }
}
