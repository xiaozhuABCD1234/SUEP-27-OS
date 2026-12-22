CROSS ?= riscv64-unknown-elf-
export PATH := $(HOME)/.local/opt/rv32-tools/usr/bin:$(PATH)
CHAPTER ?= 1
ifeq ($(CHAPTER),shell)
override CHAPTER := 7
endif
ifeq ($(CHAPTER),1)
OUT = ../build-rv64
RCORE = ../../rcore
else ifeq ($(CHAPTER),2)
OUT = ../build-rv64-ch2
RCORE = ../../rcore/ch2
else ifneq ($(filter $(CHAPTER),3 4 5 6 7),)
OUT = ../build-rv64-ch$(CHAPTER)
RCORE = ../../rcore/labs
CHECK_ARGS = --chapter $(CHAPTER)
else
$(error Unsupported CHAPTER=$(CHAPTER))
endif
TARGET = riscv64imac-unknown-none-elf
KERNEL = $(RCORE)/os/target/$(TARGET)/release/os
CPU = $(OUT)/VexiiRiscv.v
TOP = $(OUT)/soc_top.v
RAM_KIB = $(if $(filter 1 2 3,$(CHAPTER)),128,384)
VROOT ?= $(HOME)/.local/opt/rv64-tools/usr
ifneq ($(wildcard $(VROOT)/bin/verilator_bin),)
VERILATOR ?= env VERILATOR_ROOT="$(VROOT)/share/verilator" $(VROOT)/bin/verilator_bin
else
VERILATOR ?= verilator
endif

.PHONY: image sim sim-full bit load reload check-uart clean
image: $(OUT)/sbi.elf
	$(MAKE) -C $(RCORE) kernel CHAPTER=$(CHAPTER) TARGET=$(TARGET)
	python3 scripts/image.py $(CROSS) $(KERNEL) $(OUT) $(RAM_KIB)
ifeq ($(CHAPTER),7)
	python3 $(RCORE)/dialogue.py hex > $(OUT)/commands.hex
endif

$(OUT):
	mkdir -p $@
$(OUT)/sbi.elf: firmware/sbi.S firmware/sbi.ld Makefile | $(OUT)
	$(CROSS)gcc -DCHAPTER=$(CHAPTER) -march=rv64imac_zicsr -mabi=lp64 -nostdlib -mno-relax -T firmware/sbi.ld $< -o $@
	$(CROSS)objdump -d $@ > $(OUT)/sbi.asm
$(CPU): rtl/cpu/VexiiRiscv.v rtl/cpu/384k.patch Makefile | $(OUT)
ifeq ($(RAM_KIB),384)
	patch --silent -o - $< rtl/cpu/384k.patch > $@
else
	cp $< $@
endif
$(TOP): rtl/soc_top.v Makefile | $(OUT)
	sed 's/parameter RAM_KIB = 128/parameter RAM_KIB = $(RAM_KIB)/' $< > $@
$(OUT)/sim.vvp: $(CPU) $(TOP) sim/tb.v | $(OUT)
	iverilog -g2012 -s tb -o $@ $^
ifeq ($(CHAPTER),1)
sim: image $(OUT)/sim.vvp
	cd $(OUT) && vvp sim.vvp > sim.log || { cat sim.log; exit 1; }
	cat $(OUT)/sim.log
	grep -q 'PASS: M -> S -> SBI shutdown' $(OUT)/sim.log
	python3 $(RCORE)/check.py $(CHECK_ARGS) --fpga $(OUT)/sim.log
else
sim: sim-full
endif

sim-full: image $(CPU) $(TOP)
	$(VERILATOR) --binary --timing --top-module tb -GUART_DIV=434 -GBOOTS=2 -GCHAPTER=$(CHAPTER) -j 6 \
		-Wno-fatal --Mdir $(OUT)/obj_dir $(CPU) $(TOP) sim/tb.v > $(OUT)/verilator.log 2>&1
	cd $(OUT) && obj_dir/Vtb > reset.log || { cat reset.log; exit 1; }
	cat $(OUT)/reset.log
	test "$$(grep -c 'PASS: M -> S -> SBI shutdown' $(OUT)/reset.log)" = 2
	python3 $(RCORE)/check.py $(CHECK_ARGS) --fpga --boots 2 $(OUT)/reset.log

bit: sim
	sed 's/VexRiscv.v/VexiiRiscv.v/' ../scripts/soc.al.in > $(OUT)/soc.al
	$(RM) $(OUT)/soc.bit $(OUT)/timing.rpt
	cd $(OUT) && td -b ../scripts/build.tcl > synth.log 2>&1
	! grep -E "ERROR:|CRITICAL-WARNING:" $(OUT)/synth.log
	grep -E '^[[:space:]]*SWNS: [0-9]+[.][0-9]+ns' $(OUT)/timing.rpt
	grep -E '^[[:space:]]*HWNS: [0-9]+[.][0-9]+ns' $(OUT)/timing.rpt
	test -s $(OUT)/soc.bit
load: bit
reload load:
	python3 scripts/check-uart.py --chapter $(CHAPTER) --load
check-uart:
	python3 scripts/check-uart.py --chapter $(CHAPTER)
clean:
	$(RM) -r $(OUT)

.PHONY: prompt console
prompt:
	python3 scripts/check-uart.py --chapter 7 --load --prompt
console:
	python3 scripts/check-uart.py --console
