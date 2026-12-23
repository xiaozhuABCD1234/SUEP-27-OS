ROOT := $(abspath $(CURDIR)/..)
CROSS ?= riscv64-unknown-elf-
OUT ?= $(ROOT)/build
QEMU ?= 0
ARCH := -march=rv64imac_zicsr_zifencei -mabi=lp64 -mcmodel=medany
CFLAGS := $(ARCH) -ffreestanding -fno-builtin -fno-stack-protector -fno-pic -msmall-data-limit=0 -mno-relax -O2 -Wall -Wextra -Werror -nostdinc -I$(ROOT)
CFLAGS += $(if $(filter 1,$(QEMU)),-DRVOS_QEMU=1,)
LDFLAGS := $(ARCH) -nostdlib -nostartfiles -nodefaultlibs -Wl,--no-relax -Wl,--no-warn-rwx-segments -Tbuild/link.ld

.PHONY: all clean
all: $(OUT)/rvos.elf $(OUT)/rvos.bin

build/link.ld: link.ld.S ../common/layout.h
	@mkdir -p build
	$(CROSS)gcc -E -P -x assembler-with-cpp -I$(ROOT) $< -o $@

$(OUT)/rvos.elf: entry.S rvos.c build/link.ld
	@mkdir -p $(OUT)
	$(CROSS)gcc $(CFLAGS) -I. -c entry.S -o $(OUT)/rvos-entry.o
	$(CROSS)gcc $(CFLAGS) -I. -c rvos.c -o $(OUT)/rvos.o
	$(CROSS)gcc $(LDFLAGS) $(OUT)/rvos-entry.o $(OUT)/rvos.o -o $@

$(OUT)/rvos.bin: $(OUT)/rvos.elf
	$(CROSS)objcopy -O binary $< $@

clean:
	rm -f build/link.ld $(ROOT)/build/rvos*.o $(ROOT)/build/rvos.elf $(ROOT)/build/rvos.bin
