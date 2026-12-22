"""Validate the chapter 1 boot transcript in order, ignoring ANSI log colors."""
import argparse
import re
from pathlib import Path


def check(output, fpga=False, boots=1):
    text = re.sub(rb"\x1b\[[0-9;]*m", b"", output).replace(b"\r", b"")
    markers = [b"[kernel] Hello, world!\n", b"[kernel] .text [0x80200000, ",
               b"[kernel] .rodata [", b"[kernel] .data [", b"[kernel] boot_stack ",
               b"[kernel] .bss ["]
    if fpga:
        markers.insert(0, b"[sbi] RV64 -> S\n")
        markers.append(b"[sbi] shutdown OK\n")
    if b"Panicked" in text or b"[sbi] FAIL" in text:
        raise SystemExit("Kernel panic or SBI failure")
    pos = 0
    if boots < 1 or text.count(b"[kernel] Hello, world!\n") != boots:
        raise SystemExit(f"Expected {boots} kernel greeting(s)")
    for marker in markers * boots:
        start = text.find(marker, pos)
        if start == -1:
            raise SystemExit(f"Missing or out of order: {marker!r}")
        pos = start + len(marker)
    print("PASS: rCore ch1 boot, memory layout and shutdown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--fpga", action="store_true")
    parser.add_argument("--boots", type=int, default=1)
    args = parser.parse_args()
    check(args.log.read_bytes(), args.fpga, args.boots)
