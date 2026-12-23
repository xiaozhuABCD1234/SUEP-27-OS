DL := build/downloads
UB := build/u-boot-2026.04
SBI := build/opensbi-1.7
UBMAKE = $(MAKE) -C $(UB) ARCH=riscv CROSS_COMPILE=$(BOOT_CROSS) NO_PYTHON=1 O=$(CURDIR)/build/ub
BOOTCMD := if fatload mmc 0:1 0x81000000 rcore.itb; then bootm 0x81000000; fi
export SOURCE_DATE_EPOCH ?= 1775520000

build/.sources: scripts/fetch.py boot/sources.sha256
	python3 scripts/fetch.py
	tar -xjf $(DL)/u-boot-2026.04.tar.bz2 -C build
	tar -xzf $(DL)/opensbi-1.7.tar.gz -C build
	touch $@

build/ub/.configured: build/.sources boot/firmware.mk boot/nano.dtsi common/layout.h | build/.toolchain
	$(UBMAKE) sipeed_licheerv_nano_defconfig
	$(UB)/scripts/config --file build/ub/.config \
		--disable TOOLS_MKEFICAPSULE --disable EFI_LOADER \
		--enable CMD_FAT --enable CMD_BOOTM --enable HUSH_PARSER \
		--enable USE_BOOTCOMMAND --set-str BOOTCOMMAND '$(BOOTCMD)' \
		--set-val BOOTDELAY 3 --set-str DEVICE_TREE_INCLUDES '$(CURDIR)/boot/nano.dtsi'
	$(UBMAKE) olddefconfig
	touch $@

build/ub/u-boot.bin build/nano.dtb &: build/ub/.configured
	$(UBMAKE) -j$(JOBS) all
	cp build/ub/u-boot.dtb build/nano.dtb

# U-Boot's all target normally builds the host mkimage tool as well; only
# invoke it separately if a previous/partial build left it missing.
build/ub/tools/mkimage: | build/ub/u-boot.bin
	$(UBMAKE) -j$(JOBS) tools

build/fw_dynamic.bin: build/nano.dtb boot/firmware.mk | build/.toolchain
	$(MAKE) -C $(SBI) -j$(JOBS) O=$(CURDIR)/build/sbi CROSS_COMPILE=$(BOOT_CROSS) \
		PLATFORM=generic PLATFORM_RISCV_XLEN=64 FW_TEXT_START=0x80000000 \
		FW_FDT_PATH=$(CURDIR)/build/nano.dtb FW_JUMP=n FW_PAYLOAD=n
	cp build/sbi/platform/generic/firmware/fw_dynamic.bin $@

build/fip.bin: build/rvos.bin build/fw_dynamic.bin build/ub/u-boot.bin scripts/pack.py common/layout.h
	python3 scripts/pack.py

build/rcore.itb: build/rcore.bin build/nano.dtb build/ub/tools/mkimage boot/rcore.its.S common/layout.h
	$(BOOT_CROSS)gcc -E -P -x assembler-with-cpp boot/rcore.its.S -o build/rcore.its
	cd build && ub/tools/mkimage -f rcore.its rcore.itb
