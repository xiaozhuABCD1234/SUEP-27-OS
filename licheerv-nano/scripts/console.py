#!/usr/bin/env python3
"""Attach a raw 115200 8N1 serial console to the Nano UART0."""
import argparse
import os
import select
import sys
import termios


def baud_constant(baud: int) -> int:
    value = getattr(termios, f"B{baud}", None)
    if value is None:
        raise SystemExit(f"unsupported baud rate {baud}")
    return value


def configure(fd: int, baud: int) -> None:
    attrs = termios.tcgetattr(fd)
    attrs[0] = 0  # raw input
    attrs[1] = 0  # raw output
    attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    attrs[3] = 0  # raw local flags
    attrs[4] = attrs[5] = baud_constant(baud)
    attrs[6][termios.VMIN] = 1
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="/dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=115200)
    args = parser.parse_args()
    try:
        port = os.open(args.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except OSError as error:
        raise SystemExit(f"cannot open {args.port}: {error.strerror}")
    saved = None
    stdin = sys.stdin.fileno()
    try:
        try:
            configure(port, args.baud)
        except termios.error as error:
            raise SystemExit(f"{args.port} is not a usable serial port: {error}")
        if os.isatty(stdin):
            saved = termios.tcgetattr(stdin)
            raw = termios.tcgetattr(stdin)
            raw[0] = 0
            raw[1] = 0
            raw[3] = 0
            raw[6][termios.VMIN] = 1
            raw[6][termios.VTIME] = 0
            termios.tcsetattr(stdin, termios.TCSANOW, raw)
        print(f"Connected to {args.port} at {args.baud} 8N1.  Press Ctrl+] to exit.",
              file=sys.stderr, flush=True)
        stdin_open = True
        while True:
            watch = [port] + ([stdin] if stdin_open else [])
            ready, _, _ = select.select(watch, [], [])
            if port in ready:
                data = os.read(port, 4096)
                if not data:
                    break
                os.write(sys.stdout.fileno(), data)
            if stdin_open and stdin in ready:
                data = os.read(stdin, 1024)
                if not data:
                    stdin_open = False
                    continue
                if b"\x1d" in data:
                    before, _, _ = data.partition(b"\x1d")
                    if before:
                        os.write(port, before)
                    break
                os.write(port, data)
    finally:
        if saved is not None:
            termios.tcsetattr(stdin, termios.TCSANOW, saved)
        os.close(port)
    print("\nDisconnected.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
