#!/usr/bin/env python3
"""Build rCore chapters 3-6 and verify their QEMU behavior.

The shell image only installs shell/hello/child.  These extra boots prove
that the board port still preserves timer preemption, Sv39 isolation,
process management and the RAM filesystem from the original kernels.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
CARGO = Path.home() / ".cargo/bin/cargo"
if not CARGO.exists():
    found = shutil.which("cargo")
    if not found:
        raise SystemExit("cargo not found")
    CARGO = Path(found)
QEMU = Path.home() / ".local/opt/rv64-tools/usr/bin/qemu-system-riscv64"
if not QEMU.exists():
    found = shutil.which("qemu-system-riscv64")
    if not found:
        raise SystemExit("qemu-system-riscv64 not found")
    QEMU = Path(found)
QEMU_SHARE = Path.home() / ".local/opt/rv64-tools/usr/share/qemu"
TARGET = "riscv64imac-unknown-none-elf"
USER_TARGET = BUILD / "cargo/selftest-user"
OS_TARGET = BUILD / "cargo/selftest-os"

env = os.environ.copy()
env["PATH"] = (f"{Path.home()/'.cargo/bin'}:{Path.home()/'.local/opt/rv32-tools/usr/bin'}:"
                + env.get("PATH", ""))
env["LD_LIBRARY_PATH"] = (str(Path.home() / ".local/opt/rv64-tools/usr/lib/x86_64-linux-gnu")
                          + ":" + env.get("LD_LIBRARY_PATH", ""))
env["RUSTUP_TOOLCHAIN"] = "1.92.0"
CROSS = env.get("CROSS", "riscv64-unknown-elf-")

CASES = [
    (3, "schedule", "[ch3] round robin 1 ms"),
    (4, "isolation", "[ch4] Sv39"),
    (5, "init child", "[ch5] processes"),
    (6, "fstest child", "[ch6] easy-fs RAM disk"),
]


def build(chapter, apps):
    log = BUILD / f"selftest-build-ch{chapter}.log"
    checks = [
        (ROOT / "rcore/user", {**env, "CHAPTER": str(chapter), "CARGO_TARGET_DIR": str(USER_TARGET)}),
        (ROOT / "rcore/os", {**env, "RCORE_QEMU": "1", "CHAPTER": str(chapter),
                              "APPS": apps, "CROSS": CROSS,
                              "USER_TARGET_DIR": str(USER_TARGET),
                              "CARGO_TARGET_DIR": str(OS_TARGET)}),
    ]
    output = []
    for cwd, child_env in checks:
        result = subprocess.run(
            [str(CARGO), "build", "--release", "--target", TARGET],
            cwd=cwd, env=child_env, capture_output=True, text=True)
        output.append(result.stdout + result.stderr)
        if result.returncode:
            log.write_text("\n".join(output))
            raise SystemExit(f"chapter {chapter} build failed; see {log}")
    log.write_text("\n".join(output))


def boot(chapter):
    kernel = OS_TARGET / TARGET / "release/os"
    cmd = [str(QEMU), "-machine", "virt", "-smp", "1", "-m", "256M",
           "-nographic", "-monitor", "none"]
    if QEMU_SHARE.exists():
        cmd += ["-L", str(QEMU_SHARE)]
    cmd += ["-bios", "default", "-kernel", str(kernel)]
    try:
        result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=20)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"chapter {chapter} timed out")
    text = result.stdout.decode(errors="replace").replace("\r", "")
    (BUILD / f"selftest-ch{chapter}.log").write_text(text)
    if "panic" in text or "Timeout" in text:
        raise SystemExit(f"chapter {chapter} boot failed; see build/selftest-ch{chapter}.log")
    return text


def body_after(text, banner, chapter):
    if text.count(banner) != 1:
        raise SystemExit(f"chapter {chapter}: missing or repeated banner")
    return text.split(banner + "\n", 1)[1].strip()


for chapter, apps, banner in CASES:
    build(chapter, apps)
    text = boot(chapter)
    body = body_after(text, banner, chapter)
    lines = body.splitlines()
    if chapter == 3:
        expected = sorted(f"worker {name} OK" for name in "ABC")
        if sorted(lines[:-1]) != expected or len(lines) != 4:
            raise SystemExit(f"chapter 3 output mismatch: {lines}")
        if not re.fullmatch(r"\[ch3\] preemptions( [1-9]\d*){3} yields 3", lines[-1]):
            raise SystemExit(f"chapter 3 preemption counters: {lines[-1]!r}")
    elif chapter == 4:
        privates = re.findall(r"^private ([A-D]) OK$", body, re.M)
        faults = {
            (int(task), int(cause), int(va, 16))
            for task, cause, _pc, va in re.findall(
                r"^fault task=(\d+) cause=(\d+) pc=0x([0-9a-f]+) va=0x([0-9a-f]+)$",
                body, re.M)
        }
        if sorted(privates) != list("ABCD") or faults != {
            (1, 15, 0x400000), (2, 13, 0x80200000), (3, 12, 0x405000)}:
            raise SystemExit(f"chapter 4 isolation mismatch: {lines}")
        if len(lines) != 8 or lines[-1] != "[ch4] all tasks retired":
            raise SystemExit(f"chapter 4 output mismatch: {lines}")
    elif chapter == 5:
        expected = ["child exec OK", "fork isolation, exec, wait 42 OK",
                    "zombies, reuse, orphan adoption OK", "[kernel] init exited 0"]
        if lines != expected:
            raise SystemExit(f"chapter 5 output mismatch: {lines}")
    else:
        expected = ["reopen 1301 bytes, EOF, permissions OK", "child exec OK",
                    "shared offset and disk exec OK", "truncate and root directory OK",
                    "[kernel] init exited 0"]
        if lines != expected:
            raise SystemExit(f"chapter 6 output mismatch: {lines}")
    print(f"PASS ch{chapter} ({body.splitlines()[0]})")
print("rCore chapter self-tests passed")
