# Single hart. a1 = 0 selects the PH1P100 timebase (no DTB).
.equ UART, 0x10000000
.equ LED,  0x10012000
.section .text.init, "ax"
.globl _start
_start:
    csrw mie, zero
#if CHAPTER >= 2
    # Delegate illegal instruction, store access fault and U-mode ECALL.
    # S-mode ECALL (cause 9) must still reach the M-mode SBI handler.
    li t0, (1 << 2) | (1 << 7) | (1 << 8)
#if CHAPTER >= 4
    li t1, (1 << 12) | (1 << 13) | (1 << 15)
    or t0, t0, t1              # instruction/load/store page faults
#endif
    csrw medeleg, t0
#else
    csrw medeleg, zero
#endif
#if CHAPTER >= 3
    li t0, 1 << 5
    csrw mideleg, t0            # STIP
    li t0, 2
    csrw mcounteren, t0         # rdtime
#else
    csrw mideleg, zero
#endif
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
#if CHAPTER >= 3
    li t1, 0x8000000000000007
    beq t0, t1, timer_irq
#endif
    li t1, 9                    # environment call from S-mode
    bne t0, t1, fail
#if CHAPTER >= 3
    li t0, 0x54494d45           # SBI TIME
    beq a7, t0, set_timer
#endif
#if CHAPTER >= 7
    li t0, 2
    beq a7, t0, getchar
#endif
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
#if CHAPTER >= 3
timer_irq:
    li t0, 128
    csrc mie, t0                # mask MTIP until the next deadline
    li t0, 32
    csrs mip, t0
    j restore                   # interrupt, do not advance mepc
set_timer:
    bnez a6, fail
    li t0, 0x10012008
    sd a0, 0(t0)
    fence iorw, iorw
    li t0, 32
    csrc mip, t0
    li t0, 128
    csrs mie, t0
    li a1, 0
    j ok
#endif
#if CHAPTER >= 7
getchar:
    li t0, UART
    lw t1, 4(t0)
    andi t1, t1, 2              # RX valid, no side effects
    li a0, -1
    beqz t1, advance
    lbu a0, 0(t0)               # consume one byte
    j advance
#endif
putchar:
    li t0, UART
1:  lw t1, 4(t0)
    andi t1, t1, 1
    beqz t1, 1b
    sw a0, 0(t0)
ok:
    li a0, 0
advance:
    csrr t0, mepc
    addi t0, t0, 4             # ECALL always occupies four bytes
    csrw mepc, t0
restore:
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
