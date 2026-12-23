#!/usr/bin/env python3
"""Run the rCore shell and mailbox ABI test on QEMU virt.

QEMU does not model the C906L mailbox peripheral.  Loader devices seed the
same 32-bit record that RVOS publishes, so this test covers the S-mode page
table, seqlock reader, stale-heartbeat detection and user commands while the
standalone RVOS QEMU target is exercised separately by scripts/qemu_rvos.py.
"""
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
cmd = [str(QEMU), "-machine", "virt", "-smp", "1", "-m", "256M",
       "-nographic", "-monitor", "none"]
if QEMU_SHARE.exists():
    cmd += ["-L", str(QEMU_SHARE)]
cmd += ["-bios", "default", "-kernel", str(ROOT / "build/qemu/rcore.elf")]
for offset, value in [
    ("00", "0x4c4e414d"), ("04", "1"), ("08", "2"), ("0c", "1"),
    ("10", "5"), ("18", "126"), ("1c", "125"), ("20", "250"),
]:
    cmd += ["-device", f"loader,addr=0x840004{offset},data={value},data-len=4"]

proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, env=env)
output = bytearray()


def pump(deadline):
    while time.monotonic() < deadline:
        ready, _, _ = select.select([proc.stdout], [], [], 0.05)
        if ready:
            block = os.read(proc.stdout.fileno(), 4096)
            if not block:
                return False
            output.extend(block)
    return True


def transcript():
    return output.decode(errors="replace")


def fail(message):
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
    raise SystemExit(message + "\n" + transcript()[-4000:])


def wait_prompt(count, timeout=10):
    deadline = time.monotonic() + timeout
    while output.count(b"rcore$ ") < count:
        if proc.poll() is not None:
            fail("QEMU exited before the shell prompt")
        if not pump(min(deadline, time.monotonic() + 0.1)):
            fail("QEMU stdout closed")
        if time.monotonic() > deadline:
            fail("QEMU did not reach the expected shell prompt")


def run(command, prompts, timeout=10):
    start = len(output)
    try:
        proc.stdin.write(command + b"\n")
        proc.stdin.flush()
    except BrokenPipeError:
        fail(f"QEMU exited while sending {command!r}")
    wait_prompt(prompts, timeout)
    return output[start:].decode(errors="replace")


def expect(chunk, *needles):
    for needle in needles:
        if needle not in chunk:
            fail(f"missing {needle!r} in shell output")


try:
    wait_prompt(1)
    prompts = 1
    chunk = run(b"ls", prompts + 1)
    prompts += 1
    expect(chunk, "shell", "hello", "child")
    if "init" in chunk or "fstest" in chunk or "isolation" in chunk:
        fail("unexpected test binary installed in the shell image")
    first_query = time.monotonic()
    chunk = run(b"rvos", prompts + 1)
    prompts += 1
    expect(chunk, "Core: C906L 700MHz", "Status: RUNNING", "Current: A",
           "Task A: 126", "Task B: 125", "Preemptions: 250")
    chunk = run(b"hello", prompts + 1)
    prompts += 1
    expect(chunk, "Hello from user process 2", "exit 0")
    chunk = run(b"write note hello", prompts + 1)
    prompts += 1
    expect(chunk, "saved 5 bytes")
    chunk = run(b"cat note", prompts + 1)
    prompts += 1
    expect(chunk, "hello")
    chunk = run(b"child", prompts + 1)
    prompts += 1
    expect(chunk, "child exec OK", "exit 42")
    # The seeded mailbox never advances its sequence, so a second query more
    # than two seconds later must report a stalled heartbeat and still leave
    # the shell responsive.
    while time.monotonic() - first_query < 2.4:
        pump(time.monotonic() + 0.05)
    chunk = run(b"rvos", prompts + 1)
    prompts += 1
    expect(chunk, "Status: OFFLINE", "Heartbeat: stalled")
    chunk = run(b"echo alive", prompts + 1)
    prompts += 1
    expect(chunk, "alive")
    text = transcript()
    if text.count("Status: RUNNING") != 1 or text.count("Status: OFFLINE") != 1:
        fail("unexpected mailbox status lines")
finally:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
print("QEMU AMP smoke test passed")
print(transcript()[-1800:])
