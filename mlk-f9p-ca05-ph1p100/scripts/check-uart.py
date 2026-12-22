"""Verify LED firmware or RVOS over the FTDI B interface."""
import os
import pathlib
import select
import sys
import subprocess
import termios
import time
import tty

load = sys.argv[1:] == ['rvos', '--load']
rvos = load or sys.argv[1:] == ['rvos']
if not rvos and sys.argv[1:] not in ([], ['led']):
    sys.exit('Expected led or rvos')
ports = list(pathlib.Path('/dev/serial/by-id').glob('usb-Anlogic_*-if01-port0'))
if len(ports) != 1:
    sys.exit(f'Expected one Anlogic UART, found {ports}')
fd = os.open(ports[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
saved = termios.tcgetattr(fd)
try:
    tty.setraw(fd)
    cfg = termios.tcgetattr(fd)
    cfg[4] = cfg[5] = termios.B115200
    cfg[2] &= ~(termios.CSTOPB | termios.CRTSCTS)
    cfg[2] |= termios.CLOCAL | termios.CREAD
    termios.tcsetattr(fd, termios.TCSAFLUSH, cfg)
    if rvos:
        # Send probes separately, after complete task lines, to exercise re-arming.
        probes = [b'Z7!', b'x9?']
        sent = 0
        expected = b'RVOS A\r\nRVOS B\r\n' * 2
    else:
        expected = b''.join(b'RV32IM LED=%d\r\n' % n for n in (1, 2, 4, 8, 4, 2)) * 2
    if load:
        # Keep channel B open while channel A configures the device.
        subprocess.run(['bash', 'scripts/load-sram.sh', 'build-rvos'], check=True)
    banner = b'Hello, RVOS!\r\n'
    booted = not load
    deadline = time.monotonic() + 7
    data = b''
    while time.monotonic() < deadline:
        if select.select([fd], [], [], 0.3)[0]:
            chunk = os.read(fd, 1024)
            if not chunk:
                break
            if not booted:
                data = (data + chunk)[-4096:]
                if banner not in data:
                    continue
                chunk = data[data.rindex(banner):]
                data = b''
                booted = True
            sys.stdout.buffer.write(chunk)
            sys.stdout.flush()
            data = (data + chunk)[-4096:]
            if rvos and sent < len(probes):
                if data.endswith(b'RVOS A\r\n') and (not sent or probes[sent-1] in data):
                    if os.write(fd, probes[sent]) != len(probes[sent]):
                        sys.exit('Short UART write')
                    sent += 1
                continue
            if rvos and not all(probe in data for probe in probes):
                continue
            if expected in data:
                print('PASS: preemption and two IRQ echoes' if rvos else 'PASS: two RV32IM cycles via UART')
                break
    if not booted:
        sys.exit(f'Boot banner missing: {data[:120]!r}')
    if expected not in data or (rvos and not all(p in data for p in probes)):
        sys.exit('UART sequence incomplete')
finally:
    termios.tcsetattr(fd, termios.TCSANOW, saved)
    os.close(fd)
