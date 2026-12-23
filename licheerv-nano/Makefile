export PATH := $(HOME)/.cargo/bin:$(HOME)/.local/opt/rv32-tools/usr/bin:$(CURDIR)/build/tools/usr/bin:$(PATH)
export CROSS ?= riscv64-unknown-elf-
TOOLS_BIN := $(CURDIR)/build/tools/usr/bin
BOOT_CROSS ?= $(if $(wildcard $(TOOLS_BIN)/riscv64-linux-gnu-gcc),$(TOOLS_BIN)/riscv64-linux-gnu-,riscv64-linux-gnu-)
export LD_LIBRARY_PATH := $(CURDIR)/build/tools/usr/lib/x86_64-linux-gnu:$(CURDIR)/build/tools/usr/lib/riscv64-linux-gnu:$(LD_LIBRARY_PATH)
JOBS ?= 8
RUST_TOOLCHAIN ?= 1.92.0
TARGET := riscv64imac-unknown-none-elf
APPS ?= shell hello child
CARGO_ROOT := $(CURDIR)/build/cargo
RCORE_USER_TARGET := $(CARGO_ROOT)/user
RCORE_OS_TARGET := $(CARGO_ROOT)/os
QEMU_USER_TARGET := $(CARGO_ROOT)/qemu-user
QEMU_OS_TARGET := $(CARGO_ROOT)/qemu-os
PORT ?= /dev/ttyUSB0
BAUD ?= 115200

.DELETE_ON_ERROR:
.DEFAULT_GOAL := all
.PHONY: all image clean firmware fetch toolchain rcore rvos check qemu selftest test console FORCE

FORCE:

all: image

image: build/fip.bin build/rcore.itb
	python3 scripts/check_image.py

check:
	python3 scripts/check_image.py

fetch: build/.sources

toolchain: build/.toolchain

build/.toolchain: scripts/toolchain.py
	python3 scripts/toolchain.py
	@touch $@

firmware: build/ub/u-boot.bin build/fw_dynamic.bin

rcore: build/rcore.elf

build/rcore.elf build/rcore.bin &: FORCE
	cd rcore/user && RUSTUP_TOOLCHAIN=$(RUST_TOOLCHAIN) CHAPTER=7 CARGO_TARGET_DIR=$(RCORE_USER_TARGET) cargo build --release --target $(TARGET)
	cd rcore/os && RUSTUP_TOOLCHAIN=$(RUST_TOOLCHAIN) CHAPTER=7 APPS='$(APPS)' CROSS=$(CROSS) USER_TARGET_DIR=$(RCORE_USER_TARGET) CARGO_TARGET_DIR=$(RCORE_OS_TARGET) cargo build --release --target $(TARGET)
	cp $(RCORE_OS_TARGET)/$(TARGET)/release/os build/rcore.elf
	$(CROSS)objcopy -O binary build/rcore.elf build/rcore.bin

rvos: build/rvos.bin

build/rvos.bin: rvos/Makefile rvos/entry.S rvos/rvos.c rvos/link.ld.S common/layout.h common/mailbox.h
	$(MAKE) -C rvos CROSS=$(CROSS) OUT=$(CURDIR)/build all

build/qemu/rcore.elf build/qemu/rcore.bin &: FORCE
	@mkdir -p build/qemu
	cd rcore/user && RUSTUP_TOOLCHAIN=$(RUST_TOOLCHAIN) CHAPTER=7 CARGO_TARGET_DIR=$(QEMU_USER_TARGET) cargo build --release --target $(TARGET)
	cd rcore/os && RUSTUP_TOOLCHAIN=$(RUST_TOOLCHAIN) RCORE_QEMU=1 USER_TARGET_DIR=$(QEMU_USER_TARGET) CHAPTER=7 APPS='$(APPS)' CROSS=$(CROSS) CARGO_TARGET_DIR=$(QEMU_OS_TARGET) cargo build --release --target $(TARGET)
	cp $(QEMU_OS_TARGET)/$(TARGET)/release/os build/qemu/rcore.elf
	$(CROSS)objcopy -O binary build/qemu/rcore.elf build/qemu/rcore.bin

build/qemu/rvos.elf build/qemu/rvos.bin &: rvos/Makefile rvos/entry.S rvos/rvos.c rvos/link.ld.S common/layout.h common/mailbox.h
	@mkdir -p build/qemu
	$(MAKE) -C rvos CROSS=$(CROSS) QEMU=1 OUT=$(CURDIR)/build/qemu all

qemu: build/qemu/rcore.elf build/qemu/rvos.elf
	python3 scripts/qemu_test.py
	python3 scripts/qemu_fault.py
	python3 scripts/qemu_rvos.py

selftest:
	python3 scripts/qemu_selftest.py

test: image qemu selftest

console:
	python3 scripts/console.py --port $(PORT) --baud $(BAUD)

clean:
	python3 scripts/clean.py

include boot/firmware.mk
