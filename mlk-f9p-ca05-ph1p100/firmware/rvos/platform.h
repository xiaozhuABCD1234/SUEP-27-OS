#pragma once
#define MMIO(x) (*(volatile uint32_t *)(x))
#define CLINT_MSIP(hart) (0x02000000u + 4u * (hart))
#define MTIMECMP 0x02004000u
#define MTIME 0x0200bff8u
#define UART0_IRQ 10
#define UART_DATA MMIO(0x10000000u)
#define UART_STATUS MMIO(0x10000004u)
#define LED MMIO(0x10012000u)
#define CLOCK_HZ MMIO(0x10012008u)
