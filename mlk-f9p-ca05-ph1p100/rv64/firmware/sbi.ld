OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY { BOOT (rwx) : ORIGIN = 0x80000000, LENGTH = 4K }
SECTIONS {
    .text : { *(.text.init) *(.text*) *(.rodata*) } > BOOT
    stack_top = ORIGIN(BOOT) + LENGTH(BOOT);
    ASSERT(. <= stack_top - 256, "SBI overlaps trap stack")
}
