#!/usr/bin/env python3
"""Remove generated images, firmware trees and Rust targets, keeping downloads/toolchain."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"

TARGETS = [
    BUILD / "ub",
    BUILD / "sbi",
    BUILD / "u-boot-2026.04",
    BUILD / "opensbi-1.7",
    BUILD / ".sources",
    BUILD / "qemu",
    BUILD / "cargo",
    BUILD / "rcore.elf",
    BUILD / "rcore.bin",
    BUILD / "rcore.itb",
    BUILD / "rcore.its",
    BUILD / "nano.dtb",
    BUILD / "fw_dynamic.bin",
    BUILD / "fip.bin",
    BUILD / "rvos.elf",
    BUILD / "rvos.bin",
    BUILD / "rvos.o",
    BUILD / "rvos-entry.o",
    BUILD / "fiptool-local.py",
    BUILD / "qemu-rvos.qmp",
    BUILD / "qemu-rvos.mailbox",
    ROOT / "rcore" / "user" / "target",
    ROOT / "rcore" / "user" / "qemu-user-target",
    ROOT / "rcore" / "os" / "target",
    ROOT / "rcore" / "os" / "qemu-target",
    ROOT / "rvos" / "build" / "link.ld",
]

removed = []
for path in TARGETS:
    if path.is_dir():
        shutil.rmtree(path)
        removed.append(path)
    elif path.exists():
        path.unlink()
        removed.append(path)
for path in BUILD.glob("*.log"):
    path.unlink()
    removed.append(path)
print(f"removed {len(removed)} generated path(s)")
