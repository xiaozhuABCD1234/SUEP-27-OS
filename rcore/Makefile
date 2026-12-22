export PATH := $(HOME)/.cargo/bin:$(HOME)/.local/opt/rv32-tools/usr/bin:$(PATH)
CROSS ?= riscv64-unknown-elf-
TARGET ?= riscv64imac-unknown-none-elf
ELF = os/target/$(TARGET)/release/os
QEMU ?= qemu-system-riscv64
QEMU_DIR ?= $(HOME)/.local/opt/rv64-tools/usr
ifneq ($(wildcard $(QEMU_DIR)/bin/$(QEMU)),)
QEMU_CMD = env LD_LIBRARY_PATH="$(QEMU_DIR)/lib/x86_64-linux-gnu" $(QEMU_DIR)/bin/$(QEMU) -L $(QEMU_DIR)/share/qemu
else
QEMU_CMD = $(QEMU)
endif

.PHONY: kernel qemu qemu-gc clean
kernel:
	cd os && LOG=TRACE RUSTFLAGS="-Cforce-frame-pointers=yes" cargo build --release --locked --target $(TARGET)
	$(CROSS)size $(ELF)
LOGFILE ?= build/$(TARGET).log
CHECK ?= check.py
.PHONY: run-qemu run-console
qemu: kernel
	$(MAKE) run-qemu
run-qemu:
	mkdir -p build
	timeout 15 $(RUNNER) $(QEMU_CMD) -machine virt -nographic -monitor none -bios default -kernel $(ELF) > $(LOGFILE)
	cat $(LOGFILE)
	python3 $(CHECK) $(LOGFILE)
run-console:
	$(QEMU_CMD) -machine virt -nographic -monitor none -bios default -kernel $(ELF)
qemu-gc:
	$(MAKE) qemu TARGET=riscv64gc-unknown-none-elf
clean:
	rm -rf os/target build
