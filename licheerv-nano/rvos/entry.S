/* SPDX-License-Identifier: BSD-2-Clause */
#include "../common/layout.h"

.altmacro

    .section .text.entry, "ax"
    .globl _start
    .globl rvos_trap_entry
_start:
    la      sp, boot_stack_top
    la      t0, rvos_trap_entry
    csrw    mtvec, t0
    call    rvos_c_start
1:  wfi
    j       1b

/*
 * M-mode trap frame.  mscratch contains the top of a private interrupt
 * stack while a task is running.  At entry csrrw swaps that stack with the
 * interrupted task's sp.  rvos_trap_handler saves the frame and returns the
 * frame of the task to resume.
 */
    .section .text
    .align 2
    .globl rvos_restore
rvos_trap_entry:
    csrrw   sp, mscratch, sp
    addi    sp, sp, -34*8
    sd      zero, 0*8(sp)
    sd      x1,    1*8(sp)
    sd      x3,    3*8(sp)
    sd      x4,    4*8(sp)
    .macro SAVE_GP n
        sd x\n, \n*8(sp)
    .endm
    .set n, 5
    .rept 27
        SAVE_GP %n
        .set n, n+1
    .endr
    /* The interrupted task's t0 was saved with x5..x31 above. */
    csrr    t0, mscratch
    sd      t0,    2*8(sp)
    csrr    t0, mstatus
    csrr    t1, mepc
    sd      t0, 32*8(sp)
    sd      t1, 33*8(sp)
    mv      a0, sp
    call    rvos_trap_handler

rvos_restore:
    /* a0 points at the selected frame on the interrupt stack. */
    mv      sp, a0
    ld      t0, 32*8(sp)
    ld      t1, 33*8(sp)
    csrw    mstatus, t0
    csrw    mepc, t1
    ld      t0, 2*8(sp)
    addi    t1, sp, 34*8
    csrw    mscratch, t0
    mv      t2, t1
    ld      x1, 1*8(sp)
    ld      x3, 3*8(sp)
    ld      x4, 4*8(sp)
    .macro LOAD_GP n
        ld x\n, \n*8(sp)
    .endm
    .set n, 5
    .rept 26
        LOAD_GP %n
        .set n, n+1
    .endr
    /* x31 is restored after the swap, using mscratch as the frame address. */
    addi    t6, sp, 34*8
    csrrw   sp, mscratch, t6
    csrr    t6, mscratch
    ld      x31, -24(t6)
    mret

    .section .bss.stack, "aw", @nobits
    .balign 16
boot_stack_lower_bound:
    .space 4096
boot_stack_top:
    .balign 16
trap_stack_lower_bound:
    .space 4096
    .globl trap_stack_top
trap_stack_top:
