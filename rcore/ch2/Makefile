export PATH := $(HOME)/.cargo/bin:$(HOME)/.local/opt/rv32-tools/usr/bin:$(PATH)
TARGET ?= riscv64imac-unknown-none-elf
export CROSS ?= riscv64-unknown-elf-
ELF = os/target/$(TARGET)/release/os
.PHONY: user kernel qemu clean
user:
	cd user && cargo build --bins --release --locked --target $(TARGET)
kernel: user
	cd os && LOG=TRACE RUSTFLAGS="-Cforce-frame-pointers=yes" cargo build --release --locked --target $(TARGET)
	$(CROSS)size $(ELF)
qemu: kernel
	$(MAKE) -C .. run-qemu ELF=ch2/$(ELF) LOGFILE=build/ch2-$(TARGET).log CHECK=ch2/check.py
clean:
	cd user && cargo clean
	cd os && cargo clean
