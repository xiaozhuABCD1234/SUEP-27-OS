OUTPUT_ARCH(riscv)
ENTRY(_start)

BASE_ADDRESS = DEFINED(PAGED) ? 0x400000 : 0x80210000;

SECTIONS
{
    . = BASE_ADDRESS;
    .text : {
        *(.text.entry)
        *(.text .text.*)
    }
    .rodata : {
        *(.rodata .rodata.*)
        *(.srodata .srodata.*)
    }
    ASSERT(. <= BASE_ADDRESS + 12K, "text and rodata exceed 12 KiB")
    . = BASE_ADDRESS + 12K;
    .data : {
        *(.data .data.*)
        *(.sdata .sdata.*)
    }
    .bss : {
        start_bss = .;
        *(.bss .bss.*)
        *(.sbss .sbss.*)
        end_bss = .;
    }
    ASSERT(_start == BASE_ADDRESS, "user entry must be at slot base")
    ASSERT(end_bss <= BASE_ADDRESS + 16K, "application exceeds 16 KiB slot")
    /DISCARD/ : {
        *(.eh_frame)
        *(.debug*)
    }
}
