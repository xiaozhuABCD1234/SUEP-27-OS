#!/usr/bin/env python3
"""Verify addresses, CRCs and container structure of the generated images."""
from pathlib import Path
import binascii
import hashlib
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DRAM_BASE = 0x80000000
DRAM_END = 0x90000000
RCORE_BASE = 0x80200000
RCORE_LIMIT = 0x80230000  # page tables and user frames start here
RVOS_BASE = 0x8FE00000
FIT_BASE = 0x81000000


def u16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


def crc16(data):
    return binascii.crc_hqx(data, 0) | 0xCAFE0000


def padded(data):
    return data + b"\0" * (-len(data) % 512)


def fdtget(path, node, prop, kind="s"):
    if not shutil.which("fdtget"):
        raise SystemExit("fdtget is required (install device-tree-compiler)")
    output = subprocess.check_output(
        ["fdtget", "-t", kind, str(path), node, prop], text=(kind != "r"))
    if kind == "r":
        return output.rstrip(b"\n")
    return output.strip()


def check_elf(path, base, limit):
    data = path.read_bytes()
    assert data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1, f"{path}: not ELF64 LE"
    assert u16(data, 18) == 0xF3, f"{path}: not RISC-V"
    entry = u64(data, 24)
    assert entry == base, f"{path}: entry {entry:#x}, expected {base:#x}"
    phoff = u64(data, 32)
    phentsize = u16(data, 54)
    phnum = u16(data, 56)
    load_end = base
    for i in range(phnum):
        off = phoff + i * phentsize
        p_type = u32(data, off)
        p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, _ = struct.unpack_from(

            "<QQQQQQ", data, off + 8)
        if p_type != 1:  # PT_LOAD
            continue
        assert p_vaddr == p_paddr, f"{path}: LOAD not identity mapped"
        assert base <= p_paddr, f"{path}: LOAD below base"
        assert p_paddr + p_memsz <= limit, f"{path}: LOAD ends at {p_paddr + p_memsz:#x}"
        assert p_offset + p_filesz <= len(data), f"{path}: truncated LOAD"
        load_end = max(load_end, p_paddr + p_memsz)
    assert load_end > base, f"{path}: no LOAD segments"
    print(f"{path.name} OK (entry {entry:#x}, image ends {load_end:#x})")


def check_dts():
    dtb = BUILD / "nano.dtb"
    memory = fdtget(dtb, "/memory@80000000", "reg", "x").split()
    assert int(memory[0], 16) == DRAM_BASE
    assert int(memory[1], 16) == RVOS_BASE - DRAM_BASE, "U-Boot limit must end at RVOS"
    reserved = fdtget(dtb, "/reserved-memory/rvos@8fe00000", "reg", "x").split()
    assert int(reserved[0], 16) == RVOS_BASE
    assert int(reserved[1], 16) == DRAM_END - RVOS_BASE
    clint = fdtget(dtb, "/soc/timer@74000000", "compatible")
    assert "sophgo,sg2002-clint" in clint
    print(f"nano.dtb OK (memory ends at {RVOS_BASE:#x}, RVOS reserved {DRAM_END - RVOS_BASE:#x})")


def check_itb():
    itb = BUILD / "rcore.itb"
    rcore = BUILD / "rcore.bin"
    dtb = BUILD / "nano.dtb"
    data = itb.read_bytes()
    assert data[:4] == b"\xd0\x0d\xfe\xed", "rcore.itb is not a FIT (FDT)"
    assert fdtget(itb, "/images/kernel", "type") == "kernel"
    assert fdtget(itb, "/images/kernel", "os") == "linux"
    assert int(fdtget(itb, "/images/kernel", "load", "x"), 16) == RCORE_BASE
    assert int(fdtget(itb, "/images/kernel", "entry", "x"), 16) == RCORE_BASE
    assert fdtget(itb, "/images/fdt", "type") == "flat_dt"
    assert fdtget(itb, "/configurations/amp", "kernel") == "kernel"
    assert fdtget(itb, "/configurations/amp", "fdt") == "fdt"
    assert fdtget(itb, "/configurations", "default") == "amp"
    for name, payload in (("kernel", rcore.read_bytes()), ("fdt", dtb.read_bytes())):
        assert payload in data, f"{name} payload missing from rcore.itb"
        assert fdtget(itb, f"/images/{name}/hash-1", "algo") == "sha256"
        digest = fdtget(itb, f"/images/{name}/hash-1", "value", "r")
        assert digest == hashlib.sha256(payload).digest(), f"{name} hash mismatch"
    assert rcore.stat().st_size <= RCORE_LIMIT - RCORE_BASE, "rcore.bin overlaps page tables"
    print(f"rcore.itb OK ({itb.stat().st_size} bytes, load {RCORE_BASE:#x}, sha256 verified)")


def check_fip():
    data = (BUILD / "fip.bin").read_bytes()
    assert data[:8] == b"CVBL01\n\0", "bad param1 magic"
    assert u32(data, 12) == crc16(data[16:2048]), "param1 checksum"
    fsbl_size = u32(data, 216)
    fsbl_offset = 0x1000
    fsbl = (BUILD / "downloads" / "cv181x.bin").read_bytes()
    assert fsbl_size == len(padded(fsbl)), "FSBL size"
    assert data[fsbl_offset:fsbl_offset + len(fsbl)] == fsbl, "FSBL payload"
    param2 = fsbl_offset + fsbl_size
    assert data[param2:param2 + 8] == b"CVLD02\n\0", "bad param2 magic"
    assert u32(data, param2 + 8) == crc16(data[param2 + 12:param2 + 4096]), "param2 checksum"
    d = param2 + 12
    ddr_load, ddr_size = u32(data, d + 8), u32(data, d + 12)
    rtos_load, rtos_size, rtos_run = (u32(data, d + 24), u32(data, d + 28),
                                     u32(data, d + 32))
    mon_load, mon_size, mon_run = (u32(data, d + 40), u32(data, d + 44),
                                   u32(data, d + 48))
    loader_load = u32(data, d + 56)
    assert ddr_load == param2 + 4096, "DDR parameter offset"
    assert rtos_load == ddr_load + ddr_size, "RVOS offset"
    assert mon_load == rtos_load + rtos_size, "OpenSBI offset"
    assert loader_load == mon_load + mon_size, "U-Boot offset"
    assert rtos_run == RVOS_BASE, f"RVOS run address {rtos_run:#x}"
    assert mon_run == DRAM_BASE, f"OpenSBI run address {mon_run:#x}"
    rvos = (BUILD / "rvos.bin").read_bytes()
    assert rtos_size == len(padded(rvos)), "RVOS size"
    assert data[rtos_load:rtos_load + len(rvos)] == rvos, "RVOS payload"
    fw = (BUILD / "fw_dynamic.bin").read_bytes()
    assert mon_size == len(padded(fw)), "OpenSBI size"
    assert data[mon_load:mon_load + len(fw)] == fw, "OpenSBI payload"
    assert data[loader_load:loader_load + 4] == b"\0\0\0\0"
    assert data[loader_load + 4:loader_load + 8] == b"B3MA", "U-Boot record magic"
    loader_size = u32(data, loader_load + 12)
    assert loader_size > 0x20 and loader_load + loader_size == len(data), "U-Boot record size"
    assert u32(data, loader_load + 8) == crc16(data[loader_load + 12:]), "U-Boot record checksum"
    assert u64(data, loader_load + 16) == RCORE_BASE - 0x20, "U-Boot load address"
    bootcmd = f"if fatload mmc 0:1 0x{FIT_BASE:x} rcore.itb; then bootm 0x{FIT_BASE:x}; fi"
    uboot = (BUILD / "ub" / "u-boot.bin").read_bytes()
    assert bootcmd.encode() in uboot, "U-Boot boot command missing FIT load address"
    print(f"fip.bin OK ({len(data)} bytes), RVOS run {rtos_run:#x}, FIT buffer {FIT_BASE:#x}")


def main():
    check_elf(BUILD / "rvos.elf", RVOS_BASE, DRAM_END)
    check_elf(BUILD / "rcore.elf", RCORE_BASE, RCORE_LIMIT)
    check_dts()
    check_fip()
    check_itb()
    print("image checks passed")


if __name__ == "__main__":
    main()
