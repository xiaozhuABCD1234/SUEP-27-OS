# Single hart, rCore chapters 1 and 2. No device tree or timer service.
.equ UART, 0x10000000
.equ LED,  0x10012000
.section .text.init, "ax"
.globl _start
_start:
    csrw mie, zero
#if CHAPTER == 2
    # Delegate illegal instruction, store access fault and U-mode ECALL.
    # S-mode ECALL (cause 9) must still reach the M-mode SBI handler.
    li t0, (1 << 2) | (1 << 7) | (1 << 8)
    csrw medeleg, t0
#else
    csrw medeleg, zero
#endif
    csrw mideleg, zero
    csrw satp, zero
    la t0, trap
    csrw mtvec, t0
    la t0, stack_top
    csrw mscratch, t0
    li t0, LED
    li t1, 0xe
    sw t1, 0(t0)
    # Keep the serial line idle while the FTDI receiver settles after JTAG.
    li t0, 8192
1:  addi t0, t0, -1
    bnez t0, 1b
    la a0, banner
    call puts
    li t0, 0x80200000
    csrw mepc, t0
    li t0, 1 << 11             # mstatus.MPP = Supervisor
    csrw mstatus, t0
    li a0, 0
    li a1, 0
    mret

.balign 4
trap:
    csrrw sp, mscratch, sp
    addi sp, sp, -16
    sd t0, 0(sp)
    sd t1, 8(sp)
    csrr t0, mcause
    li t1, 9                    # environment call from S-mode
    bne t0, t1, fail
    li t0, 1                    # legacy console_putchar
    beq a7, t0, putchar
    li t0, 0x53525354           # SRST, system_reset(Shutdown, NoReason)
    bne a7, t0, fail
    bnez a6, fail
    bnez a0, fail
    bnez a1, fail
    la a0, success
    call puts
    li t1, 0x5
    j halt
putchar:
    li t0, UART
1:  lw t1, 4(t0)
    andi t1, t1, 1
    beqz t1, 1b
    sw a0, 0(t0)
    li a0, 0
    csrr t0, mepc
    addi t0, t0, 4             # ECALL always occupies four bytes
    csrw mepc, t0
    ld t0, 0(sp)
    ld t1, 8(sp)
    addi sp, sp, 16
    csrrw sp, mscratch, sp
    mret
fail:
    la a0, failure
    call puts
    li t1, 0x0
halt:
    li t0, LED
    sw t1, 0(t0)
1:  j 1b

# Used only before entering S-mode or when halting.
puts:
    li t0, UART
1:  lbu t1, 0(a0)
    beqz t1, 3f
2:  lw t2, 4(t0)
    andi t2, t2, 1
    beqz t2, 2b
    sw t1, 0(t0)
    addi a0, a0, 1
    j 1b
3:  ret

.section .rodata
banner:  .asciz "[sbi] RV64 -> S\n"
success: .asciz "[sbi] shutdown OK\n"
failure: .asciz "[sbi] FAIL\n"
