#!/usr/bin/env python3
"""Run RVOS alone on QEMU virt and verify its mailbox keeps advancing."""
from pathlib import Path
import json
import os
import shutil
import socket
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
QEMU = Path.home() / ".local/opt/rv64-tools/usr/bin/qemu-system-riscv64"
if not QEMU.exists():
    found = shutil.which("qemu-system-riscv64")
    if not found:
        raise SystemExit("qemu-system-riscv64 not found")
    QEMU = Path(found)
SOCK = ROOT / "build/qemu-rvos.qmp"
DUMP = ROOT / "build/qemu-rvos.mailbox"
for path in (SOCK, DUMP):
    path.unlink(missing_ok=True)
env = os.environ.copy()
env["LD_LIBRARY_PATH"] = str(Path.home() / ".local/opt/rv64-tools/usr/lib/x86_64-linux-gnu") + ":" + env.get("LD_LIBRARY_PATH", "")
proc = subprocess.Popen([str(QEMU), "-machine", "virt", "-smp", "1", "-m", "512M",
                         "-nographic", "-monitor", "none", "-bios", "none",
                         "-device", "loader,file=build/qemu/rvos.elf,cpu-num=0",
                         "-qmp", "unix:build/qemu-rvos.qmp,server=on,wait=off"],
                        cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE)
qmp = None
try:
    deadline = time.monotonic() + 5
    while not SOCK.exists():
        if proc.poll() is not None:
            raise SystemExit("QEMU exited before opening QMP: " + proc.stderr.read().decode(errors="replace"))
        if time.monotonic() > deadline:
            raise SystemExit("timed out waiting for QMP socket")
        time.sleep(0.05)
    qmp = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    qmp.connect(str(SOCK))
    pending = bytearray()

    def receive():
        while b"\r\n" not in pending:
            block = qmp.recv(65536)
            if not block:
                raise SystemExit("QMP connection closed")
            pending.extend(block)
        line, _, rest = pending.partition(b"\r\n")
        pending[:] = rest
        return json.loads(line)

    receive()

    def command(obj):
        qmp.sendall((json.dumps(obj) + "\r\n").encode())
        while True:
            reply = receive()
            if "error" in reply:
                raise SystemExit(f"QMP error: {reply['error']}")
            if "return" in reply:
                return reply["return"]

    command({"execute": "qmp_capabilities"})

    def sample():
        for _ in range(40):
            command({"execute": "human-monitor-command", "arguments": {
                "command-line": "pmemsave 0x84000400 48 build/qemu-rvos.mailbox"}})
            words = struct.unpack("<12I", DUMP.read_bytes())
            if words[0] == 0x4c4e414d and words[2] & 1 == 0:
                return words
            time.sleep(0.02)
        raise SystemExit(f"mailbox never became consistent: {words}")

    time.sleep(1.4)
    first = sample()
    time.sleep(1.2)
    second = sample()
finally:
    if qmp is not None:
        qmp.close()
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()

assert first[0] == 0x4c4e414d and first[1] == 1 and first[3] == 1, first
assert first[4] > 0 and first[6] > 0 and first[7] > 0 and first[8] > 0, first
assert second[0] == 0x4c4e414d and second[1] == 1 and second[3] == 1, second
assert second[2] > first[2], (first, second)
assert second[4] > first[4] and second[8] > first[8], (first, second)
assert second[6] > first[6] and second[7] > first[7], (first, second)
print(f"QEMU RVOS smoke test passed heartbeat={first[4]}->{second[4]} "
      f"switches={first[8]}->{second[8]} A={first[6]}->{second[6]} B={first[7]}->{second[7]}")
