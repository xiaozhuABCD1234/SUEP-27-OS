CROSS ?= riscv64-unknown-elf-
export PATH := $(HOME)/.local/opt/rv32-tools/usr/bin:$(PATH)
FLAGS = -march=rv32im -mabi=ilp32 -Os -ffreestanding -nostdlib -mno-relax -msmall-data-limit=0
APP ?= led
ifeq ($(APP),rvos)
OUT = build-rvos
FLAGS := $(subst rv32im,rv32im_zicsr,$(FLAGS))
SOURCES = firmware/start.S firmware/rvos/entry.S $(wildcard firmware/rvos/*.c)
HEADERS = $(wildcard firmware/rvos/*.h)
TB = rvos_tb.v
else ifeq ($(APP),led)
OUT = build
SOURCES = firmware/start.S firmware/main.c
TB = tb.v
else
$(error APP must be led or rvos)
endif
.PHONY: sim bit clean
sim: $(OUT)/firmware.hex $(OUT)/VexRiscv.v
	cd $(OUT) && iverilog -g2012 -s tb -o sim.vvp VexRiscv.v ../rtl/soc_top.v ../sim/$(TB) && vvp sim.vvp
$(OUT):
	mkdir -p $(OUT)
$(OUT)/fw.elf: $(SOURCES) $(HEADERS) firmware/link.ld Makefile | $(OUT)
	$(CROSS)gcc $(FLAGS) -T firmware/link.ld $(SOURCES) -o $@
	$(CROSS)objdump -d $@ > $(OUT)/fw.asm
$(OUT)/firmware.hex: $(OUT)/fw.elf
	$(CROSS)objcopy -O binary $< $(OUT)/fw.bin
	python3 -c 'import pathlib,struct; data=pathlib.Path("$(OUT)/fw.bin").read_bytes(); assert len(data)<=131072; print("\n".join("%08x"%v for v, in struct.iter_unpack("<I",data.ljust(131072,b"\0"))))' > $@
# LiteX treats the high half as IO. This board uses it for RAM instead.
$(OUT)/VexRiscv.v: rtl/cpu/VexRiscv.v Makefile | $(OUT)
	sed -E 's/(assign [ID]BusCachedPlugin_mmuBus_rsp_isIoAccess = )([ID]BusCachedPlugin_mmuBus_rsp_physicalAddress)/\1~\2/' $< > $@
	test $$(grep -c 'isIoAccess = ~' $@) = 2
bit: sim
	cp rtl/soc_top.v $(OUT)/soc_top.v
	cp scripts/soc.al.in $(OUT)/soc.al
	$(RM) $(OUT)/soc.bit
	cd $(OUT) && td -b ../scripts/build.tcl > synth.log 2>&1
	! grep -E "ERROR:|CRITICAL-WARNING:" $(OUT)/synth.log
	test -s $(OUT)/soc.bit
clean:
	$(RM) -r build build-rvos

.PHONY: load check-uart
load: bit
	bash scripts/load-sram.sh $(OUT)
check-uart:
	python3 scripts/check-uart.py $(APP)
