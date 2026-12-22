OUTPUT_ARCH(riscv)
ENTRY(_start)
BASE_ADDRESS = 0x80200000;

SECTIONS
{
    . = BASE_ADDRESS;
    skernel = .;

    stext = .;
    .text : {
        *(.text.entry)
        *(.text .text.*)
    }

    . = ALIGN(4K);
    etext = .;
    srodata = .;
    .rodata : {
        *(.rodata .rodata.*)
        *(.srodata .srodata.*)
    }

    . = ALIGN(4K);
    erodata = .;
    sdata = .;
    .data : {
        *(.data .data.*)
        *(.sdata .sdata.*)
    }

    . = ALIGN(4K);
    edata = .;
    .bss : {
        *(.bss.stack)
        sbss = .;
        *(.bss .bss.*)
        *(.sbss .sbss.*)
    }

    . = ALIGN(4K);
    ebss = .;
    /* Stacks live in writable memory, separate from the embedded apps. */
    .stacks (NOLOAD) : {
        . += 8K;
        kernel_stack_top = .;
        user_stack_bottom = .;
        . += 8K;
        user_stack_top = .;
    }
    ekernel = .;
    app_base = 0x80218000;
    app_end = app_base + 16K;
    ASSERT(ekernel <= app_base, "kernel overlaps user application slot")

    /DISCARD/ : {
        *(.eh_frame)
    }
}