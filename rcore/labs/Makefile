export PATH := $(HOME)/.cargo/bin:$(HOME)/.local/opt/rv32-tools/usr/bin:$(PATH)
TARGET ?= riscv64imac-unknown-none-elf
export CROSS ?= riscv64-unknown-elf-
export CHAPTER ?= 3
ifeq ($(CHAPTER),3)
export APPS = schedule
else ifeq ($(CHAPTER),4)
export APPS = isolation
else ifeq ($(CHAPTER),5)
export APPS = init child
else
$(error Unsupported CHAPTER=$(CHAPTER))
endif
ELF = os/target/$(TARGET)/release/os
BUILD = cargo build --release --locked --target $(TARGET)
.PHONY: user kernel qemu clean
user:
	cd user && $(BUILD) $(addprefix --bin ,$(APPS))
kernel: user
	cd os && $(BUILD)
	$(CROSS)size $(ELF)
qemu: kernel
	$(MAKE) -C .. run-qemu ELF=labs/$(ELF) LOGFILE=build/ch$(CHAPTER)-$(TARGET).log CHECK="labs/check.py --chapter $(CHAPTER)"
clean:
	cd user && cargo clean
	cd os && cargo clean
