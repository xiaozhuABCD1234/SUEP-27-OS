OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x80200000;
    .text : { *(.text.entry) *(.text .text.*) }
    . = ALIGN(4K);
    etext = .;
    .rodata : { *(.rodata .rodata.* .srodata .srodata.*) }
    . = ALIGN(4K);
    erodata = .;
    .data : { *(.data .data.* .sdata .sdata.*) }
    .bss (NOLOAD) : {
        *(.bss.stack)
        sbss = .;
        *(.bss .bss.* .sbss .sbss.*)
        ebss = .;
    }
    ekernel = .;
    ASSERT(ekernel <= (DEFINED(PAGED) ? 0x80230000 : 0x80210000), "kernel overlaps user code")
    /DISCARD/ : { *(.eh_frame*) }
}
