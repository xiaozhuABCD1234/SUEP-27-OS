"""Check rCore boot logs, run shell integration tests or attach to the UART."""
import argparse
import os
from pathlib import Path
import select
import subprocess
import sys
import termios
import time
import tty

def console(fd):
    if not os.isatty(0):
        sys.exit("Open the console from an interactive terminal")
    local = termios.tcgetattr(0)
    print("Connected at 115200 8N1. Press Enter for a prompt, Ctrl+] to detach.", flush=True)
    try:
        tty.setraw(0)
        os.set_blocking(fd, True)
        while True:
            ready, _, _ = select.select([0, fd], [], [])
            for src in ready:
                chunk = os.read(src, 1024)
                if not chunk or (src == 0 and b"\x1d" in chunk):
                    return
                while chunk:
                    size = os.write(fd if src == 0 else 1, chunk)
                    chunk = chunk[size:]
    finally:
        termios.tcsetattr(0, termios.TCSANOW, local)
        print()


board = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--load", action="store_true", help="load the selected chapter into SRAM over JTAG")
parser.add_argument("--chapter", choices=(1, 2, 3, 4, 5, 6, 7), type=int, default=1)
parser.add_argument("--prompt", action="store_true", help="leave shell ready for input")
parser.add_argument("--console", action="store_true", help="attach to the current serial session")
args = parser.parse_args()
if args.console and (args.load or args.prompt):
    parser.error("--console only attaches to an already configured board")
if args.prompt and args.chapter != 7:
    parser.error("--prompt requires the shell")
if args.chapter == 7:
    sys.path.insert(0, str(board.parent / "rcore" / "labs"))
    from dialogue import COMMANDS, PROMPT
    sent = 0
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
    if args.console:
        console(fd)
        sys.exit(0)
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
            if args.chapter == 7 and data.endswith(PROMPT):
                if args.prompt:
                    break
                if sent >= len(COMMANDS):
                    sys.exit("Extra shell prompt")
                cmd = COMMANDS[sent]
                if os.write(fd, cmd) != len(cmd):
                    sys.exit("Short UART write")
                sent += 1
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
if args.prompt:
    (out / "prompt.log").write_bytes(data)
    if not data.endswith(PROMPT) or b"[shell] rCore RV64" not in data:
        sys.exit("Shell did not start")
    sys.exit(0)
log = out / "uart.log"
log.write_bytes(data)
subprocess.run([sys.executable, checker, *extra, "--fpga", log], check=True)
