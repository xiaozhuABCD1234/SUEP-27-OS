#!/usr/bin/env python3
"""Check the Shell's FAULT and missing-mailbox display paths."""
from pathlib import Path
import os
import select
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
QEMU = Path.home() / ".local/opt/rv64-tools/usr/bin/qemu-system-riscv64"
if not QEMU.exists():
    found = shutil.which("qemu-system-riscv64")
    if not found:
        raise SystemExit("qemu-system-riscv64 not found")
    QEMU = Path(found)
QEMU_SHARE = Path.home() / ".local/opt/rv64-tools/usr/share/qemu"
env = os.environ.copy()
env["LD_LIBRARY_PATH"] = str(Path.home() / ".local/opt/rv64-tools/usr/lib/x86_64-linux-gnu") + ":" + env.get("LD_LIBRARY_PATH", "")

FAULT = [(0, 0x4C4E414D), (4, 1), (8, 2), (12, 2), (16, 5), (20, 1),
         (24, 10), (28, 9), (32, 19), (36, 2), (40, 0x8FE00042), (44, 0)]


def session(seed):
    cmd = [str(QEMU), "-machine", "virt", "-smp", "1", "-m", "256M",
           "-nographic", "-monitor", "none"]
    if QEMU_SHARE.exists():
        cmd += ["-L", str(QEMU_SHARE)]
    cmd += ["-bios", "default", "-kernel", str(ROOT / "build/qemu/rcore.elf")]
    for offset, value in seed:
        cmd += ["-device", f"loader,addr=0x840004{offset:02x},data={value:#x},data-len=4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, env=env)
    output = bytearray()

    def wait_prompts(count, timeout=10):
        deadline = time.monotonic() + timeout
        while output.count(b"rcore$ ") < count:
            if proc.poll() is not None or time.monotonic() > deadline:
                return False
            ready, _, _ = select.select([proc.stdout], [], [], 0.1)
            if ready:
                block = os.read(proc.stdout.fileno(), 4096)
                if not block:
                    return False
                output.extend(block)
        return True

    try:
        if not wait_prompts(1):
            raise SystemExit("QEMU did not reach the shell prompt\n"
                             + output.decode(errors="replace")[-2000:])
        proc.stdin.write(b"rvos\necho alive\n")
        proc.stdin.flush()
        if not wait_prompts(3):
            raise SystemExit("Shell stopped answering after rvos\n"
                             + output.decode(errors="replace")[-2000:])
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
    return output.decode(errors="replace")


fault = session(FAULT)
for needle in ("Status: FAULT", "Fault: cause=2 pc=0x8fe00042", "alive"):
    if needle not in fault:
        raise SystemExit(f"missing {needle!r} in FAULT transcript\n{fault[-2000:]}")
absent = session([])
for needle in ("small core mailbox unavailable", "alive"):
    if needle not in absent:
        raise SystemExit(f"missing {needle!r} in unavailable transcript\n{absent[-2000:]}")
print("QEMU FAULT/unavailable mailbox handling passed")
