    .section .text.entry
    .globl _start
_start:
    la sp, boot_stack_top
    la t0, boot_stack_top
    csrw sscratch, t0
    call rust_main

    .section .bss.stack
    .balign 16
    .globl boot_stack_lower_bound
boot_stack_lower_bound:
    .space 4096 * 2
    .globl boot_stack_top
boot_stack_top:
