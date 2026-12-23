#include "../common/layout.h"
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
  . = RVOS_BASE;
  .text : { *(.text.entry) *(.text .text.*) }
  . = ALIGN(16);
  .rodata : { *(.rodata .rodata.*) }
  . = ALIGN(16);
  .data : { *(.data .data.*) }
  .bss (NOLOAD) : {
    *(.bss.stack)
    . = ALIGN(16);
    _bss_start = .;
    . = ALIGN(16);
    *(.bss .bss.* .sbss .sbss.* COMMON)
    . = ALIGN(16);
    _bss_end = .;
  }
  . = ALIGN(16);
  _end = .;
  ASSERT(_end <= DRAM_END, "RVOS exceeds the reserved 2 MiB slot")
}
