"""Capture the one-shot rCore boot log, optionally reloading volatile SRAM."""
import argparse
import os
from pathlib import Path
import select
import subprocess
import sys
import termios
import time
import tty

board = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--load", action="store_true", help="load the selected chapter into SRAM over JTAG")
parser.add_argument("--chapter", choices=(1, 2, 3, 4, 5, 6), type=int, default=1)
args = parser.parse_args()
out = board / ("build-rv64" if args.chapter == 1 else f"build-rv64-ch{args.chapter}")
checker = board.parent / "rcore" / {1: "check.py", 2: "ch2/check.py"}.get(args.chapter, "labs/check.py")
extra = ["--chapter", str(args.chapter)] if args.chapter >= 3 else []
ports = list(Path("/dev/serial/by-id").glob("usb-Anlogic_*-if01-port0"))
if len(ports) != 1:
    sys.exit(f"Expected one Anlogic UART, found {ports}")
fd = os.open(ports[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
saved = termios.tcgetattr(fd)
try:
    tty.setraw(fd)
    cfg = termios.tcgetattr(fd)
    cfg[4] = cfg[5] = termios.B115200
    cfg[2] &= ~(termios.CSTOPB | termios.CRTSCTS)
    cfg[2] |= termios.CLOCAL | termios.CREAD
    termios.tcsetattr(fd, termios.TCSAFLUSH, cfg)
    if args.load:
        subprocess.run(["bash", "scripts/load-sram.sh", out.name], cwd=board, check=True)
    else:
        print("Press and release KEY1 within 15 seconds.", flush=True)
    deadline = time.monotonic() + 15
    banner = b"[sbi] RV64 -> S\n"
    data = b""
    while time.monotonic() < deadline:
        if select.select([fd], [], [], 0.2)[0]:
            chunk = os.read(fd, 2048)
            if not chunk:
                break
            data = (data + chunk)[-8192:]
            if b"[sbi] shutdown OK\n" in data or b"[sbi] FAIL\n" in data:
                break
finally:
    termios.tcsetattr(fd, termios.TCSANOW, saved)
    os.close(fd)

if banner not in data:
    sys.exit(f"Missing RV64 banner. UART capture: {data[-768:]!r}")
data = data[data.rindex(banner):]
sys.stdout.buffer.write(data)
sys.stdout.flush()
out.mkdir(exist_ok=True)
log = out / "uart.log"
log.write_bytes(data)
subprocess.run([sys.executable, checker, *extra, "--fpga", log], check=True)
