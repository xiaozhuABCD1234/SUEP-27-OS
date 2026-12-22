#include "os.h"

extern void trap_vector(void);
extern void uart_isr(void);
extern void timer_handler(void);
extern void schedule(void);

void trap_init()
{
	/*
	 * set the trap-vector base-address for machine-mode
	 */
	w_mtvec((reg_t)trap_vector);
}

static void external_interrupt_handler(void)
{
    int irq = plic_claim();
    if (!irq) return;
    if (irq != UART0_IRQ) panic("IRQ");
    uart_isr();
    plic_complete(irq);
}

reg_t trap_handler(reg_t epc, reg_t cause)
{
    if (!(cause & MCAUSE_MASK_INTERRUPT)) panic("exception");
    switch (cause & MCAUSE_MASK_ECODE) {
    case 3:
        MMIO(CLINT_MSIP(0)) = 0;
        schedule();
    case 7:
        timer_handler();
        break;
    case 11:
        external_interrupt_handler();
        break;
    default:
        panic("trap");
    }
    return epc;
}
